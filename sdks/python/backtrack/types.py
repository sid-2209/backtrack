"""
Backtrack SDK Type Definitions
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Any
from enum import Enum


class MemoryType(str, Enum):
    """Type of memory entry."""
    TEXT = "text"
    VISUAL = "visual"
    VIDEO = "video"


@dataclass
class BoundingBox:
    """Bounding box coordinates."""
    x: float
    y: float
    width: float
    height: float
    
    def to_dict(self) -> dict:
        return {"x": self.x, "y": self.y, "width": self.width, "height": self.height}


@dataclass
class SceneNode:
    """A node in a scene graph."""
    id: str
    label: str
    bbox: BoundingBox
    confidence: float = 1.0
    attributes: dict = field(default_factory=dict)
    text_content: Optional[str] = None


@dataclass
class SceneEdge:
    """An edge in a scene graph."""
    source_id: str
    target_id: str
    relation: str
    confidence: float = 1.0
    distance: Optional[float] = None


@dataclass
class SceneGraph:
    """Scene graph representation of an image."""
    id: str
    memory_id: str
    nodes: list[SceneNode]
    edges: list[SceneEdge]
    image_width: int
    image_height: int
    description: Optional[str] = None


@dataclass
class SaliencyRegion:
    """A region of high attention in an image."""
    bbox: BoundingBox
    score: float
    label: Optional[str] = None


@dataclass
class AttentionMap:
    """VLM attention heatmap."""
    id: str
    memory_id: str
    vlm_model: str
    heatmap_url: str
    saliency_regions: list[SaliencyRegion]
    task_context: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class ResolutionUrls:
    """Multi-resolution image URLs."""
    thumbnail: Optional[str] = None
    medium: Optional[str] = None
    full: Optional[str] = None


@dataclass
class Memory:
    """A memory entry in Backtrack."""
    id: str
    user_id: str
    content: str
    memory_type: MemoryType
    
    # Visual-specific
    visual_content_url: Optional[str] = None
    resolution_urls: Optional[ResolutionUrls] = None
    has_scene_graph: bool = False
    has_attention_map: bool = False
    
    # Metadata
    metadata: dict = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    
    # Similarity (populated in query results)
    similarity: Optional[float] = None


@dataclass
class VisualMemoryResult:
    """Result from storing a visual memory."""
    memory: Memory
    scene_graph: Optional[SceneGraph] = None
    attention_map: Optional[AttentionMap] = None
    embedding_model: str = ""
    processing_time_ms: int = 0


@dataclass
class VideoFrame:
    """A frame from a video memory."""
    id: str
    video_id: str
    frame_number: int
    timestamp_ms: int
    is_keyframe: bool
    frame_url: str
    thumbnail_url: Optional[str] = None
    scene_graph: Optional[SceneGraph] = None


@dataclass
class VideoMemoryResult:
    """Result from storing a video memory."""
    id: str
    memory_id: str
    duration_ms: int
    fps: float
    keyframe_count: int
    processing_status: str
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class QueryResult:
    """Result from a memory query."""
    memories: list[Memory]
    total_count: int
    query_time_ms: int
    scene_graphs: Optional[list[SceneGraph]] = None
    attention_maps: Optional[list[AttentionMap]] = None
