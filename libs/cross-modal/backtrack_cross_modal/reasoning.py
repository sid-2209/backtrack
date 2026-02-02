"""
Cross-Modal Reasoning

Higher-level reasoning across modalities.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import numpy as np
import structlog
import torch
import torch.nn.functional as F
from pydantic import BaseModel, Field

logger = structlog.get_logger()


class ReasoningType(str, Enum):
    """Types of cross-modal reasoning."""

    SPATIAL_TEMPORAL = "spatial_temporal"  # Where was X when Y happened?
    ANALOGICAL = "analogical"  # X is to Y as A is to ?
    COMPOSITIONAL = "compositional"  # Combine multiple concepts
    CAUSAL = "causal"  # What caused X?
    COUNTERFACTUAL = "counterfactual"  # What if X didn't happen?


class ReasoningQuery(BaseModel):
    """A cross-modal reasoning query."""

    query_type: ReasoningType
    query_text: str
    context_embeddings: list[list[float]] | None = None
    context_metadata: list[dict[str, Any]] | None = None
    constraints: dict[str, Any] | None = None


class ReasoningResult(BaseModel):
    """Result of reasoning operation."""

    answer_embedding: list[float] | None = None
    answer_text: str | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning_chain: list[str] = Field(default_factory=list)
    supporting_evidence: list[dict[str, Any]] = Field(default_factory=list)


@dataclass
class SpatialEntity:
    """An entity with spatial properties."""

    entity_id: str
    label: str
    embedding: list[float]
    position: tuple[float, float, float] | None = None  # x, y, z
    bbox: tuple[float, float, float, float] | None = None  # x, y, w, h
    timestamp: float | None = None


@dataclass
class TemporalEvent:
    """An event with temporal properties."""

    event_id: str
    label: str
    embedding: list[float]
    start_time: float
    end_time: float | None = None
    location: str | None = None
    participants: list[str] = field(default_factory=list)


class CrossModalReasoner(ABC):
    """Base class for cross-modal reasoning."""

    @abstractmethod
    def reason(self, query: ReasoningQuery) -> ReasoningResult:
        """Perform reasoning over the query."""
        pass

    def _to_tensor(self, embedding: list[float]) -> torch.Tensor:
        return torch.tensor(embedding, dtype=torch.float32)

    def _cosine_similarity(
        self, a: list[float], b: list[float]
    ) -> float:
        ta = self._to_tensor(a)
        tb = self._to_tensor(b)
        return F.cosine_similarity(ta.unsqueeze(0), tb.unsqueeze(0)).item()


class SpatialTemporalReasoner(CrossModalReasoner):
    """
    Reason about spatial and temporal relationships.

    Handles queries like:
    - "Where was the red car at 2:30 PM?"
    - "What was near the entrance when the alarm went off?"
    - "Track the path of person A through the building"
    """

    def __init__(
        self,
        spatial_threshold: float = 0.3,
        temporal_threshold: float = 60.0,  # seconds
    ):
        self.spatial_threshold = spatial_threshold
        self.temporal_threshold = temporal_threshold
        self.entities: dict[str, SpatialEntity] = {}
        self.events: dict[str, TemporalEvent] = {}

    def add_entity(self, entity: SpatialEntity):
        """Add or update a spatial entity."""
        self.entities[entity.entity_id] = entity

    def add_event(self, event: TemporalEvent):
        """Add a temporal event."""
        self.events[event.event_id] = event

    def reason(self, query: ReasoningQuery) -> ReasoningResult:
        """Reason about spatial-temporal queries."""
        chain = []

        # Parse query intent
        query_lower = query.query_text.lower()

        if "where" in query_lower and "when" in query_lower:
            return self._reason_location_at_time(query, chain)
        elif "near" in query_lower or "close to" in query_lower:
            return self._reason_spatial_proximity(query, chain)
        elif "path" in query_lower or "track" in query_lower:
            return self._reason_trajectory(query, chain)
        elif "before" in query_lower or "after" in query_lower:
            return self._reason_temporal_order(query, chain)
        else:
            return self._reason_general_spatial_temporal(query, chain)

    def _reason_location_at_time(
        self, query: ReasoningQuery, chain: list[str]
    ) -> ReasoningResult:
        """Reason about entity location at specific time."""
        chain.append("Analyzing location-at-time query")

        if not query.context_embeddings:
            return ReasoningResult(
                confidence=0.0,
                reasoning_chain=chain + ["No context embeddings provided"],
            )

        # Find entity most similar to query
        query_embedding = query.context_embeddings[0]
        best_match = None
        best_score = 0.0

        for entity in self.entities.values():
            score = self._cosine_similarity(query_embedding, entity.embedding)
            if score > best_score:
                best_score = score
                best_match = entity

        if best_match and best_match.position:
            chain.append(f"Found entity: {best_match.label}")
            chain.append(f"Position: {best_match.position}")

            return ReasoningResult(
                answer_embedding=best_match.embedding,
                answer_text=f"{best_match.label} was at position {best_match.position}",
                confidence=best_score,
                reasoning_chain=chain,
                supporting_evidence=[
                    {
                        "entity_id": best_match.entity_id,
                        "label": best_match.label,
                        "position": best_match.position,
                        "similarity": best_score,
                    }
                ],
            )

        return ReasoningResult(
            confidence=0.0,
            reasoning_chain=chain + ["No matching entity found"],
        )

    def _reason_spatial_proximity(
        self, query: ReasoningQuery, chain: list[str]
    ) -> ReasoningResult:
        """Find entities near a reference point."""
        chain.append("Analyzing spatial proximity query")

        reference_entity = None
        if query.constraints and "reference_id" in query.constraints:
            reference_entity = self.entities.get(query.constraints["reference_id"])

        if not reference_entity or not reference_entity.position:
            chain.append("No reference entity or position")
            return ReasoningResult(confidence=0.0, reasoning_chain=chain)

        ref_pos = np.array(reference_entity.position)
        nearby = []

        for entity in self.entities.values():
            if entity.entity_id == reference_entity.entity_id:
                continue
            if entity.position:
                ent_pos = np.array(entity.position)
                distance = np.linalg.norm(ref_pos - ent_pos)
                if distance < self.spatial_threshold:
                    nearby.append((entity, distance))

        nearby.sort(key=lambda x: x[1])
        chain.append(f"Found {len(nearby)} entities within threshold")

        if nearby:
            closest = nearby[0][0]
            return ReasoningResult(
                answer_embedding=closest.embedding,
                answer_text=f"Nearest: {closest.label} at distance {nearby[0][1]:.2f}",
                confidence=1.0 - nearby[0][1] / self.spatial_threshold,
                reasoning_chain=chain,
                supporting_evidence=[
                    {"entity_id": e.entity_id, "label": e.label, "distance": d}
                    for e, d in nearby[:5]
                ],
            )

        return ReasoningResult(
            confidence=0.0,
            reasoning_chain=chain + ["No nearby entities found"],
        )

    def _reason_trajectory(
        self, query: ReasoningQuery, chain: list[str]
    ) -> ReasoningResult:
        """Reason about entity movement over time."""
        chain.append("Analyzing trajectory query")

        # Get entity observations over time
        if query.constraints and "entity_id" in query.constraints:
            entity_id = query.constraints["entity_id"]

            # Find all observations (events with this entity)
            trajectory = []
            for event in self.events.values():
                if entity_id in event.participants:
                    trajectory.append(
                        {
                            "time": event.start_time,
                            "location": event.location,
                            "event": event.label,
                        }
                    )

            trajectory.sort(key=lambda x: x["time"])

            if trajectory:
                path_description = " → ".join(
                    [f"{t['location']} ({t['event']})" for t in trajectory]
                )
                return ReasoningResult(
                    answer_text=f"Path: {path_description}",
                    confidence=0.8,
                    reasoning_chain=chain + [f"Found {len(trajectory)} observations"],
                    supporting_evidence=trajectory,
                )

        return ReasoningResult(
            confidence=0.0,
            reasoning_chain=chain + ["No trajectory data available"],
        )

    def _reason_temporal_order(
        self, query: ReasoningQuery, chain: list[str]
    ) -> ReasoningResult:
        """Reason about temporal ordering of events."""
        chain.append("Analyzing temporal order query")

        # Sort events by time
        sorted_events = sorted(
            self.events.values(), key=lambda e: e.start_time
        )

        if query.constraints:
            reference_time = query.constraints.get("reference_time")
            if reference_time:
                before = [e for e in sorted_events if e.start_time < reference_time]
                after = [e for e in sorted_events if e.start_time >= reference_time]

                chain.append(f"Events before: {len(before)}, after: {len(after)}")

                return ReasoningResult(
                    answer_text=f"Before: {len(before)} events, After: {len(after)} events",
                    confidence=0.9,
                    reasoning_chain=chain,
                    supporting_evidence=[
                        {"event_id": e.event_id, "label": e.label, "time": e.start_time}
                        for e in sorted_events[:10]
                    ],
                )

        return ReasoningResult(
            confidence=0.0,
            reasoning_chain=chain + ["No temporal constraints provided"],
        )

    def _reason_general_spatial_temporal(
        self, query: ReasoningQuery, chain: list[str]
    ) -> ReasoningResult:
        """General spatial-temporal reasoning."""
        chain.append("General spatial-temporal analysis")

        return ReasoningResult(
            answer_text=f"Found {len(self.entities)} entities and {len(self.events)} events",
            confidence=0.5,
            reasoning_chain=chain,
        )


class AnalogicalReasoner(CrossModalReasoner):
    """
    Analogical reasoning across modalities.

    Handles "A is to B as C is to ?" style queries.
    Uses vector arithmetic in embedding space.
    """

    def __init__(self, embedding_dim: int = 1152):
        self.embedding_dim = embedding_dim
        self.known_analogies: list[tuple[str, str, str, str]] = []

    def reason(self, query: ReasoningQuery) -> ReasoningResult:
        """Perform analogical reasoning."""
        chain = []

        if not query.context_embeddings or len(query.context_embeddings) < 3:
            return ReasoningResult(
                confidence=0.0,
                reasoning_chain=["Need at least 3 embeddings (A, B, C) for analogy"],
            )

        # A : B :: C : ?
        a = self._to_tensor(query.context_embeddings[0])
        b = self._to_tensor(query.context_embeddings[1])
        c = self._to_tensor(query.context_embeddings[2])

        chain.append("Computing analogical relation: A → B")
        chain.append("Applying relation: C → ?")

        # Vector arithmetic: ? = C + (B - A)
        # This captures the relationship/transformation from A to B
        # and applies it to C
        relation = b - a
        d = c + relation

        # Normalize result
        d = F.normalize(d, p=2, dim=-1)

        chain.append("Computed target embedding via vector arithmetic")

        # If we have candidate embeddings, find nearest
        if (
            query.context_metadata
            and len(query.context_metadata) > 0
            and "candidates" in query.context_metadata[0]
        ):
            candidates = query.context_metadata[0]["candidates"]
            best_score = -1
            best_candidate = None

            for candidate in candidates:
                cand_tensor = self._to_tensor(candidate["embedding"])
                score = F.cosine_similarity(d.unsqueeze(0), cand_tensor.unsqueeze(0)).item()
                if score > best_score:
                    best_score = score
                    best_candidate = candidate

            if best_candidate:
                chain.append(f"Found best candidate with score {best_score:.3f}")
                return ReasoningResult(
                    answer_embedding=best_candidate["embedding"],
                    answer_text=best_candidate.get("label", "Unknown"),
                    confidence=max(0.0, min(1.0, (best_score + 1) / 2)),
                    reasoning_chain=chain,
                    supporting_evidence=[
                        {
                            "candidate": best_candidate.get("label"),
                            "similarity": best_score,
                        }
                    ],
                )

        return ReasoningResult(
            answer_embedding=d.numpy().tolist(),
            confidence=0.7,  # Computed but not validated
            reasoning_chain=chain,
        )

    def find_analogies(
        self,
        query_embedding: list[float],
        embeddings: list[list[float]],
        labels: list[str],
        top_k: int = 5,
    ) -> list[tuple[str, str, float]]:
        """
        Find analogical relationships in embedding space.

        Returns pairs (A, B) where A : query :: B : something
        """
        query = self._to_tensor(query_embedding)
        all_embeddings = torch.stack([self._to_tensor(e) for e in embeddings])

        results = []

        for i, emb_a in enumerate(all_embeddings):
            # Compute relation from query to A
            relation = emb_a - query

            # Find B where query + relation ≈ B
            for j, emb_b in enumerate(all_embeddings):
                if i == j:
                    continue

                predicted = query + relation
                score = F.cosine_similarity(
                    predicted.unsqueeze(0), emb_b.unsqueeze(0)
                ).item()

                results.append((labels[i], labels[j], score))

        results.sort(key=lambda x: x[2], reverse=True)
        return results[:top_k]


class CompositionalReasoner(CrossModalReasoner):
    """
    Compositional reasoning - combining concepts.

    Handles queries that combine multiple visual/semantic concepts.
    """

    def __init__(self, composition_method: str = "attention"):
        self.composition_method = composition_method

    def reason(self, query: ReasoningQuery) -> ReasoningResult:
        """Compose multiple embeddings based on query."""
        chain = []

        if not query.context_embeddings:
            return ReasoningResult(
                confidence=0.0,
                reasoning_chain=["No embeddings to compose"],
            )

        chain.append(f"Composing {len(query.context_embeddings)} embeddings")

        if self.composition_method == "average":
            composed = self._average_composition(query.context_embeddings)
            chain.append("Used averaging composition")
        elif self.composition_method == "weighted":
            weights = query.constraints.get("weights") if query.constraints else None
            composed = self._weighted_composition(query.context_embeddings, weights)
            chain.append("Used weighted composition")
        else:
            composed = self._attention_composition(query.context_embeddings, query)
            chain.append("Used attention-based composition")

        return ReasoningResult(
            answer_embedding=composed,
            confidence=0.8,
            reasoning_chain=chain,
        )

    def _average_composition(self, embeddings: list[list[float]]) -> list[float]:
        """Simple average of embeddings."""
        tensors = torch.stack([self._to_tensor(e) for e in embeddings])
        composed = tensors.mean(dim=0)
        composed = F.normalize(composed, p=2, dim=-1)
        return composed.numpy().tolist()

    def _weighted_composition(
        self,
        embeddings: list[list[float]],
        weights: list[float] | None = None,
    ) -> list[float]:
        """Weighted average of embeddings."""
        tensors = torch.stack([self._to_tensor(e) for e in embeddings])

        if weights is None:
            weights = [1.0 / len(embeddings)] * len(embeddings)

        weights_tensor = torch.tensor(weights).unsqueeze(-1)
        composed = (tensors * weights_tensor).sum(dim=0)
        composed = F.normalize(composed, p=2, dim=-1)
        return composed.numpy().tolist()

    def _attention_composition(
        self,
        embeddings: list[list[float]],
        query: ReasoningQuery,
    ) -> list[float]:
        """Attention-weighted composition based on query."""
        tensors = torch.stack([self._to_tensor(e) for e in embeddings])

        # Use first embedding as query for self-attention
        # In practice, you'd use a learned query
        attention_query = tensors[0]

        # Compute attention scores
        scores = torch.matmul(tensors, attention_query)
        attention_weights = F.softmax(scores, dim=0)

        # Weighted sum
        composed = (tensors * attention_weights.unsqueeze(-1)).sum(dim=0)
        composed = F.normalize(composed, p=2, dim=-1)
        return composed.numpy().tolist()
