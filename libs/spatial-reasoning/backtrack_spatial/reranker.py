"""
Spatial Reranker

Rerank results by spatial constraint accuracy and relevance.
"""

from typing import List, Optional
from dataclasses import dataclass, field
import math

import structlog

from backtrack_spatial.query_parser import SpatialQuery, SpatialRelation
from backtrack_spatial.graph_traverser import TraversalResult

logger = structlog.get_logger()


@dataclass
class RankedResult:
    """A reranked result with scoring breakdown."""
    
    memory_id: str
    subject_node: dict
    object_node: Optional[dict] = None
    relationship: Optional[dict] = None
    
    # Scores
    final_score: float = 0.0
    spatial_score: float = 0.0
    relevance_score: float = 0.0
    recency_score: float = 0.0
    
    # Explanation
    explanation: str = ""
    
    metadata: dict = field(default_factory=dict)


class SpatialReranker:
    """
    Rerank spatial query results.
    
    Scoring factors:
    - Spatial accuracy: How well the spatial relationship matches
    - Relevance: Label/attribute match quality
    - Recency: Prefer more recent memories
    - Confidence: Object detection confidence
    """
    
    def __init__(
        self,
        spatial_weight: float = 0.4,
        relevance_weight: float = 0.35,
        recency_weight: float = 0.15,
        confidence_weight: float = 0.1,
    ):
        self.spatial_weight = spatial_weight
        self.relevance_weight = relevance_weight
        self.recency_weight = recency_weight
        self.confidence_weight = confidence_weight
    
    def rerank(
        self,
        results: List[TraversalResult],
        query: SpatialQuery,
        top_k: int = 20,
    ) -> List[RankedResult]:
        """
        Rerank results based on spatial and relevance scores.
        
        Args:
            results: Traversal results to rerank
            query: Original spatial query
            top_k: Number of results to return
            
        Returns:
            Reranked results with scores
        """
        if not results:
            return []
        
        ranked = []
        for result in results:
            ranked_result = self._score_result(result, query)
            ranked.append(ranked_result)
        
        # Sort by final score descending
        ranked.sort(key=lambda x: x.final_score, reverse=True)
        
        return ranked[:top_k]
    
    def _score_result(
        self,
        result: TraversalResult,
        query: SpatialQuery,
    ) -> RankedResult:
        """Score a single result."""
        # Spatial score
        spatial_score = self._compute_spatial_score(result, query)
        
        # Relevance score
        relevance_score = self._compute_relevance_score(result, query)
        
        # Recency score (placeholder - would use timestamp)
        recency_score = 0.5  # Default neutral score
        
        # Confidence score
        confidence_score = self._compute_confidence_score(result)
        
        # Weighted combination
        final_score = (
            self.spatial_weight * spatial_score +
            self.relevance_weight * relevance_score +
            self.recency_weight * recency_score +
            self.confidence_weight * confidence_score
        )
        
        # Build explanation
        explanation = self._build_explanation(
            query, result, spatial_score, relevance_score
        )
        
        return RankedResult(
            memory_id=result.memory_id,
            subject_node=result.subject_node,
            object_node=result.object_node,
            relationship=result.relationship,
            final_score=final_score,
            spatial_score=spatial_score,
            relevance_score=relevance_score,
            recency_score=recency_score,
            explanation=explanation,
            metadata=result.metadata,
        )
    
    def _compute_spatial_score(
        self,
        result: TraversalResult,
        query: SpatialQuery,
    ) -> float:
        """Compute spatial relationship accuracy score."""
        if not query.has_spatial_constraint():
            # No spatial constraint - give neutral score
            return 0.5
        
        if not result.relationship:
            # No relationship found - low score
            return 0.1
        
        # Check if relationship type matches
        rel_type = result.relationship.get("type", "").upper()
        expected_type = query.relation.value.upper() if query.relation else ""
        
        if rel_type == expected_type:
            base_score = 1.0
        elif self._is_related_relation(rel_type, expected_type):
            base_score = 0.7
        else:
            base_score = 0.3
        
        # Bonus for distance if available
        if "distance" in result.relationship:
            distance = result.relationship["distance"]
            # Prefer closer relationships (sigmoid decay)
            distance_factor = 1.0 / (1.0 + math.exp(distance / 100 - 1))
            base_score *= (0.7 + 0.3 * distance_factor)
        
        return base_score
    
    def _is_related_relation(self, actual: str, expected: str) -> bool:
        """Check if relations are semantically related."""
        # Define relation groups
        position_group = {"LEFT_OF", "RIGHT_OF", "ABOVE", "BELOW", "ADJACENT_TO"}
        containment_group = {"CONTAINS", "CONTAINED_BY", "PART_OF"}
        proximity_group = {"NEAR", "FAR_FROM", "OVERLAPS"}
        
        for group in [position_group, containment_group, proximity_group]:
            if actual in group and expected in group:
                return True
        
        return False
    
    def _compute_relevance_score(
        self,
        result: TraversalResult,
        query: SpatialQuery,
    ) -> float:
        """Compute label/attribute relevance score."""
        subject_label = result.subject_node.get("label", "").lower()
        query_subject = query.subject.lower()
        
        # Exact match
        if subject_label == query_subject:
            label_score = 1.0
        # Partial match
        elif query_subject in subject_label or subject_label in query_subject:
            label_score = 0.8
        else:
            label_score = 0.3
        
        # Attribute matching
        if query.attributes:
            attr_matches = 0
            for attr, value in query.attributes.items():
                node_value = str(result.subject_node.get(attr, "")).lower()
                if value.lower() in node_value:
                    attr_matches += 1
            attr_score = attr_matches / len(query.attributes) if query.attributes else 1.0
        else:
            attr_score = 1.0
        
        return 0.6 * label_score + 0.4 * attr_score
    
    def _compute_confidence_score(self, result: TraversalResult) -> float:
        """Compute score based on detection confidence."""
        subject_conf = result.subject_node.get("confidence", 0.5)
        
        if result.object_node:
            object_conf = result.object_node.get("confidence", 0.5)
            return (subject_conf + object_conf) / 2
        
        return subject_conf
    
    def _build_explanation(
        self,
        query: SpatialQuery,
        result: TraversalResult,
        spatial_score: float,
        relevance_score: float,
    ) -> str:
        """Build human-readable explanation."""
        parts = []
        
        subject_label = result.subject_node.get("label", "object")
        parts.append(f"Found '{subject_label}'")
        
        if result.relationship and result.object_node:
            rel_type = result.relationship.get("type", "related to")
            object_label = result.object_node.get("label", "object")
            parts.append(f"{rel_type.lower().replace('_', ' ')} '{object_label}'")
        
        parts.append(f"(spatial: {spatial_score:.2f}, relevance: {relevance_score:.2f})")
        
        return " ".join(parts)
