"""
Backtrack gRPC Server

High-performance gRPC server for the Backtrack Memory Layer.
Provides low-latency access to all memory operations.
"""

from __future__ import annotations

import asyncio
import logging
import time
from concurrent import futures
from datetime import datetime, timezone
from typing import Optional, Any, AsyncIterator

import grpc
from google.protobuf import struct_pb2, timestamp_pb2

# These would be generated from the proto file using:
# python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. backtrack.proto
# For now, we'll define the service implementation structure

logger = logging.getLogger(__name__)


class ServiceConfig:
    """Service configuration."""
    embedding_service_url: str = "http://localhost:8001"
    scene_graph_service_url: str = "http://localhost:8002"
    ingestion_service_url: str = "http://localhost:8003"
    query_service_url: str = "http://localhost:8004"
    attention_service_url: str = "http://localhost:8005"
    lifecycle_service_url: str = "http://localhost:8006"
    video_service_url: str = "http://localhost:8007"
    grpc_port: int = 50051
    max_workers: int = 10


config = ServiceConfig()


# =============================================================================
# Helper Functions
# =============================================================================

def datetime_to_timestamp(dt: datetime) -> timestamp_pb2.Timestamp:
    """Convert datetime to protobuf timestamp."""
    ts = timestamp_pb2.Timestamp()
    ts.FromDatetime(dt)
    return ts


def timestamp_to_datetime(ts: timestamp_pb2.Timestamp) -> datetime:
    """Convert protobuf timestamp to datetime."""
    return ts.ToDatetime()


def dict_to_struct(d: dict) -> struct_pb2.Struct:
    """Convert dict to protobuf struct."""
    s = struct_pb2.Struct()
    s.update(d)
    return s


def struct_to_dict(s: struct_pb2.Struct) -> dict:
    """Convert protobuf struct to dict."""
    from google.protobuf.json_format import MessageToDict
    return MessageToDict(s)


# =============================================================================
# Visual Memory Service Implementation
# =============================================================================

