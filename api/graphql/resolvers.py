"""
Backtrack GraphQL Resolvers

Strawberry GraphQL types and resolvers for the Backtrack Memory Layer.
Provides flexible querying for complex memory operations.
"""

from __future__ import annotations

import base64
import time
from datetime import datetime, timezone
from typing import Optional, Annotated, Any
from dataclasses import dataclass
from enum import Enum

import strawberry
from strawberry import ID
from strawberry.fastapi import GraphQLRouter
from strawberry.scalars import JSON, Base64
from strawberry.types import Info
import httpx


# =============================================================================
# Configuration
# =============================================================================

class ServiceConfig:
    """Service URLs configuration."""
    embedding_service_url: str = "http://localhost:8001"
    scene_graph_service_url: str = "http://localhost:8002"
    ingestion_service_url: str = "http://localhost:8003"
    query_service_url: str = "http://localhost:8004"
    attention_service_url: str = "http://localhost:8005"
    lifecycle_service_url: str = "http://localhost:8006"
    video_service_url: str = "http://localhost:8007"


config = ServiceConfig()

# HTTP client
_http_client: Optional[httpx.AsyncClient] = None


async def get_client() -> httpx.AsyncClient:
    """Get shared HTTP client."""
    global _http_client
    if _http_client is None:
        _http_client = httpx.AsyncClient(timeout=60.0)
    return _http_client


# =============================================================================
# Scalar Types
# =============================================================================

@strawberry.scalar
class DateTime:
    """DateTime scalar type."""
    
    @staticmethod
    def serialize(value: datetime) -> str:
        return value.isoformat()
    
    @staticmethod
    def parse_value(value: str) -> datetime:
        return datetime.fromisoformat(value)


# =============================================================================
# Enums
# =============================================================================

@strawberry.enum
class SpatialRelationType(Enum):
    """Types of spatial relationships between objects."""
    LEFT_OF = "left_of"
    RIGHT_OF = "right_of"
    ABOVE = "above"
    BELOW = "below"
    CONTAINS = "contains"
    CONTAINED_BY = "contained_by"
    OVERLAPS = "overlaps"
    ADJACENT_TO = "adjacent_to"
    CONNECTED_TO = "connected_to"
    PART_OF = "part_of"
    USES = "uses"
    DISPLAYS = "displays"
    ANNOTATES = "annotates"


@strawberry.enum
class VideoProcessingStage(Enum):
    """Stages of video processing."""
    UPLOADING = "uploading"
    EXTRACTING = "extracting"
    EMBEDDING = "embedding"
    GRAPHING = "graphing"
    COMPLETE = "complete"
    FAILED = "failed"


# =============================================================================
# Types
# =============================================================================

@strawberry.type
class BoundingBox:
    """Bounding box for object detection."""
    x: float
    y: float
    width: float
    height: float


@strawberry.type
class Embedding:
    """Vector embedding with metadata."""
    values: list[float]
    dimension: int
    model: str


@strawberry.type
class ImageUrls:
    """Multi-resolution image URLs."""
    thumbnail: Optional[str]
    medium: Optional[str]
    full: str


@strawberry.type
class ObjectDetection:
    """Detected object in an image."""
    id: ID
    label: str
    bbox: BoundingBox
    confidence: float
    embedding: Optional[Embedding]
    attributes: Optional[JSON]


@strawberry.type
class SpatialRelationship:
    """Spatial relationship between objects."""
    subject_id: ID
    relation: SpatialRelationType
    object_id: ID
    distance: Optional[float]
    confidence: float


@strawberry.type
class SceneGraph:
    """Scene graph representing objects and relationships."""
    id: ID
    memory_id: ID
    objects: list[ObjectDetection]
    relationships: list[SpatialRelationship]
    description: Optional[str]
    created_at: datetime


@strawberry.type
class SaliencyRegion:
    """Region of visual attention/saliency."""
    bbox: BoundingBox
    score: float
    label: Optional[str]


@strawberry.type
class AttentionMap:
    """Visual attention map for a memory."""
    id: ID
    memory_id: ID
    model: str
    heatmap_url: Optional[str]
    attention_embedding: Optional[Embedding]
    saliency_regions: list[SaliencyRegion]
    task_context: Optional[str]
    created_at: datetime


