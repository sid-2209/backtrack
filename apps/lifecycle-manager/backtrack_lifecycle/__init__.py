"""
Backtrack Lifecycle Manager - Memory lifecycle and retention management.

This service handles the lifecycle of visual memories including:
- Automatic memory consolidation
- Retention policy enforcement
- Memory garbage collection
- Tiered storage management
- Memory importance scoring
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Optional, Set

import numpy as np

logger = logging.getLogger(__name__)


class MemoryTier(Enum):
    """Storage tiers for memories."""
    HOT = "hot"  # Frequently accessed, fast storage
    WARM = "warm"  # Moderate access, balanced storage
    COLD = "cold"  # Rarely accessed, cheap storage
    ARCHIVE = "archive"  # Long-term archive, cheapest
    DELETED = "deleted"  # Marked for deletion


class RetentionPolicy(Enum):
    """Built-in retention policies."""
    PERMANENT = "permanent"  # Never delete
    STANDARD = "standard"  # Default policy (30 days hot, 90 days warm, 365 cold)
    SHORT_TERM = "short_term"  # 7 days hot, 30 days warm, then delete
    COMPLIANCE = "compliance"  # 7 years retention for compliance
    CUSTOM = "custom"  # Custom policy


class LifecycleState(Enum):
    """Memory lifecycle states."""
    ACTIVE = "active"
    CONSOLIDATING = "consolidating"
    ARCHIVED = "archived"
    EXPIRING = "expiring"
    DELETED = "deleted"


@dataclass
class MemoryMetadata:
    """Metadata about a memory for lifecycle decisions."""
    
    memory_id: str
    created_at: datetime
    last_accessed: datetime
    access_count: int
    
    # Content metadata
    content_type: str  # image, video, scene_graph
    size_bytes: int
    
    # Importance scoring
    importance_score: float  # 0-1
    explicit_importance: Optional[float] = None  # User-set importance
    
    # Relationships
    related_memory_ids: list[str] = field(default_factory=list)
    parent_memory_id: Optional[str] = None
    
    # Current state
    tier: MemoryTier = MemoryTier.HOT
    state: LifecycleState = LifecycleState.ACTIVE
    
    # Policy
    retention_policy: RetentionPolicy = RetentionPolicy.STANDARD
    expires_at: Optional[datetime] = None
    
    # Tags for policy matching
    tags: list[str] = field(default_factory=list)
    
    @property
    def age_days(self) -> float:
        """Get memory age in days."""
        return (datetime.utcnow() - self.created_at).total_seconds() / 86400
    
    @property
    def days_since_access(self) -> float:
        """Get days since last access."""
        return (datetime.utcnow() - self.last_accessed).total_seconds() / 86400
    
    @property
    def access_frequency(self) -> float:
        """Get access frequency (accesses per day)."""
        if self.age_days > 0:
            return self.access_count / self.age_days
        return float(self.access_count)
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "memory_id": self.memory_id,
            "created_at": self.created_at.isoformat(),
            "last_accessed": self.last_accessed.isoformat(),
            "access_count": self.access_count,
            "content_type": self.content_type,
            "size_bytes": self.size_bytes,
            "importance_score": self.importance_score,
            "tier": self.tier.value,
            "state": self.state.value,
            "retention_policy": self.retention_policy.value,
            "age_days": self.age_days,
            "access_frequency": self.access_frequency,
        }


@dataclass
class RetentionRule:
    """Rule for retention policy."""
    
    name: str
    tier_transitions: dict[MemoryTier, timedelta]  # Time in tier before transition
    delete_after: Optional[timedelta]  # Total lifetime before deletion
    min_importance_to_keep: float  # Minimum importance to prevent deletion
    
    # Conditions
    tag_match: Optional[list[str]] = None  # Apply to memories with these tags
    content_type_match: Optional[list[str]] = None  # Apply to these content types
    
    def matches(self, memory: MemoryMetadata) -> bool:
        """Check if rule applies to memory."""
        if self.tag_match:
            if not any(tag in memory.tags for tag in self.tag_match):
                return False
        
        if self.content_type_match:
            if memory.content_type not in self.content_type_match:
                return False
        
        return True


@dataclass
class LifecycleAction:
    """Action to take on a memory."""
    
    action_type: str  # tier_change, consolidate, archive, delete, extend
    memory_id: str
    reason: str
    
    # Action details
    target_tier: Optional[MemoryTier] = None
    new_expiry: Optional[datetime] = None
    
    # Scheduling
    scheduled_at: datetime = field(default_factory=datetime.utcnow)
    execute_at: Optional[datetime] = None
    
    # Status
    executed: bool = False
    executed_at: Optional[datetime] = None
    error: Optional[str] = None


class ImportanceScorer:
    """Calculate importance scores for memories."""
    
    def __init__(
        self,
        recency_weight: float = 0.3,
        frequency_weight: float = 0.3,
        explicit_weight: float = 0.2,
        relationships_weight: float = 0.2,
    ):
        self.recency_weight = recency_weight
        self.frequency_weight = frequency_weight
        self.explicit_weight = explicit_weight
        self.relationships_weight = relationships_weight
    
    def score(self, memory: MemoryMetadata) -> float:
        """Calculate importance score for memory."""
        scores = []
        weights = []
        
        # Recency score (exponential decay)
        recency = np.exp(-memory.days_since_access / 30)  # 30-day half-life
        scores.append(recency)
        weights.append(self.recency_weight)
        
        # Frequency score (logarithmic)
        frequency = np.log1p(memory.access_frequency) / np.log1p(10)  # Cap at 10/day
        scores.append(min(frequency, 1.0))
        weights.append(self.frequency_weight)
        
        # Explicit importance (if set)
        if memory.explicit_importance is not None:
            scores.append(memory.explicit_importance)
            weights.append(self.explicit_weight)
        
        # Relationships (more connections = more important)
        relationship_score = min(len(memory.related_memory_ids) / 10, 1.0)
        scores.append(relationship_score)
        weights.append(self.relationships_weight)
        
        # Weighted average
        total_weight = sum(weights)
        weighted_sum = sum(s * w for s, w in zip(scores, weights))
        
        return weighted_sum / total_weight if total_weight > 0 else 0.5
    
    def batch_score(self, memories: list[MemoryMetadata]) -> list[float]:
        """Score multiple memories."""
        return [self.score(m) for m in memories]


class ConsolidationStrategy(ABC):
    """Strategy for consolidating memories."""
    
    @abstractmethod
    async def consolidate(
        self,
        memories: list[MemoryMetadata],
    ) -> list[MemoryMetadata]:
        """Consolidate memories and return updated list."""
        pass


class SimilarityConsolidation(ConsolidationStrategy):
    """Consolidate similar memories into representative samples."""
    
    def __init__(
        self,
        similarity_threshold: float = 0.95,
        min_cluster_size: int = 3,
    ):
        self.similarity_threshold = similarity_threshold
        self.min_cluster_size = min_cluster_size
    
    async def consolidate(
        self,
        memories: list[MemoryMetadata],
    ) -> list[MemoryMetadata]:
        """Consolidate similar memories."""
        # Placeholder - would use embedding similarity
        # For now, just return memories as-is
        return memories


class TemporalConsolidation(ConsolidationStrategy):
    """Consolidate memories over time (like human memory consolidation)."""
    
    def __init__(
        self,
        time_window: timedelta = timedelta(hours=1),
        samples_per_window: int = 5,
    ):
        self.time_window = time_window
        self.samples_per_window = samples_per_window
    
    async def consolidate(
        self,
        memories: list[MemoryMetadata],
    ) -> list[MemoryMetadata]:
        """Consolidate memories in time windows."""
        if not memories:
            return []
        
        # Sort by creation time
        sorted_memories = sorted(memories, key=lambda m: m.created_at)
        
        consolidated = []
        window_start = sorted_memories[0].created_at
        window_memories: list[MemoryMetadata] = []
        
        for memory in sorted_memories:
            if memory.created_at - window_start < self.time_window:
                window_memories.append(memory)
            else:
                # Process window
                if window_memories:
                    selected = self._select_representatives(window_memories)
                    consolidated.extend(selected)
                
                # Start new window
                window_start = memory.created_at
                window_memories = [memory]
        
        # Process final window
        if window_memories:
            selected = self._select_representatives(window_memories)
            consolidated.extend(selected)
        
        return consolidated
    
    def _select_representatives(
        self,
        memories: list[MemoryMetadata],
    ) -> list[MemoryMetadata]:
        """Select representative memories from window."""
        if len(memories) <= self.samples_per_window:
            return memories
        
        # Sort by importance and select top N
        sorted_by_importance = sorted(
            memories,
            key=lambda m: m.importance_score,
            reverse=True,
        )
        
        return sorted_by_importance[:self.samples_per_window]


class LifecycleManager:
    """Manages memory lifecycle operations."""
    
    def __init__(
        self,
        importance_scorer: Optional[ImportanceScorer] = None,
        consolidation_strategy: Optional[ConsolidationStrategy] = None,
    ):
        self.importance_scorer = importance_scorer or ImportanceScorer()
        self.consolidation = consolidation_strategy or TemporalConsolidation()
        
        # Default retention rules
        self.retention_rules = self._create_default_rules()
        
        # Pending actions
        self._pending_actions: list[LifecycleAction] = []
        
        # Callbacks
        self._on_tier_change: list[Callable] = []
        self._on_delete: list[Callable] = []
    
    def _create_default_rules(self) -> dict[RetentionPolicy, RetentionRule]:
        """Create default retention rules."""
        return {
            RetentionPolicy.PERMANENT: RetentionRule(
                name="permanent",
                tier_transitions={
                    MemoryTier.HOT: timedelta(days=90),
                    MemoryTier.WARM: timedelta(days=365),
                    MemoryTier.COLD: timedelta(days=3650),  # 10 years
                },
                delete_after=None,  # Never
                min_importance_to_keep=0.0,
            ),
            RetentionPolicy.STANDARD: RetentionRule(
                name="standard",
                tier_transitions={
                    MemoryTier.HOT: timedelta(days=30),
                    MemoryTier.WARM: timedelta(days=90),
                    MemoryTier.COLD: timedelta(days=365),
                },
                delete_after=timedelta(days=730),  # 2 years
                min_importance_to_keep=0.3,
            ),
            RetentionPolicy.SHORT_TERM: RetentionRule(
                name="short_term",
                tier_transitions={
                    MemoryTier.HOT: timedelta(days=7),
                    MemoryTier.WARM: timedelta(days=30),
                },
                delete_after=timedelta(days=60),
                min_importance_to_keep=0.5,
            ),
            RetentionPolicy.COMPLIANCE: RetentionRule(
                name="compliance",
                tier_transitions={
                    MemoryTier.HOT: timedelta(days=30),
                    MemoryTier.WARM: timedelta(days=180),
                    MemoryTier.COLD: timedelta(days=730),
                    MemoryTier.ARCHIVE: timedelta(days=2555),  # 7 years
                },
                delete_after=timedelta(days=2555),  # 7 years minimum
                min_importance_to_keep=0.0,  # Keep everything for compliance
            ),
        }
    
    def update_importance(self, memory: MemoryMetadata) -> float:
        """Update importance score for memory."""
        memory.importance_score = self.importance_scorer.score(memory)
        return memory.importance_score
    
    def evaluate_tier(self, memory: MemoryMetadata) -> Optional[LifecycleAction]:
        """Evaluate if memory should change tiers."""
        rule = self.retention_rules.get(memory.retention_policy)
        if not rule:
            return None
        
        current_tier = memory.tier
        if current_tier == MemoryTier.DELETED:
            return None
        
        # Check if we should transition to next tier
        tier_order = [MemoryTier.HOT, MemoryTier.WARM, MemoryTier.COLD, MemoryTier.ARCHIVE]
        current_idx = tier_order.index(current_tier) if current_tier in tier_order else 0
        
        if current_idx >= len(tier_order) - 1:
            return None  # Already at lowest tier
        
        transition_time = rule.tier_transitions.get(current_tier)
        if not transition_time:
            return None
        
        # Check if memory has been in current tier long enough
        time_in_tier = datetime.utcnow() - memory.last_accessed
        
        if time_in_tier >= transition_time:
            next_tier = tier_order[current_idx + 1]
            return LifecycleAction(
                action_type="tier_change",
                memory_id=memory.memory_id,
                reason=f"Inactive for {time_in_tier.days} days",
                target_tier=next_tier,
            )
        
        return None
    
    def evaluate_deletion(self, memory: MemoryMetadata) -> Optional[LifecycleAction]:
        """Evaluate if memory should be deleted."""
        rule = self.retention_rules.get(memory.retention_policy)
        if not rule or not rule.delete_after:
            return None
        
        # Check age
        age = datetime.utcnow() - memory.created_at
        if age < rule.delete_after:
            return None
        
        # Check importance threshold
        if memory.importance_score >= rule.min_importance_to_keep:
            return None
        
        return LifecycleAction(
            action_type="delete",
            memory_id=memory.memory_id,
            reason=f"Exceeded retention ({age.days} days) with low importance ({memory.importance_score:.2f})",
        )
    
    async def process_memories(
        self,
        memories: list[MemoryMetadata],
    ) -> list[LifecycleAction]:
        """Process memories and determine required actions."""
        actions = []
        
        for memory in memories:
            # Update importance scores
            self.update_importance(memory)
            
            # Check for tier change
            tier_action = self.evaluate_tier(memory)
            if tier_action:
                actions.append(tier_action)
            
            # Check for deletion
            delete_action = self.evaluate_deletion(memory)
            if delete_action:
                actions.append(delete_action)
        
        return actions
    
    async def consolidate_memories(
        self,
        memories: list[MemoryMetadata],
    ) -> tuple[list[MemoryMetadata], list[str]]:
        """
        Consolidate memories to reduce storage.
        
        Returns:
            Tuple of (kept memories, deleted memory IDs)
        """
        original_ids = {m.memory_id for m in memories}
        
        consolidated = await self.consolidation.consolidate(memories)
        
        consolidated_ids = {m.memory_id for m in consolidated}
        deleted_ids = original_ids - consolidated_ids
        
        return consolidated, list(deleted_ids)
    
    def on_tier_change(self, callback: Callable[[MemoryMetadata, MemoryTier], None]) -> None:
        """Register callback for tier changes."""
        self._on_tier_change.append(callback)
    
    def on_delete(self, callback: Callable[[str], None]) -> None:
        """Register callback for deletions."""
        self._on_delete.append(callback)
    
    async def execute_action(self, action: LifecycleAction) -> bool:
        """Execute a lifecycle action."""
        try:
            if action.action_type == "tier_change":
                for callback in self._on_tier_change:
                    callback(action.memory_id, action.target_tier)
            elif action.action_type == "delete":
                for callback in self._on_delete:
                    callback(action.memory_id)
            
            action.executed = True
            action.executed_at = datetime.utcnow()
            return True
            
        except Exception as e:
            action.error = str(e)
            return False
    
    def get_storage_stats(
        self,
        memories: list[MemoryMetadata],
    ) -> dict[str, Any]:
        """Get storage statistics by tier."""
        stats = {
            tier.value: {"count": 0, "size_bytes": 0}
            for tier in MemoryTier
        }
        
        for memory in memories:
            tier_stats = stats[memory.tier.value]
            tier_stats["count"] += 1
            tier_stats["size_bytes"] += memory.size_bytes
        
        total_size = sum(s["size_bytes"] for s in stats.values())
        
        return {
            "tiers": stats,
            "total_memories": len(memories),
            "total_size_bytes": total_size,
            "total_size_gb": total_size / (1024 ** 3),
        }


class LifecycleScheduler:
    """Schedules periodic lifecycle operations."""
    
    def __init__(
        self,
        manager: LifecycleManager,
        check_interval: timedelta = timedelta(hours=1),
        consolidation_interval: timedelta = timedelta(days=1),
    ):
        self.manager = manager
        self.check_interval = check_interval
        self.consolidation_interval = consolidation_interval
        self._running = False
        self._task: Optional[asyncio.Task] = None
    
    async def start(self) -> None:
        """Start the scheduler."""
        self._running = True
        self._task = asyncio.create_task(self._run_loop())
        logger.info("Lifecycle scheduler started")
    
    async def stop(self) -> None:
        """Stop the scheduler."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("Lifecycle scheduler stopped")
    
    async def _run_loop(self) -> None:
        """Main scheduler loop."""
        last_consolidation = datetime.utcnow()
        
        while self._running:
            try:
                # Run lifecycle checks (would fetch memories from storage)
                # actions = await self.manager.process_memories(memories)
                # for action in actions:
                #     await self.manager.execute_action(action)
                
                # Check if consolidation is due
                if datetime.utcnow() - last_consolidation >= self.consolidation_interval:
                    # await self._run_consolidation()
                    last_consolidation = datetime.utcnow()
                
                await asyncio.sleep(self.check_interval.total_seconds())
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Lifecycle scheduler error: {e}")
                await asyncio.sleep(60)  # Wait before retrying


__all__ = [
    # Enums
    "MemoryTier",
    "RetentionPolicy",
    "LifecycleState",
    # Data classes
    "MemoryMetadata",
    "RetentionRule",
    "LifecycleAction",
    # Scorers
    "ImportanceScorer",
    # Consolidation
    "ConsolidationStrategy",
    "SimilarityConsolidation",
    "TemporalConsolidation",
    # Manager
    "LifecycleManager",
    "LifecycleScheduler",
]
