"""
Spatial Relationship Extraction

Extracts spatial relationships between objects in an image.
Part of the ISGR (Interaction-augmented Scene Graph Reasoning) pipeline.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Optional
import math

from backtrack_scene_graph.graph import (
    SceneNode,
    SceneEdge,
    BoundingBox,
    RelationType,
)


class SpatialRelation(str, Enum):
    """Spatial relationship types."""
    LEFT_OF = "left_of"
    RIGHT_OF = "right_of"
    ABOVE = "above"
    BELOW = "below"
    CONTAINS = "contains"
    CONTAINED_BY = "contained_by"
    OVERLAPS = "overlaps"
    ADJACENT_TO = "adjacent_to"
    NEAR = "near"


@dataclass
class SpatialConfig:
    """Configuration for spatial relationship extraction."""
    
    # Thresholds for determining relationships
    overlap_iou_threshold: float = 0.1
    containment_threshold: float = 0.8  # 80% of smaller box inside larger
    adjacency_threshold: float = 50  # pixels
    near_threshold: float = 200  # pixels
    
    # Minimum confidence to include relationship
    min_confidence: float = 0.5
    
    # Whether to include reciprocal relationships (left_of -> right_of)
    include_reciprocal: bool = False


class SpatialRelationExtractor:
    """
    Extracts spatial relationships between detected objects.
    
    Relationships detected:
    - Directional: left_of, right_of, above, below
    - Containment: contains, contained_by
    - Overlap: overlaps
    - Proximity: adjacent_to, near
    """
    
    def __init__(self, config: Optional[SpatialConfig] = None):
        self.config = config or SpatialConfig()
    
    def extract(self, nodes: list[SceneNode]) -> list[SceneEdge]:
        """
        Extract all spatial relationships between nodes.
        
        Args:
            nodes: List of scene nodes with bounding boxes
        
        Returns:
            List of spatial relationship edges
        """
        edges = []
        
        for i, node_a in enumerate(nodes):
            for j, node_b in enumerate(nodes):
                if i >= j:
                    continue
                
                # Check all relationship types
                relations = self._compute_relations(node_a, node_b)
                
                for relation, confidence, distance in relations:
                    if confidence >= self.config.min_confidence:
                        edges.append(SceneEdge(
                            source_id=node_a.id,
                            target_id=node_b.id,
                            relation=relation,
                            confidence=confidence,
                            distance=distance,
                        ))
        
        return edges
    
    def _compute_relations(
        self,
        node_a: SceneNode,
        node_b: SceneNode,
    ) -> list[tuple[RelationType, float, Optional[float]]]:
        """
        Compute all applicable spatial relations between two nodes.
        
        Returns list of (relation_type, confidence, distance) tuples.
        """
        relations = []
        box_a = node_a.bbox
        box_b = node_b.bbox
        
        # Compute centers
        center_a = box_a.center
        center_b = box_b.center
        
        # Distance between centers
        distance = math.sqrt(
            (center_a[0] - center_b[0]) ** 2 + 
            (center_a[1] - center_b[1]) ** 2
        )
        
        # Check containment
        containment = self._check_containment(box_a, box_b)
        if containment:
            relations.append(containment)
        
        # Check overlap
        iou = box_a.iou(box_b)
        if iou >= self.config.overlap_iou_threshold:
            relations.append((
                RelationType.OVERLAPS,
                min(1.0, iou * 2),  # Scale IoU to confidence
                distance,
            ))
        
        # Check directional relationships (only if not overlapping significantly)
        if iou < 0.3:
            directional = self._compute_directional(box_a, box_b, center_a, center_b)
            if directional:
                relations.append((*directional, distance))
        
        # Check proximity
        if distance < self.config.adjacency_threshold:
            relations.append((
                RelationType.ADJACENT_TO,
                1.0 - (distance / self.config.adjacency_threshold),
                distance,
            ))
        elif distance < self.config.near_threshold:
            relations.append((
                RelationType.NEAR,
                1.0 - (distance / self.config.near_threshold),
                distance,
            ))
        
        return relations
    
    def _check_containment(
        self,
        box_a: BoundingBox,
        box_b: BoundingBox,
    ) -> Optional[tuple[RelationType, float, Optional[float]]]:
        """Check if one box contains the other."""
        
        # Compute intersection area
        x_left = max(box_a.x, box_b.x)
        y_top = max(box_a.y, box_b.y)
        x_right = min(box_a.x2, box_b.x2)
        y_bottom = min(box_a.y2, box_b.y2)
        
        if x_right > x_left and y_bottom > y_top:
            intersection = (x_right - x_left) * (y_bottom - y_top)
            
            # Check if A contains B
            ratio_b = intersection / box_b.area if box_b.area > 0 else 0
            if ratio_b >= self.config.containment_threshold:
                return (RelationType.CONTAINS, ratio_b, 0.0)
            
            # Check if B contains A
            ratio_a = intersection / box_a.area if box_a.area > 0 else 0
            if ratio_a >= self.config.containment_threshold:
                return (RelationType.CONTAINED_BY, ratio_a, 0.0)
        
        return None
    
    def _compute_directional(
        self,
        box_a: BoundingBox,
        box_b: BoundingBox,
        center_a: tuple[float, float],
        center_b: tuple[float, float],
    ) -> Optional[tuple[RelationType, float]]:
        """
        Compute directional relationship (left/right/above/below).
        
        Uses center positions and requires significant separation.
        """
        dx = center_b[0] - center_a[0]
        dy = center_b[1] - center_a[1]
        
        # Compute aspect of relationship
        abs_dx = abs(dx)
        abs_dy = abs(dy)
        
        # Require significant separation in one direction
        min_separation = min(box_a.width, box_b.width, box_a.height, box_b.height) * 0.5
        
        if abs_dx > abs_dy and abs_dx > min_separation:
            # Horizontal relationship
            if dx > 0:
                confidence = min(1.0, abs_dx / (abs_dx + abs_dy))
                return (RelationType.LEFT_OF, confidence)
            else:
                confidence = min(1.0, abs_dx / (abs_dx + abs_dy))
                return (RelationType.RIGHT_OF, confidence)
        
        elif abs_dy > abs_dx and abs_dy > min_separation:
            # Vertical relationship
            if dy > 0:
                confidence = min(1.0, abs_dy / (abs_dx + abs_dy))
                return (RelationType.ABOVE, confidence)
            else:
                confidence = min(1.0, abs_dy / (abs_dx + abs_dy))
                return (RelationType.BELOW, confidence)
        
        return None