@strawberry.type
class VisualMemory:
    """A visual memory entry."""
    id: ID
    user_id: str
    tenant_id: str
    content: Optional[str]
    scene_embedding: Optional[Embedding]
    text_embedding: Optional[Embedding]
    objects: list[ObjectDetection]
    scene_graph: Optional[SceneGraph]
    attention_map: Optional[AttentionMap]
    image_urls: ImageUrls
    metadata: Optional[JSON]
    created_at: datetime
    updated_at: datetime


@strawberry.type
class VideoKeyframe:
    """A keyframe extracted from a video."""
    frame_number: int
    timestamp_ms: int
    frame_url: str
    thumbnail_url: Optional[str]
    is_scene_change: bool
    scene_change_score: Optional[float]
    scene_graph: Optional[SceneGraph]


@strawberry.type
class VideoMemory:
    """A video memory entry."""
    id: ID
    memory_id: ID
    user_id: str
    duration_ms: int
    fps: float
    width: int
    height: int
    keyframes: list[VideoKeyframe]
    metadata: Optional[JSON]
    created_at: datetime


@strawberry.type
class VideoMoment:
    """A specific moment in a video matching a query."""
    video_id: ID
    frame_number: int
    timestamp_ms: int
    frame_url: str
    score: float
    context: Optional[str]


# =============================================================================
# Connection Types (Pagination)
# =============================================================================

@strawberry.type
class PageInfo:
    """Pagination information."""
    has_next_page: bool
    has_previous_page: bool
    start_cursor: Optional[str]
    end_cursor: Optional[str]


@strawberry.type
class VisualMemoryEdge:
    """Edge in visual memory connection."""
    node: VisualMemory
    cursor: str
    similarity: Optional[float]


@strawberry.type
class VisualMemoryConnection:
    """Paginated connection of visual memories."""
    edges: list[VisualMemoryEdge]
    page_info: PageInfo
    total_count: int


@strawberry.type
class VisualMemoryResult:
    """Visual memory with similarity score."""
    memory: VisualMemory
    similarity: float


@strawberry.type
class QueryMetrics:
    """Metrics for query execution."""
    query_time_ms: int
    vector_search_time_ms: Optional[int]
    graph_search_time_ms: Optional[int]
    fusion_time_ms: Optional[int]


# =============================================================================
# Analytics Types
# =============================================================================

@strawberry.type
class DayCount:
    """Count per day."""
    date: str
    count: int


@strawberry.type
class LabelCount:
    """Count per label."""
    label: str
    count: int


@strawberry.type
class MemoryStats:
    """Statistics about stored memories."""
    total_memories: int
    total_videos: int
    total_scene_graphs: int
    total_attention_maps: int
    storage_used_bytes: int
    memory_count_by_day: list[DayCount]
    top_object_labels: list[LabelCount]


# =============================================================================
# Input Types
# =============================================================================

@strawberry.input
class VisualContentInput:
    """Input for visual content."""
    image_bytes: Optional[str] = None  # Base64 encoded
    image_url: Optional[str] = None
    base64_data: Optional[str] = None
    mime_type: Optional[str] = None


@strawberry.input
class StoreVisualMemoryInput:
    """Input for storing a visual memory."""
    user_id: str
    tenant_id: Optional[str] = None
    visual_content: VisualContentInput
    content: Optional[str] = None
    extract_scene_graph: bool = True
    store_multi_resolution: bool = True
    attention_data: Optional[str] = None  # Base64 encoded
    attention_model: Optional[str] = None
    metadata: Optional[JSON] = None


@strawberry.input
class QueryVisualMemoryInput:
    """Input for querying visual memories."""
    user_id: str
    text: str
    top_k: int = 10
    min_similarity: float = 0.0
    include_scene_graph: bool = False
    include_attention: bool = False
    metadata_filter: Optional[JSON] = None


@strawberry.input
class FindSimilarInput:
    """Input for finding similar visuals."""
    user_id: str
    reference_image: VisualContentInput
    top_k: int = 10
    min_similarity: float = 0.5


@strawberry.input
class SpatialConstraintInput:
    """Input for spatial query constraints."""
    subject: str
    relation: SpatialRelationType
    object: str
    attributes: Optional[JSON] = None


@strawberry.input
class SpatialQueryInput:
    """Input for spatial queries."""
    user_id: str
    constraints: list[SpatialConstraintInput]
    text_query: Optional[str] = None
    top_k: int = 10