class VisualMemoryServicer:
    """
    gRPC servicer for visual memory operations.
    
    Implements all methods defined in VisualMemoryService.
    """
    
    def __init__(self):
        import httpx
        self._client: Optional[httpx.AsyncClient] = None
    
    async def _get_client(self):
        import httpx
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=60.0)
        return self._client
    
    async def StoreMemory(self, request, context):
        """Store a new visual memory."""
        start_time = time.time()
        client = await self._get_client()
        
        try:
            payload = {
                "user_id": request.user_id,
                "generate_scene_graph": request.extract_scene_graph,
            }
            
            if request.tenant_id:
                payload["tenant_id"] = request.tenant_id
            if request.content:
                payload["content"] = request.content
            if request.HasField("metadata"):
                payload["metadata"] = struct_to_dict(request.metadata)
            
            # Handle visual content
            if request.visual_content.HasField("image_url"):
                payload["image_url"] = request.visual_content.image_url
            elif request.visual_content.HasField("base64_data"):
                payload["image_base64"] = request.visual_content.base64_data
            elif request.visual_content.HasField("image_bytes"):
                import base64
                payload["image_base64"] = base64.b64encode(
                    request.visual_content.image_bytes
                ).decode()
            
            response = await client.post(
                f"{config.ingestion_service_url}/ingest",
                json=payload
            )
            
            if response.status_code != 200:
                context.set_code(grpc.StatusCode.INTERNAL)
                context.set_details(f"Failed to store memory: {response.text}")
                return
            
            data = response.json()
            processing_time_ms = int((time.time() - start_time) * 1000)
            
            # Build response (would use generated proto classes)
            # For now, return a dict that matches the expected structure
            return {
                "memory": self._dict_to_memory(data),
                "processing_time_ms": processing_time_ms,
            }
            
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return None
    
    async def GetMemory(self, request, context):
        """Get a memory by ID."""
        client = await self._get_client()
        
        try:
            response = await client.get(
                f"{config.query_service_url}/memories/{request.id}",
                params={"user_id": request.user_id}
            )
            
            if response.status_code == 404:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details(f"Memory not found: {request.id}")
                return None
            
            if response.status_code != 200:
                context.set_code(grpc.StatusCode.INTERNAL)
                context.set_details(f"Failed to get memory: {response.text}")
                return None
            
            return {"memory": self._dict_to_memory(response.json())}
            
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return None
    
    async def DeleteMemory(self, request, context):
        """Delete a memory."""
        client = await self._get_client()
        
        try:
            response = await client.delete(
                f"{config.lifecycle_service_url}/memories/{request.id}",
                params={"user_id": request.user_id}
            )
            
            return {
                "success": response.status_code == 200,
                "id": request.id,
            }
            
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return None
    
    async def QueryByText(self, request, context):
        """Query memories by text."""
        start_time = time.time()
        client = await self._get_client()
        
        try:
            response = await client.post(
                f"{config.query_service_url}/query/text",
                json={
                    "query": request.text,
                    "user_id": request.user_id,
                    "limit": request.top_k or 10,
                    "min_similarity": request.min_similarity or 0.0,
                }
            )
            
            if response.status_code != 200:
                context.set_code(grpc.StatusCode.INTERNAL)
                context.set_details(f"Query failed: {response.text}")
                return None
            
            data = response.json()
            query_time_ms = int((time.time() - start_time) * 1000)
            
            return {
                "results": [
                    {
                        "memory": self._dict_to_memory(r),
                        "similarity": r.get("similarity", 0),
                    }
                    for r in data.get("results", [])
                ],
                "query_time_ms": query_time_ms,
            }
            
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return None
    
    async def QueryByImage(self, request, context):
        """Query memories by image similarity."""
        start_time = time.time()
        client = await self._get_client()
        
        try:
            payload = {
                "user_id": request.user_id,
                "limit": request.top_k or 10,
                "min_similarity": request.min_similarity or 0.5,
            }
            
            if request.reference_image.HasField("image_url"):
                payload["image_url"] = request.reference_image.image_url
            elif request.reference_image.HasField("base64_data"):
                payload["image_base64"] = request.reference_image.base64_data
            
            response = await client.post(
                f"{config.query_service_url}/query/image",
                json=payload
            )
            
            if response.status_code != 200:
                context.set_code(grpc.StatusCode.INTERNAL)
                context.set_details(f"Query failed: {response.text}")
                return None
            
            data = response.json()
            query_time_ms = int((time.time() - start_time) * 1000)
            
            return {
                "results": [
                    {
                        "memory": self._dict_to_memory(r),
                        "similarity": r.get("similarity", 0),
                    }
                    for r in data.get("results", [])
                ],
                "query_time_ms": query_time_ms,
            }
            
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return None
    
    async def QuerySpatial(self, request, context):
        """Query memories with spatial constraints."""
        start_time = time.time()
        client = await self._get_client()
        
        try:
            constraints = [
                {
                    "subject": c.subject,
                    "relation": self._relation_to_string(c.relation),
                    "object": c.object,
                }
                for c in request.constraints
            ]
            
            response = await client.post(
                f"{config.query_service_url}/query/spatial",
                json={
                    "user_id": request.user_id,
                    "constraints": constraints,
                    "text_query": request.text_query or None,
                    "limit": request.top_k or 10,
                }
            )
            
            if response.status_code != 200:
                context.set_code(grpc.StatusCode.INTERNAL)
                context.set_details(f"Query failed: {response.text}")
                return None
            
            data = response.json()
            query_time_ms = int((time.time() - start_time) * 1000)
            
            return {
                "results": [
                    {
                        "memory": self._dict_to_memory(r),
                        "similarity": r.get("similarity", 0),
                    }
                    for r in data.get("results", [])
                ],
                "query_time_ms": query_time_ms,
                "graph_search_time_ms": data.get("graph_search_time_ms"),
            }
            
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return None
    
    async def QueryHybrid(self, request, context):
        """Hybrid query combining multiple modalities."""
        start_time = time.time()
        client = await self._get_client()
        
        try:
            payload: dict[str, Any] = {
                "user_id": request.user_id,
                "limit": request.top_k or 20,
                "vector_weight": request.vector_weight or 0.6,
            }
            
            if request.text_query:
                payload["text_query"] = request.text_query
            
            if request.HasField("reference_image"):
                if request.reference_image.HasField("image_url"):
                    payload["image_url"] = request.reference_image.image_url
                elif request.reference_image.HasField("base64_data"):
                    payload["image_base64"] = request.reference_image.base64_data
            
            if request.spatial_constraints:
                payload["spatial_constraints"] = [
                    {
                        "subject": c.subject,
                        "relation": self._relation_to_string(c.relation),
                        "object": c.object,
                    }
                    for c in request.spatial_constraints
                ]
            
            response = await client.post(
                f"{config.query_service_url}/query/hybrid",
                json=payload
            )
            
            if response.status_code != 200:
                context.set_code(grpc.StatusCode.INTERNAL)
                context.set_details(f"Query failed: {response.text}")
                return None
            
            data = response.json()
            query_time_ms = int((time.time() - start_time) * 1000)
            
            return {
                "results": [
                    {
                        "memory": self._dict_to_memory(r),
                        "similarity": r.get("similarity", 0),
                    }
                    for r in data.get("results", [])
                ],
                "query_time_ms": query_time_ms,
                "vector_search_time_ms": data.get("vector_search_time_ms"),
                "graph_search_time_ms": data.get("graph_search_time_ms"),
                "fusion_time_ms": data.get("fusion_time_ms"),
            }
            
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return None
    
    async def StreamMemories(self, request, context) -> AsyncIterator:
        """Stream memories for a user."""
        client = await self._get_client()
        cursor = None
        batch_size = request.batch_size or 100
        
        try:
            while True:
                params = {
                    "user_id": request.user_id,
                    "limit": batch_size,
                }
                if cursor:
                    params["cursor"] = cursor
                if request.HasField("since"):
                    params["since"] = timestamp_to_datetime(request.since).isoformat()
                
                response = await client.get(
                    f"{config.query_service_url}/memories",
                    params=params
                )
                
                if response.status_code != 200:
                    break
                
                data = response.json()
                memories = data.get("memories", [])
                
                for m in memories:
                    yield self._dict_to_memory(m)
                
                if not data.get("has_more", False):
                    break
                
                cursor = memories[-1]["id"] if memories else None
                
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
    
    async def BulkStoreMemories(self, request_iterator, context):
        """Bulk store memories."""
        client = await self._get_client()
        start_time = time.time()
        stored_count = 0
        failed_ids = []
        
        async for request in request_iterator:
            try:
                response = await self.StoreMemory(request, context)
                if response:
                    stored_count += 1
                else:
                    failed_ids.append(request.user_id)  # Use some identifier
            except Exception:
                failed_ids.append(request.user_id)
        
        total_time_ms = int((time.time() - start_time) * 1000)
        
        return {
            "stored_count": stored_count,
            "failed_ids": failed_ids,
            "total_processing_time_ms": total_time_ms,
        }
    
    def _dict_to_memory(self, data: dict) -> dict:
        """Convert API response dict to memory structure."""
        return {
            "id": data.get("id", ""),
            "user_id": data.get("user_id", ""),
            "tenant_id": data.get("tenant_id", "default"),
            "content": data.get("content", ""),
            "objects": [
                {
                    "id": obj.get("id", ""),
                    "label": obj.get("label", ""),
                    "bbox": obj.get("bbox", {}),
                    "confidence": obj.get("confidence", 0),
                }
                for obj in data.get("objects", [])
            ],
            "image_urls": data.get("image_urls", {}),
            "metadata": data.get("metadata", {}),
            "created_at": data.get("created_at"),
            "updated_at": data.get("updated_at"),
        }
    
    def _relation_to_string(self, relation: int) -> str:
        """Convert relation enum to string."""
        relation_map = {
            1: "left_of",
            2: "right_of",
            3: "above",
            4: "below",
            5: "contains",
            6: "contained_by",
            7: "overlaps",
            8: "adjacent_to",
            9: "connected_to",
            10: "part_of",
            11: "uses",
            12: "displays",
            13: "annotates",
        }
        return relation_map.get(relation, "adjacent_to")


