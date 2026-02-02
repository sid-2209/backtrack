"""
Scene Graph Data Structures

Core data structures for representing visual scenes as graphs.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Any
import json


class RelationType(str, Enum):
    """Types of relationships in scene graphs."""
    
    # Spatial relationships
    LEFT_OF = "left_of"
    RIGHT_OF = "right_of"
    ABOVE = "above"
    BELOW = "below"
    CONTAINS = "contains"
    CONTAINED_BY = "contained_by"
    OVERLAPS = "overlaps"
    ADJACENT_TO = "adjacent_to"
    NEAR = "near"
    FAR = "far"
    
    # Functional/Interaction relationships (ISGR)
    USES = "uses"
    CONNECTED_TO = "connected_to"
    PART_OF = "part_of"
    DISPLAYS = "displays"
    ANNOTATES = "annotates"
    CONTROLS = "controls"
    
    # Temporal relationships (for video)
    APPEARS_BEFORE = "appears_before"
    APPEARS_AFTER = "appears_after"
    MOVES_TO = "moves_to"
    TRANSFORMS_INTO = "transforms_into"


@dataclass
class BoundingBox:
    """Bounding box coordinates."""
    x: float
    y: float
    width: float
    height: float
    
    @property
    def x2(self) -> float:
        return self.x + self.width
    
    @property
    def y2(self) -> float:
        return self.y + self.height
    
    @property
    def center(self) -> tuple[float, float]:
        return (self.x + self.width / 2, self.y + self.height / 2)
    
    @property
    def area(self) -> float:
        return self.width * self.height
    
    def iou(self, other: "BoundingBox") -> float:
        """Calculate Intersection over Union with another box."""
        x_left = max(self.x, other.x)
        y_top = max(self.y, other.y)
        x_right = min(self.x2, other.x2)
        y_bottom = min(self.y2, other.y2)
        
        if x_right < x_left or y_bottom < y_top:
            return 0.0
        
        intersection = (x_right - x_left) * (y_bottom - y_top)
        union = self.area + other.area - intersection
        
        return intersection / union if union > 0 else 0.0
    
    def to_dict(self) -> dict:
        return {"x": self.x, "y": self.y, "width": self.width, "height": self.height}


@dataclass
class SceneNode:
    """A node in the scene graph representing an object or region."""
    
    id: str
    label: str
    bbox: BoundingBox
    confidence: float = 1.0
    
    # Visual features
    embedding: Optional[Any] = None  # numpy array
    
    # Semantic attributes
    attributes: dict[str, Any] = field(default_factory=dict)
    
    # For text regions
    text_content: Optional[str] = None
    
    # Node type
    node_type: str = "object"  # object, region, text_region
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "label": self.label,
            "bbox": self.bbox.to_dict(),
            "confidence": self.confidence,
            "attributes": self.attributes,
            "text_content": self.text_content,
            "node_type": self.node_type,
        }


@dataclass
class SceneEdge:
    """An edge in the scene graph representing a relationship."""
    
    source_id: str
    target_id: str
    relation: RelationType
    
    # Relationship metadata
    confidence: float = 1.0
    attributes: dict[str, Any] = field(default_factory=dict)
    
    # For spatial relationships
    distance: Optional[float] = None
    
    # For temporal relationships
    delta_ms: Optional[int] = None
    
    def to_dict(self) -> dict:
        return {
            "source_id": self.source_id,
            "target_id": self.target_id,
            "relation": self.relation.value,
            "confidence": self.confidence,
            "attributes": self.attributes,
            "distance": self.distance,
            "delta_ms": self.delta_ms,
        }


@dataclass
class SceneGraph:
    """
    Complete scene graph for an image or video frame.
    
    Contains nodes (objects/regions) and edges (relationships).
    """
    
    id: str
    memory_id: Optional[str] = None
    
    # Graph structure
    nodes: list[SceneNode] = field(default_factory=list)
    edges: list[SceneEdge] = field(default_factory=list)
    
    # Scene metadata
    image_width: int = 0
    image_height: int = 0
    description: Optional[str] = None
    
    # Scene-level embedding
    scene_embedding: Optional[Any] = None
    
    # Timestamp (for video frames)
    timestamp_ms: Optional[int] = None
    frame_number: Optional[int] = None
    
    def get_node(self, node_id: str) -> Optional[SceneNode]:
        """Get node by ID."""
        for node in self.nodes:
            if node.id == node_id:
                return node
        return None
    
    def get_edges_from(self, node_id: str) -> list[SceneEdge]:
        """Get all edges originating from a node."""
        return [e for e in self.edges if e.source_id == node_id]
    
    def get_edges_to(self, node_id: str) -> list[SceneEdge]:
        """Get all edges pointing to a node."""
        return [e for e in self.edges if e.target_id == node_id]
    
    def get_nodes_by_label(self, label: str) -> list[SceneNode]:
        """Get all nodes with a specific label."""
        return [n for n in self.nodes if n.label.lower() == label.lower()]
    
    def find_related(
        self,
        node_id: str,
        relation: RelationType,
        direction: str = "outgoing",
    ) -> list[SceneNode]:
        """Find nodes related to a given node by a specific relation."""
        results = []
        
        if direction in ("outgoing", "both"):
            for edge in self.edges:
                if edge.source_id == node_id and edge.relation == relation:
                    node = self.get_node(edge.target_id)
                    if node:
                        results.append(node)
        
        if direction in ("incoming", "both"):
            for edge in self.edges:
                if edge.target_id == node_id and edge.relation == relation:
                    node = self.get_node(edge.source_id)
                    if node:
                        results.append(node)
        
        return results
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "memory_id": self.memory_id,
            "nodes": [n.to_dict() for n in self.nodes],
            "edges": [e.to_dict() for e in self.edges],
            "image_width": self.image_width,
            "image_height": self.image_height,
            "description": self.description,
            "timestamp_ms": self.timestamp_ms,
            "frame_number": self.frame_number,
        }
    
    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)
    
    @classmethod
    def from_dict(cls, data: dict) -> "SceneGraph":
        """Create SceneGraph from dictionary."""
        nodes = [
            SceneNode(
                id=n["id"],
                label=n["label"],
                bbox=BoundingBox(**n["bbox"]),
                confidence=n.get("confidence", 1.0),
                attributes=n.get("attributes", {}),
                text_content=n.get("text_content"),
                node_type=n.get("node_type", "object"),
            )
            for n in data.get("nodes", [])
        ]
        
        edges = [
            SceneEdge(
                source_id=e["source_id"],
                target_id=e["target_id"],
                relation=RelationType(e["relation"]),
                confidence=e.get("confidence", 1.0),
                attributes=e.get("attributes", {}),
                distance=e.get("distance"),
                delta_ms=e.get("delta_ms"),
            )
            for e in data.get("edges", [])
        ]
        
        return cls(
            id=data["id"],
            memory_id=data.get("memory_id"),
            nodes=nodes,
            edges=edges,
            image_width=data.get("image_width", 0),
            image_height=data.get("image_height", 0),
            description=data.get("description"),
            timestamp_ms=data.get("timestamp_ms"),
            frame_number=data.get("frame_number"),
        )