@strawberry.input
class HybridQueryInput:
    """Input for hybrid queries combining multiple modalities."""
    user_id: str
    text_query: Optional[str] = None
    reference_image: Optional[VisualContentInput] = None
    spatial_constraints: Optional[list[SpatialConstraintInput]] = None
    top_k: int = 20
    vector_weight: float = 0.6
    include_scene_graph: bool = False
    include_attention: bool = False


@strawberry.input
class StoreVideoInput:
    """Input for storing a video."""
    user_id: str
    tenant_id: Optional[str] = None
    video_url: Optional[str] = None
    video_bytes: Optional[str] = None  # Base64 encoded
    content: Optional[str] = None
    extract_keyframes: bool = True
    generate_scene_graphs: bool = True
    track_objects: bool = False
    keyframe_interval_sec: float = 2.0
    metadata: Optional[JSON] = None


@strawberry.input
class FindMomentsInput:
    """Input for finding moments in a video."""
    user_id: str
    video_id: ID
    query: str
    top_k: int = 10


@strawberry.input
class CaptureAttentionInput:
    """Input for capturing attention data."""
    memory_id: ID
    model: str
    attention_data: str  # Base64 encoded
    original_image: Optional[VisualContentInput] = None
    task_context: Optional[str] = None
    layer_weights: Optional[list[float]] = None


# =============================================================================
# Payload Types
# =============================================================================

@strawberry.type
class StoreVisualMemoryPayload:
    """Payload for store visual memory mutation."""
    memory: VisualMemory
    processing_time_ms: int


@strawberry.type
class DeletePayload:
    """Payload for delete mutations."""
    success: bool
    id: ID


@strawberry.type
class BulkDeletePayload:
    """Payload for bulk delete mutations."""
    success: bool
    deleted_count: int
    failed_ids: list[ID]


@strawberry.type
class PurgePayload:
    """Payload for purge mutations."""
    success: bool
    purged_count: int


@strawberry.type
class CaptureAttentionPayload:
    """Payload for capture attention mutation."""
    attention_map: AttentionMap
    processing_time_ms: int


@strawberry.type
class StoreVideoPayload:
    """Payload for store video mutation."""
    video_memory: VideoMemory
    processing_time_ms: int


@strawberry.type
class VideoProcessingUpdate:
    """Real-time video processing update."""
    video_id: ID
    stage: VideoProcessingStage
    progress: float
    message: Optional[str]


# =============================================================================
# Helper Functions
# =============================================================================

def dict_to_visual_memory(data: dict) -> VisualMemory:
    """Convert API response to VisualMemory type."""
    return VisualMemory(
        id=strawberry.ID(data.get("id", "")),
        user_id=data.get("user_id", ""),
        tenant_id=data.get("tenant_id", "default"),
        content=data.get("content"),
        scene_embedding=None,  # Usually not returned in queries
        text_embedding=None,
        objects=[
            ObjectDetection(
                id=strawberry.ID(obj.get("id", "")),
                label=obj.get("label", ""),
                bbox=BoundingBox(
                    x=obj.get("bbox", {}).get("x", 0),
                    y=obj.get("bbox", {}).get("y", 0),
                    width=obj.get("bbox", {}).get("width", 0),
                    height=obj.get("bbox", {}).get("height", 0),
                ),
                confidence=obj.get("confidence", 0),
                embedding=None,
                attributes=obj.get("attributes"),
            )
            for obj in data.get("objects", [])
        ],
        scene_graph=None,  # Loaded separately if requested
        attention_map=None,
        image_urls=ImageUrls(
            thumbnail=data.get("image_urls", {}).get("thumbnail"),
            medium=data.get("image_urls", {}).get("medium"),
            full=data.get("image_urls", {}).get("full", ""),
        ),
        metadata=data.get("metadata"),
        created_at=datetime.fromisoformat(data["created_at"]) if "created_at" in data else datetime.now(timezone.utc),
        updated_at=datetime.fromisoformat(data["updated_at"]) if "updated_at" in data else datetime.now(timezone.utc),
    )