# =============================================================================
# Scene Graph Service Implementation
# =============================================================================

class SceneGraphServicer:
    """gRPC servicer for scene graph operations."""
    
    def __init__(self):
        import httpx
        self._client: Optional[httpx.AsyncClient] = None
    
    async def _get_client(self):
        import httpx
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=60.0)
        return self._client
    
    async def GetSceneGraph(self, request, context):
        """Get scene graph for a memory."""
        client = await self._get_client()
        
        try:
            response = await client.get(
                f"{config.scene_graph_service_url}/scene-graph/{request.memory_id}"
            )
            
            if response.status_code == 404:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details(f"Scene graph not found: {request.memory_id}")
                return None
            
            if response.status_code != 200:
                context.set_code(grpc.StatusCode.INTERNAL)
                context.set_details(f"Failed to get scene graph: {response.text}")
                return None
            
            return self._dict_to_scene_graph(response.json())
            
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return None
    
    async def QuerySceneGraphs(self, request, context):
        """Query scene graphs with spatial constraints."""
        client = await self._get_client()
        
        try:
            constraints = [
                {
                    "subject": c.subject,
                    "relation": self._relation_to_string(c.relation),
                    "object": c.object,
                }
                for c in request.constraints
            ]
            
            response = await client.post(
                f"{config.scene_graph_service_url}/query",
                json={
                    "user_id": request.user_id,
                    "constraints": constraints,
                    "limit": request.top_k or 10,
                }
            )
            
            if response.status_code != 200:
                context.set_code(grpc.StatusCode.INTERNAL)
                context.set_details(f"Query failed: {response.text}")
                return None
            
            data = response.json()
            return {
                "scene_graphs": [
                    self._dict_to_scene_graph(g)
                    for g in data.get("scene_graphs", [])
                ]
            }
            
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return None
    
    async def RegenerateSceneGraph(self, request, context):
        """Regenerate scene graph for a memory."""
        client = await self._get_client()
        
        try:
            response = await client.post(
                f"{config.scene_graph_service_url}/regenerate/{request.memory_id}"
            )
            
            if response.status_code != 200:
                context.set_code(grpc.StatusCode.INTERNAL)
                context.set_details(f"Regeneration failed: {response.text}")
                return None
            
            return self._dict_to_scene_graph(response.json())
            
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return None
    
    def _dict_to_scene_graph(self, data: dict) -> dict:
        """Convert API response to scene graph structure."""
        return {
            "id": data.get("id", ""),
            "memory_id": data.get("memory_id", ""),
            "objects": data.get("objects", []),
            "relationships": data.get("relationships", []),
            "description": data.get("description"),
            "created_at": data.get("created_at"),
        }
    
    def _relation_to_string(self, relation: int) -> str:
        """Convert relation enum to string."""
        relation_map = {
            1: "left_of",
            2: "right_of",
            3: "above",
            4: "below",
            5: "contains",
            6: "contained_by",
            7: "overlaps",
            8: "adjacent_to",
            9: "connected_to",
            10: "part_of",
            11: "uses",
            12: "displays",
            13: "annotates",
        }
        return relation_map.get(relation, "adjacent_to")


