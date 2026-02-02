"""
Visual Memory API

VLM-native visual memory storage and retrieval.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Union
import base64
import io

import httpx
from PIL import Image

from backtrack.config import BacktrackConfig
from backtrack.types import (
    Memory,
    VisualMemoryResult,
    SceneGraph,
    AttentionMap,
    QueryResult,
)


@dataclass
class VisualContent:
    """Visual content for memory storage."""
    
    image_bytes: bytes
    mime_type: str = "image/png"
    filename: Optional[str] = None
    
    @classmethod
    def from_file(cls, path: Union[str, Path]) -> "VisualContent":
        """Load visual content from file."""
        path = Path(path)
        
        # Determine MIME type
        suffix = path.suffix.lower()
        mime_types = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".gif": "image/gif",
            ".webp": "image/webp",
        }
        mime_type = mime_types.get(suffix, "image/png")
        
        return cls(
            image_bytes=path.read_bytes(),
            mime_type=mime_type,
            filename=path.name,
        )
    
    @classmethod
    def from_pil(cls, image: Image.Image, format: str = "PNG") -> "VisualContent":
        """Create from PIL Image."""
        buffer = io.BytesIO()
        image.save(buffer, format=format)
        
        mime_types = {
            "PNG": "image/png",
            "JPEG": "image/jpeg",
            "GIF": "image/gif",
            "WEBP": "image/webp",
        }
        
        return cls(
            image_bytes=buffer.getvalue(),
            mime_type=mime_types.get(format.upper(), "image/png"),
        )
    
    @classmethod
    def from_bytes(cls, data: bytes, mime_type: str = "image/png") -> "VisualContent":
        """Create from raw bytes."""
        return cls(image_bytes=data, mime_type=mime_type)
    
    @classmethod
    def from_base64(cls, data: str, mime_type: str = "image/png") -> "VisualContent":
        """Create from base64-encoded string."""
        return cls(image_bytes=base64.b64decode(data), mime_type=mime_type)
    
    @classmethod
    def from_url(cls, url: str) -> "VisualContent":
        """Download and create from URL."""
        response = httpx.get(url)
        response.raise_for_status()
        
        content_type = response.headers.get("content-type", "image/png")
        return cls(
            image_bytes=response.content,
            mime_type=content_type.split(";")[0],
        )
    
    def to_base64(self) -> str:
        """Convert to base64 string."""
        return base64.b64encode(self.image_bytes).decode()
    
    def to_pil(self) -> Image.Image:
        """Convert to PIL Image."""
        return Image.open(io.BytesIO(self.image_bytes))


@dataclass 
class SceneQuery:
    """Query for spatial/scene graph searches."""
    find: str
    relationship: Optional[str] = None
    target: Optional[str] = None
    attributes: Optional[dict] = None


class VisualMemory:
    """
    Visual memory storage and retrieval API.
    
    VLM-native features:
    - Scene graph extraction and storage
    - Multi-resolution image storage
    - Cross-modal text→visual and visual→text queries
    - Spatial relationship queries
    - Attention heatmap storage
    """
    
    def __init__(self, http_client: httpx.Client, config: BacktrackConfig):
        self._client = http_client
        self._config = config
    
    def store(
        self,
        user_id: str,
        visual_content: VisualContent,
        content: str = "",
        *,
        extract_scene_graph: Optional[bool] = None,
        store_multi_resolution: Optional[bool] = None,
        attention_map: Optional[bytes] = None,
        metadata: Optional[dict] = None,
    ) -> VisualMemoryResult:
        """
        Store a visual memory.
        
        Args:
            user_id: User identifier
            visual_content: Visual content to store
            content: Text description of the visual
            extract_scene_graph: Extract scene graph (default: True)
            store_multi_resolution: Store multiple resolutions (default: True)
            attention_map: Optional VLM attention heatmap
            metadata: Optional metadata dictionary
        
        Returns:
            VisualMemoryResult with memory ID and optional scene graph
        """
        payload = {
            "user_id": user_id,
            "content": content,
            "visual_content": {
                "data": visual_content.to_base64(),
                "mime_type": visual_content.mime_type,
            },
            "extract_scene_graph": (
                extract_scene_graph 
                if extract_scene_graph is not None 
                else self._config.default_extract_scene_graph
            ),
            "store_multi_resolution": (
                store_multi_resolution 
                if store_multi_resolution is not None 
                else self._config.default_multi_resolution
            ),
            "metadata": metadata or {},
        }
        
        if attention_map:
            payload["attention_map"] = base64.b64encode(attention_map).decode()
        
        response = self._client.post("/visual/memories", json=payload)
        response.raise_for_status()
        
        data = response.json()
        return self._parse_visual_result(data)
    
    def query(
        self,
        user_id: str,
        text: Optional[str] = None,
        reference_image: Optional[VisualContent] = None,
        *,
        top_k: int = 10,
        min_similarity: float = 0.0,
        include_scene_graph: bool = False,
        include_attention: bool = False,
        metadata_filter: Optional[dict] = None,
    ) -> QueryResult:
        """
        Query visual memories using text or image.
        
        Args:
            user_id: User identifier
            text: Text query for cross-modal retrieval
            reference_image: Reference image for similarity search
            top_k: Number of results to return
            min_similarity: Minimum similarity threshold
            include_scene_graph: Include scene graphs in results
            include_attention: Include attention maps in results
            metadata_filter: Filter by metadata fields
        
        Returns:
            QueryResult with matching memories
        """
        payload = {
            "user_id": user_id,
            "top_k": top_k,
            "min_similarity": min_similarity,
            "include_scene_graph": include_scene_graph,
            "include_attention": include_attention,
            "metadata_filter": metadata_filter or {},
        }
        
        if text:
            payload["text"] = text
        
        if reference_image:
            payload["reference_image"] = {
                "data": reference_image.to_base64(),
                "mime_type": reference_image.mime_type,
            }
        
        response = self._client.post("/visual/query", json=payload)
        response.raise_for_status()
        
        return self._parse_query_result(response.json())
    
    def spatial_query(
        self,
        user_id: str,
        query: SceneQuery,
        *,
        top_k: int = 10,
    ) -> QueryResult:
        """
        Query visual memories using spatial relationships.
        
        Example:
            results = client.visual.spatial_query(
                user_id="user_123",
                query=SceneQuery(
                    find="bar_chart",
                    relationship="left_of",
                    target="data_table"
                )
            )
        
        Args:
            user_id: User identifier
            query: Spatial query specification
            top_k: Number of results to return
        
        Returns:
            QueryResult with matching memories
        """
        payload = {
            "user_id": user_id,
            "find": query.find,
            "relationship": query.relationship,
            "target": query.target,
            "attributes": query.attributes or {},
            "top_k": top_k,
        }
        
        response = self._client.post("/visual/spatial-query", json=payload)
        response.raise_for_status()
        
        return self._parse_query_result(response.json())
    
    def find_similar(
        self,
        user_id: str,
        reference_image: VisualContent,
        *,
        top_k: int = 10,
        min_similarity: float = 0.7,
    ) -> QueryResult:
        """
        Find visually similar memories.
        
        Args:
            user_id: User identifier
            reference_image: Image to find similar images to
            top_k: Number of results
            min_similarity: Minimum similarity threshold
        
        Returns:
            QueryResult with similar memories
        """
        return self.query(
            user_id=user_id,
            reference_image=reference_image,
            top_k=top_k,
            min_similarity=min_similarity,
        )
    
    def get_scene_graph(self, memory_id: str) -> SceneGraph:
        """
        Get the scene graph for a memory.
        
        Args:
            memory_id: Memory identifier
        
        Returns:
            SceneGraph for the memory
        """
        response = self._client.get(f"/visual/memories/{memory_id}/scene-graph")
        response.raise_for_status()
        
        return self._parse_scene_graph(response.json())
    
    def get_attention_map(self, memory_id: str) -> AttentionMap:
        """
        Get the attention map for a memory.
        
        Args:
            memory_id: Memory identifier
        
        Returns:
            AttentionMap for the memory
        """
        response = self._client.get(f"/visual/memories/{memory_id}/attention")
        response.raise_for_status()
        
        return self._parse_attention_map(response.json())
    
    def _parse_visual_result(self, data: dict) -> VisualMemoryResult:
        """Parse API response into VisualMemoryResult."""
        from backtrack.types import MemoryType, ResolutionUrls
        
        memory_data = data["memory"]
        memory = Memory(
            id=memory_data["id"],
            user_id=memory_data["user_id"],
            content=memory_data["content"],
            memory_type=MemoryType.VISUAL,
            visual_content_url=memory_data.get("visual_content_url"),
            resolution_urls=ResolutionUrls(**memory_data.get("resolution_urls", {})),
            has_scene_graph=memory_data.get("has_scene_graph", False),
            has_attention_map=memory_data.get("has_attention_map", False),
            metadata=memory_data.get("metadata", {}),
        )
        
        scene_graph = None
        if "scene_graph" in data and data["scene_graph"]:
            scene_graph = self._parse_scene_graph(data["scene_graph"])
        
        attention_map = None
        if "attention_map" in data and data["attention_map"]:
            attention_map = self._parse_attention_map(data["attention_map"])
        
        return VisualMemoryResult(
            memory=memory,
            scene_graph=scene_graph,
            attention_map=attention_map,
            embedding_model=data.get("embedding_model", ""),
            processing_time_ms=data.get("processing_time_ms", 0),
        )
    
    def _parse_query_result(self, data: dict) -> QueryResult:
        """Parse API response into QueryResult."""
        from backtrack.types import MemoryType
        
        memories = []
        for m in data.get("memories", []):
            memories.append(Memory(
                id=m["id"],
                user_id=m["user_id"],
                content=m["content"],
                memory_type=MemoryType(m.get("memory_type", "visual")),
                visual_content_url=m.get("visual_content_url"),
                has_scene_graph=m.get("has_scene_graph", False),
                has_attention_map=m.get("has_attention_map", False),
                metadata=m.get("metadata", {}),
                similarity=m.get("similarity"),
            ))
        
        return QueryResult(
            memories=memories,
            total_count=data.get("total_count", len(memories)),
            query_time_ms=data.get("query_time_ms", 0),
        )
    
    def _parse_scene_graph(self, data: dict) -> SceneGraph:
        """Parse scene graph from API response."""
        from backtrack.types import SceneNode, SceneEdge, BoundingBox
        
        nodes = []
        for n in data.get("nodes", []):
            nodes.append(SceneNode(
                id=n["id"],
                label=n["label"],
                bbox=BoundingBox(**n["bbox"]),
                confidence=n.get("confidence", 1.0),
                attributes=n.get("attributes", {}),
                text_content=n.get("text_content"),
            ))
        
        edges = []
        for e in data.get("edges", []):
            edges.append(SceneEdge(
                source_id=e["source_id"],
                target_id=e["target_id"],
                relation=e["relation"],
                confidence=e.get("confidence", 1.0),
                distance=e.get("distance"),
            ))
        
        return SceneGraph(
            id=data["id"],
            memory_id=data["memory_id"],
            nodes=nodes,
            edges=edges,
            image_width=data.get("image_width", 0),
            image_height=data.get("image_height", 0),
            description=data.get("description"),
        )
    
    def _parse_attention_map(self, data: dict) -> AttentionMap:
        """Parse attention map from API response."""
        from backtrack.types import SaliencyRegion, BoundingBox
        
        saliency_regions = []
        for r in data.get("saliency_regions", []):
            saliency_regions.append(SaliencyRegion(
                bbox=BoundingBox(**r["bbox"]),
                score=r["score"],
                label=r.get("label"),
            ))
        
        return AttentionMap(
            id=data["id"],
            memory_id=data["memory_id"],
            vlm_model=data["vlm_model"],
            heatmap_url=data["heatmap_url"],
            saliency_regions=saliency_regions,
            task_context=data.get("task_context"),
        )