def dict_to_scene_graph(data: dict) -> SceneGraph:
    """Convert API response to SceneGraph type."""
    return SceneGraph(
        id=strawberry.ID(data.get("id", "")),
        memory_id=strawberry.ID(data.get("memory_id", "")),
        objects=[
            ObjectDetection(
                id=strawberry.ID(obj.get("id", "")),
                label=obj.get("label", ""),
                bbox=BoundingBox(
                    x=obj.get("bbox", {}).get("x", 0),
                    y=obj.get("bbox", {}).get("y", 0),
                    width=obj.get("bbox", {}).get("width", 0),
                    height=obj.get("bbox", {}).get("height", 0),
                ),
                confidence=obj.get("confidence", 0),
                embedding=None,
                attributes=obj.get("attributes"),
            )
            for obj in data.get("objects", [])
        ],
        relationships=[
            SpatialRelationship(
                subject_id=strawberry.ID(rel.get("subject_id", "")),
                relation=SpatialRelationType(rel.get("relation", "adjacent_to")),
                object_id=strawberry.ID(rel.get("object_id", "")),
                distance=rel.get("distance"),
                confidence=rel.get("confidence", 0),
            )
            for rel in data.get("relationships", [])
        ],
        description=data.get("description"),
        created_at=datetime.fromisoformat(data["created_at"]) if "created_at" in data else datetime.now(timezone.utc),
    )


# =============================================================================
# Query Resolvers
# =============================================================================