# =============================================================================
# Attention Service Implementation
# =============================================================================

class AttentionServicer:
    """gRPC servicer for attention operations."""
    
    def __init__(self):
        import httpx
        self._client: Optional[httpx.AsyncClient] = None
    
    async def _get_client(self):
        import httpx
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=60.0)
        return self._client
    
    async def CaptureAttention(self, request, context):
        """Capture attention data."""
        start_time = time.time()
        client = await self._get_client()
        
        try:
            import base64
            payload = {
                "memory_id": request.memory_id,
                "model": request.model,
                "attention_data": base64.b64encode(request.attention_data).decode(),
            }
            
            if request.task_context:
                payload["task_context"] = request.task_context
            if request.layer_weights:
                payload["layer_weights"] = list(request.layer_weights)
            
            response = await client.post(
                f"{config.attention_service_url}/capture",
                json=payload
            )
            
            if response.status_code != 200:
                context.set_code(grpc.StatusCode.INTERNAL)
                context.set_details(f"Capture failed: {response.text}")
                return None
            
            data = response.json()
            processing_time_ms = int((time.time() - start_time) * 1000)
            
            return {
                "attention_map": self._dict_to_attention_map(data),
                "processing_time_ms": processing_time_ms,
            }
            
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return None
    
    async def GetAttentionMap(self, request, context):
        """Get attention map for a memory."""
        client = await self._get_client()
        
        try:
            response = await client.get(
                f"{config.attention_service_url}/attention/{request.memory_id}"
            )
            
            if response.status_code == 404:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details(f"Attention map not found: {request.memory_id}")
                return None
            
            if response.status_code != 200:
                context.set_code(grpc.StatusCode.INTERNAL)
                context.set_details(f"Failed to get attention map: {response.text}")
                return None
            
            return self._dict_to_attention_map(response.json())
            
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return None
    
    async def QueryByAttention(self, request, context):
        """Query by attention similarity."""
        client = await self._get_client()
        
        try:
            response = await client.post(
                f"{config.attention_service_url}/query",
                json={
                    "embedding": list(request.attention_embedding),
                    "model": request.model_filter or None,
                    "limit": request.top_k or 10,
                }
            )
            
            if response.status_code != 200:
                context.set_code(grpc.StatusCode.INTERNAL)
                context.set_details(f"Query failed: {response.text}")
                return None
            
            data = response.json()
            return {
                "attention_maps": [
                    self._dict_to_attention_map(m)
                    for m in data.get("attention_maps", [])
                ],
                "similarities": data.get("similarities", []),
            }
            
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return None
    
    def _dict_to_attention_map(self, data: dict) -> dict:
        """Convert API response to attention map structure."""
        return {
            "id": data.get("id", ""),
            "memory_id": data.get("memory_id", ""),
            "model": data.get("model", ""),
            "heatmap_url": data.get("heatmap_url"),
            "saliency_regions": data.get("saliency_regions", []),
            "task_context": data.get("task_context"),
            "created_at": data.get("created_at"),
        }