@strawberry.type
class Query:
    """GraphQL Query resolvers."""
    
    @strawberry.field
    async def visual_memory(
        self,
        id: ID,
        user_id: str,
    ) -> Optional[VisualMemory]:
        """Get a single visual memory by ID."""
        client = await get_client()
        try:
            response = await client.get(
                f"{config.query_service_url}/memories/{id}",
                params={"user_id": user_id}
            )
            if response.status_code == 200:
                return dict_to_visual_memory(response.json())
            return None
        except Exception:
            return None
    
    @strawberry.field
    async def visual_memories(
        self,
        user_id: str,
        first: int = 20,
        after: Optional[str] = None,
        metadata_filter: Optional[JSON] = None,
    ) -> VisualMemoryConnection:
        """Get paginated visual memories."""
        client = await get_client()
        
        params = {
            "user_id": user_id,
            "limit": first,
        }
        if after:
            params["cursor"] = after
        
        try:
            response = await client.get(
                f"{config.query_service_url}/memories",
                params=params
            )
            
            if response.status_code != 200:
                return VisualMemoryConnection(
                    edges=[],
                    page_info=PageInfo(
                        has_next_page=False,
                        has_previous_page=False,
                        start_cursor=None,
                        end_cursor=None,
                    ),
                    total_count=0,
                )
            
            data = response.json()
            memories = data.get("memories", [])
            
            edges = [
                VisualMemoryEdge(
                    node=dict_to_visual_memory(m),
                    cursor=m.get("id", ""),
                    similarity=None,
                )
                for m in memories
            ]
            
            return VisualMemoryConnection(
                edges=edges,
                page_info=PageInfo(
                    has_next_page=data.get("has_more", False),
                    has_previous_page=after is not None,
                    start_cursor=edges[0].cursor if edges else None,
                    end_cursor=edges[-1].cursor if edges else None,
                ),
                total_count=data.get("total_count", len(memories)),
            )
        except Exception:
            return VisualMemoryConnection(
                edges=[],
                page_info=PageInfo(
                    has_next_page=False,
                    has_previous_page=False,
                    start_cursor=None,
                    end_cursor=None,
                ),
                total_count=0,
            )
    
    @strawberry.field
    async def query_visual_memories(
        self,
        input: QueryVisualMemoryInput,
    ) -> list[VisualMemoryResult]:
        """Query visual memories by text."""
        client = await get_client()
        
        try:
            response = await client.post(
                f"{config.query_service_url}/query/text",
                json={
                    "query": input.text,
                    "user_id": input.user_id,
                    "limit": input.top_k,
                    "min_similarity": input.min_similarity,
                }
            )
            
            if response.status_code != 200:
                return []
            
            results = response.json().get("results", [])
            return [
                VisualMemoryResult(
                    memory=dict_to_visual_memory(r),
                    similarity=r.get("similarity", 0),
                )
                for r in results
            ]
        except Exception:
            return []
    
    @strawberry.field
    async def find_similar_visuals(
        self,
        input: FindSimilarInput,
    ) -> list[VisualMemoryResult]:
        """Find visually similar images."""
        client = await get_client()
        
        try:
            payload = {
                "user_id": input.user_id,
                "limit": input.top_k,
                "min_similarity": input.min_similarity,
            }
            
            if input.reference_image.image_url:
                payload["image_url"] = input.reference_image.image_url
            elif input.reference_image.base64_data:
                payload["image_base64"] = input.reference_image.base64_data
            
            response = await client.post(
                f"{config.query_service_url}/query/image",
                json=payload
            )
            
            if response.status_code != 200:
                return []
            
            results = response.json().get("results", [])
            return [
                VisualMemoryResult(
                    memory=dict_to_visual_memory(r),
                    similarity=r.get("similarity", 0),
                )
                for r in results
            ]
        except Exception:
            return []
    
    @strawberry.field
    async def spatial_query(
        self,
        input: SpatialQueryInput,
    ) -> list[VisualMemoryResult]:
        """Query memories with spatial constraints."""
        client = await get_client()
        
        try:
            constraints = [
                {
                    "subject": c.subject,
                    "relation": c.relation.value,
                    "object": c.object,
                }
                for c in input.constraints
            ]
            
            response = await client.post(
                f"{config.query_service_url}/query/spatial",
                json={
                    "user_id": input.user_id,
                    "constraints": constraints,
                    "text_query": input.text_query,
                    "limit": input.top_k,
                }
            )
            
            if response.status_code != 200:
                return []
            
            results = response.json().get("results", [])
            return [
                VisualMemoryResult(
                    memory=dict_to_visual_memory(r),
                    similarity=r.get("similarity", 0),
                )
                for r in results
            ]
        except Exception:
            return []
    
    @strawberry.field
    async def hybrid_query(
        self,
        input: HybridQueryInput,
    ) -> list[VisualMemoryResult]:
        """Hybrid query combining multiple modalities."""
        client = await get_client()
        
        try:
            payload: dict[str, Any] = {
                "user_id": input.user_id,
                "limit": input.top_k,
                "vector_weight": input.vector_weight,
            }
            
            if input.text_query:
                payload["text_query"] = input.text_query
            
            if input.reference_image:
                if input.reference_image.image_url:
                    payload["image_url"] = input.reference_image.image_url
                elif input.reference_image.base64_data:
                    payload["image_base64"] = input.reference_image.base64_data
            
            if input.spatial_constraints:
                payload["spatial_constraints"] = [
                    {
                        "subject": c.subject,
                        "relation": c.relation.value,
                        "object": c.object,
                    }
                    for c in input.spatial_constraints
                ]
            
            response = await client.post(
                f"{config.query_service_url}/query/hybrid",
                json=payload
            )
            
            if response.status_code != 200:
                return []
            
            results = response.json().get("results", [])
            return [
                VisualMemoryResult(
                    memory=dict_to_visual_memory(r),
                    similarity=r.get("similarity", 0),
                )
                for r in results
            ]
        except Exception:
            return []
    
    @strawberry.field
    async def scene_graph(
        self,
        memory_id: ID,
    ) -> Optional[SceneGraph]:
        """Get scene graph for a memory."""
        client = await get_client()
        
        try:
            response = await client.get(
                f"{config.scene_graph_service_url}/scene-graph/{memory_id}"
            )
            
            if response.status_code == 200:
                return dict_to_scene_graph(response.json())
            return None
        except Exception:
            return None
    
    @strawberry.field
    async def query_scene_graphs(
        self,
        user_id: str,
        constraints: list[SpatialConstraintInput],
        top_k: int = 10,
    ) -> list[SceneGraph]:
        """Query scene graphs by spatial constraints."""
        client = await get_client()
        
        try:
            constraint_dicts = [
                {
                    "subject": c.subject,
                    "relation": c.relation.value,
                    "object": c.object,
                }
                for c in constraints
            ]
            
            response = await client.post(
                f"{config.scene_graph_service_url}/query",
                json={
                    "user_id": user_id,
                    "constraints": constraint_dicts,
                    "limit": top_k,
                }
            )
            
            if response.status_code != 200:
                return []
            
            graphs = response.json().get("scene_graphs", [])
            return [dict_to_scene_graph(g) for g in graphs]
        except Exception:
            return []
    
    @strawberry.field
    async def attention_map(
        self,
        memory_id: ID,
    ) -> Optional[AttentionMap]:
        """Get attention map for a memory."""
        client = await get_client()
        
        try:
            response = await client.get(
                f"{config.attention_service_url}/attention/{memory_id}"
            )
            
            if response.status_code != 200:
                return None
            
            data = response.json()
            return AttentionMap(
                id=strawberry.ID(data.get("id", "")),
                memory_id=strawberry.ID(data.get("memory_id", "")),
                model=data.get("model", ""),
                heatmap_url=data.get("heatmap_url"),
                attention_embedding=None,
                saliency_regions=[
                    SaliencyRegion(
                        bbox=BoundingBox(
                            x=r.get("bbox", {}).get("x", 0),
                            y=r.get("bbox", {}).get("y", 0),
                            width=r.get("bbox", {}).get("width", 0),
                            height=r.get("bbox", {}).get("height", 0),
                        ),
                        score=r.get("score", 0),
                        label=r.get("label"),
                    )
                    for r in data.get("saliency_regions", [])
                ],
                task_context=data.get("task_context"),
                created_at=datetime.fromisoformat(data["created_at"]) if "created_at" in data else datetime.now(timezone.utc),
            )
        except Exception:
            return None
    
    @strawberry.field
    async def query_by_attention(
        self,
        attention_embedding: list[float],
        model_filter: Optional[str] = None,
        top_k: int = 10,
    ) -> list[AttentionMap]:
        """Query memories by attention embedding."""
        client = await get_client()
        
        try:
            response = await client.post(
                f"{config.attention_service_url}/query",
                json={
                    "embedding": attention_embedding,
                    "model": model_filter,
                    "limit": top_k,
                }
            )
            
            if response.status_code != 200:
                return []
            
            # Parse and return attention maps
            return []  # Would need to parse response
        except Exception:
            return []
    
    @strawberry.field
    async def video_memory(
        self,
        id: ID,
        user_id: str,
    ) -> Optional[VideoMemory]:
        """Get a video memory by ID."""
        client = await get_client()
        
        try:
            response = await client.get(
                f"{config.video_service_url}/videos/{id}",
                params={"user_id": user_id}
            )
            
            if response.status_code != 200:
                return None
            
            data = response.json()
            return VideoMemory(
                id=strawberry.ID(data.get("id", "")),
                memory_id=strawberry.ID(data.get("memory_id", "")),
                user_id=data.get("user_id", ""),
                duration_ms=data.get("duration_ms", 0),
                fps=data.get("fps", 0),
                width=data.get("width", 0),
                height=data.get("height", 0),
                keyframes=[
                    VideoKeyframe(
                        frame_number=kf.get("frame_number", 0),
                        timestamp_ms=kf.get("timestamp_ms", 0),
                        frame_url=kf.get("frame_url", ""),
                        thumbnail_url=kf.get("thumbnail_url"),
                        is_scene_change=kf.get("is_scene_change", False),
                        scene_change_score=kf.get("scene_change_score"),
                        scene_graph=None,
                    )
                    for kf in data.get("keyframes", [])
                ],
                metadata=data.get("metadata"),
                created_at=datetime.fromisoformat(data["created_at"]) if "created_at" in data else datetime.now(timezone.utc),
            )
        except Exception:
            return None
    
    @strawberry.field
    async def find_moments(
        self,
        input: FindMomentsInput,
    ) -> list[VideoMoment]:
        """Find moments in a video matching a query."""
        client = await get_client()
        
        try:
            response = await client.post(
                f"{config.video_service_url}/videos/{input.video_id}/moments",
                json={
                    "query": input.query,
                    "user_id": input.user_id,
                    "limit": input.top_k,
                }
            )
            
            if response.status_code != 200:
                return []
            
            moments = response.json().get("moments", [])
            return [
                VideoMoment(
                    video_id=strawberry.ID(m.get("video_id", "")),
                    frame_number=m.get("frame_number", 0),
                    timestamp_ms=m.get("timestamp_ms", 0),
                    frame_url=m.get("frame_url", ""),
                    score=m.get("score", 0),
                    context=m.get("context"),
                )
                for m in moments
            ]
        except Exception:
            return []
    
    @strawberry.field
    async def memory_stats(
        self,
        user_id: str,
        tenant_id: Optional[str] = None,
    ) -> MemoryStats:
        """Get memory statistics."""
        client = await get_client()
        
        try:
            params = {"user_id": user_id}
            if tenant_id:
                params["tenant_id"] = tenant_id
            
            response = await client.get(
                f"{config.lifecycle_service_url}/stats",
                params=params
            )
            
            if response.status_code != 200:
                return MemoryStats(
                    total_memories=0,
                    total_videos=0,
                    total_scene_graphs=0,
                    total_attention_maps=0,
                    storage_used_bytes=0,
                    memory_count_by_day=[],
                    top_object_labels=[],
                )
            
            data = response.json()
            return MemoryStats(
                total_memories=data.get("total_memories", 0),
                total_videos=data.get("total_videos", 0),
                total_scene_graphs=data.get("total_scene_graphs", 0),
                total_attention_maps=data.get("total_attention_maps", 0),
                storage_used_bytes=data.get("storage_used_bytes", 0),
                memory_count_by_day=[
                    DayCount(date=d["date"], count=d["count"])
                    for d in data.get("memory_count_by_day", [])
                ],
                top_object_labels=[
                    LabelCount(label=l["label"], count=l["count"])
                    for l in data.get("top_object_labels", [])
                ],
            )
        except Exception:
            return MemoryStats(
                total_memories=0,
                total_videos=0,
                total_scene_graphs=0,
                total_attention_maps=0,
                storage_used_bytes=0,
                memory_count_by_day=[],
                top_object_labels=[],
            )


# =============================================================================
# Mutation Resolvers
# =============================================================================

@strawberry.type
class Mutation:
    """GraphQL Mutation resolvers."""
    
    @strawberry.mutation
    async def store_visual_memory(
        self,
        input: StoreVisualMemoryInput,
    ) -> StoreVisualMemoryPayload:
        """Store a new visual memory."""
        client = await get_client()
        start_time = time.time()
        
        payload: dict[str, Any] = {
            "user_id": input.user_id,
            "generate_scene_graph": input.extract_scene_graph,
        }
        
        if input.tenant_id:
            payload["tenant_id"] = input.tenant_id
        if input.content:
            payload["content"] = input.content
        if input.metadata:
            payload["metadata"] = input.metadata
        
        if input.visual_content.image_url:
            payload["image_url"] = input.visual_content.image_url
        elif input.visual_content.base64_data:
            payload["image_base64"] = input.visual_content.base64_data
        
        response = await client.post(
            f"{config.ingestion_service_url}/ingest",
            json=payload
        )
        
        if response.status_code != 200:
            raise Exception(f"Failed to store memory: {response.text}")
        
        data = response.json()
        processing_time_ms = int((time.time() - start_time) * 1000)
        
        return StoreVisualMemoryPayload(
            memory=dict_to_visual_memory(data),
            processing_time_ms=processing_time_ms,
        )
    
    @strawberry.mutation
    async def delete_visual_memory(
        self,
        id: ID,
        user_id: str,
    ) -> DeletePayload:
        """Delete a visual memory."""
        client = await get_client()
        
        response = await client.delete(
            f"{config.lifecycle_service_url}/memories/{id}",
            params={"user_id": user_id}
        )
        
        return DeletePayload(
            success=response.status_code == 200,
            id=id,
        )
    
    @strawberry.mutation
    async def update_visual_memory_metadata(
        self,
        id: ID,
        user_id: str,
        metadata: JSON,
    ) -> VisualMemory:
        """Update metadata for a visual memory."""
        client = await get_client()
        
        response = await client.patch(
            f"{config.lifecycle_service_url}/memories/{id}/metadata",
            json={"metadata": metadata},
            params={"user_id": user_id}
        )
        
        if response.status_code != 200:
            raise Exception(f"Failed to update metadata: {response.text}")
        
        return dict_to_visual_memory(response.json())
    
    @strawberry.mutation
    async def regenerate_scene_graph(
        self,
        memory_id: ID,
    ) -> SceneGraph:
        """Regenerate scene graph for a memory."""
        client = await get_client()
        
        response = await client.post(
            f"{config.scene_graph_service_url}/regenerate/{memory_id}"
        )
        
        if response.status_code != 200:
            raise Exception(f"Failed to regenerate scene graph: {response.text}")
        
        return dict_to_scene_graph(response.json())
    
    @strawberry.mutation
    async def capture_attention(
        self,
        input: CaptureAttentionInput,
    ) -> CaptureAttentionPayload:
        """Capture attention data for a memory."""
        client = await get_client()
        start_time = time.time()
        
        payload: dict[str, Any] = {
            "memory_id": str(input.memory_id),
            "model": input.model,
            "attention_data": input.attention_data,
        }
        
        if input.task_context:
            payload["task_context"] = input.task_context
        if input.layer_weights:
            payload["layer_weights"] = input.layer_weights
        
        response = await client.post(
            f"{config.attention_service_url}/capture",
            json=payload
        )
        
        if response.status_code != 200:
            raise Exception(f"Failed to capture attention: {response.text}")
        
        data = response.json()
        processing_time_ms = int((time.time() - start_time) * 1000)
        
        return CaptureAttentionPayload(
            attention_map=AttentionMap(
                id=strawberry.ID(data.get("id", "")),
                memory_id=strawberry.ID(data.get("memory_id", "")),
                model=data.get("model", ""),
                heatmap_url=data.get("heatmap_url"),
                attention_embedding=None,
                saliency_regions=[],
                task_context=data.get("task_context"),
                created_at=datetime.now(timezone.utc),
            ),
            processing_time_ms=processing_time_ms,
        )
    
    @strawberry.mutation
    async def store_video(
        self,
        input: StoreVideoInput,
    ) -> StoreVideoPayload:
        """Store a new video."""
        client = await get_client()
        start_time = time.time()
        
        payload: dict[str, Any] = {
            "user_id": input.user_id,
            "extract_keyframes": input.extract_keyframes,
            "generate_scene_graphs": input.generate_scene_graphs,
            "track_objects": input.track_objects,
            "keyframe_interval_sec": input.keyframe_interval_sec,
        }
        
        if input.tenant_id:
            payload["tenant_id"] = input.tenant_id
        if input.video_url:
            payload["video_url"] = input.video_url
        if input.video_bytes:
            payload["video_bytes"] = input.video_bytes
        if input.content:
            payload["content"] = input.content
        if input.metadata:
            payload["metadata"] = input.metadata
        
        response = await client.post(
            f"{config.video_service_url}/ingest",
            json=payload
        )
        
        if response.status_code != 200:
            raise Exception(f"Failed to store video: {response.text}")
        
        data = response.json()
        processing_time_ms = int((time.time() - start_time) * 1000)
        
        return StoreVideoPayload(
            video_memory=VideoMemory(
                id=strawberry.ID(data.get("id", "")),
                memory_id=strawberry.ID(data.get("memory_id", "")),
                user_id=data.get("user_id", ""),
                duration_ms=data.get("duration_ms", 0),
                fps=data.get("fps", 0),
                width=data.get("width", 0),
                height=data.get("height", 0),
                keyframes=[],
                metadata=data.get("metadata"),
                created_at=datetime.now(timezone.utc),
            ),
            processing_time_ms=processing_time_ms,
        )
    
    @strawberry.mutation
    async def delete_video(
        self,
        id: ID,
        user_id: str,
    ) -> DeletePayload:
        """Delete a video."""
        client = await get_client()
        
        response = await client.delete(
            f"{config.video_service_url}/videos/{id}",
            params={"user_id": user_id}
        )
        
        return DeletePayload(
            success=response.status_code == 200,
            id=id,
        )
    
    @strawberry.mutation
    async def bulk_delete_memories(
        self,
        user_id: str,
        memory_ids: list[ID],
    ) -> BulkDeletePayload:
        """Bulk delete memories."""
        client = await get_client()
        
        response = await client.post(
            f"{config.lifecycle_service_url}/bulk-delete",
            json={
                "user_id": user_id,
                "memory_ids": [str(id) for id in memory_ids],
            }
        )
        
        if response.status_code != 200:
            return BulkDeletePayload(
                success=False,
                deleted_count=0,
                failed_ids=memory_ids,
            )
        
        data = response.json()
        return BulkDeletePayload(
            success=True,
            deleted_count=data.get("deleted_count", 0),
            failed_ids=[strawberry.ID(id) for id in data.get("failed_ids", [])],
        )
    
    @strawberry.mutation
    async def purge_user_memories(
        self,
        user_id: str,
        before: Optional[datetime] = None,
    ) -> PurgePayload:
        """Purge all memories for a user."""
        client = await get_client()
        
        params: dict[str, Any] = {"user_id": user_id}
        if before:
            params["before"] = before.isoformat()
        
        response = await client.post(
            f"{config.lifecycle_service_url}/purge",
            params=params
        )
        
        if response.status_code != 200:
            return PurgePayload(success=False, purged_count=0)
        
        data = response.json()
        return PurgePayload(
            success=True,
            purged_count=data.get("purged_count", 0),
        )


# =============================================================================
# Schema
# =============================================================================

schema = strawberry.Schema(query=Query, mutation=Mutation)

# GraphQL router for FastAPI
graphql_app = GraphQLRouter(schema)