# =============================================================================
# Video Service Implementation
# =============================================================================

class VideoServicer:
    """gRPC servicer for video operations."""
    
    def __init__(self):
        import httpx
        self._client: Optional[httpx.AsyncClient] = None
    
    async def _get_client(self):
        import httpx
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=300.0)  # Longer timeout for video
        return self._client
    
    async def StoreVideo(self, request, context):
        """Store a video."""
        start_time = time.time()
        client = await self._get_client()
        
        try:
            payload: dict[str, Any] = {
                "user_id": request.user_id,
                "extract_keyframes": request.extract_keyframes,
                "generate_scene_graphs": request.generate_scene_graphs,
                "track_objects": request.track_objects,
                "keyframe_interval_sec": request.keyframe_interval_sec or 2.0,
            }
            
            if request.tenant_id:
                payload["tenant_id"] = request.tenant_id
            if request.HasField("video_url"):
                payload["video_url"] = request.video_url
            if request.HasField("video_bytes"):
                import base64
                payload["video_bytes"] = base64.b64encode(request.video_bytes).decode()
            if request.content:
                payload["content"] = request.content
            if request.HasField("metadata"):
                payload["metadata"] = struct_to_dict(request.metadata)
            
            response = await client.post(
                f"{config.video_service_url}/ingest",
                json=payload
            )
            
            if response.status_code != 200:
                context.set_code(grpc.StatusCode.INTERNAL)
                context.set_details(f"Video ingestion failed: {response.text}")
                return None
            
            data = response.json()
            processing_time_ms = int((time.time() - start_time) * 1000)
            
            return {
                "video_memory": self._dict_to_video_memory(data),
                "processing_time_ms": processing_time_ms,
            }
            
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return None
    
    async def GetVideo(self, request, context):
        """Get video by ID."""
        client = await self._get_client()
        
        try:
            response = await client.get(
                f"{config.video_service_url}/videos/{request.id}",
                params={"user_id": request.user_id}
            )
            
            if response.status_code == 404:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details(f"Video not found: {request.id}")
                return None
            
            if response.status_code != 200:
                context.set_code(grpc.StatusCode.INTERNAL)
                context.set_details(f"Failed to get video: {response.text}")
                return None
            
            return self._dict_to_video_memory(response.json())
            
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return None
    
    async def FindMoments(self, request, context):
        """Find moments in a video."""
        client = await self._get_client()
        
        try:
            response = await client.post(
                f"{config.video_service_url}/videos/{request.video_id}/moments",
                json={
                    "query": request.query,
                    "user_id": request.user_id,
                    "limit": request.top_k or 10,
                }
            )
            
            if response.status_code != 200:
                context.set_code(grpc.StatusCode.INTERNAL)
                context.set_details(f"Moment search failed: {response.text}")
                return None
            
            data = response.json()
            return {
                "moments": [
                    {
                        "video_id": m.get("video_id", ""),
                        "frame_number": m.get("frame_number", 0),
                        "timestamp_ms": m.get("timestamp_ms", 0),
                        "frame_url": m.get("frame_url", ""),
                        "score": m.get("score", 0),
                        "context": m.get("context"),
                    }
                    for m in data.get("moments", [])
                ]
            }
            
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return None
    
    async def StreamVideoProcessing(self, request, context) -> AsyncIterator:
        """Stream video processing progress."""
        # This would connect to a message queue or websocket
        # For now, simulate progress updates
        stages = [
            ("uploading", 0.0, 0.25),
            ("extracting", 0.25, 0.50),
            ("embedding", 0.50, 0.75),
            ("graphing", 0.75, 0.95),
            ("complete", 1.0, 1.0),
        ]
        
        for stage, start_progress, end_progress in stages:
            for progress in [start_progress, (start_progress + end_progress) / 2, end_progress]:
                yield {
                    "video_id": request.video_id,
                    "stage": stage,
                    "progress": progress,
                    "message": f"Processing: {stage}",
                }
                await asyncio.sleep(0.5)
    
    def _dict_to_video_memory(self, data: dict) -> dict:
        """Convert API response to video memory structure."""
        return {
            "id": data.get("id", ""),
            "memory_id": data.get("memory_id", ""),
            "user_id": data.get("user_id", ""),
            "duration_ms": data.get("duration_ms", 0),
            "fps": data.get("fps", 0),
            "width": data.get("width", 0),
            "height": data.get("height", 0),
            "keyframes": data.get("keyframes", []),
            "metadata": data.get("metadata", {}),
            "created_at": data.get("created_at"),
        }


# =============================================================================
# Server Setup
# =============================================================================

async def serve():
    """Start the gRPC server."""
    server = grpc.aio.server(
        futures.ThreadPoolExecutor(max_workers=config.max_workers),
        options=[
            ("grpc.max_send_message_length", 100 * 1024 * 1024),  # 100MB
            ("grpc.max_receive_message_length", 100 * 1024 * 1024),  # 100MB
        ],
    )
    
    # Note: In production, you would use generated stubs:
    # backtrack_pb2_grpc.add_VisualMemoryServiceServicer_to_server(
    #     VisualMemoryServicer(), server
    # )
    
    listen_addr = f"[::]:{config.grpc_port}"
    server.add_insecure_port(listen_addr)
    
    logger.info(f"Starting gRPC server on {listen_addr}")
    
    await server.start()
    await server.wait_for_termination()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(serve())
