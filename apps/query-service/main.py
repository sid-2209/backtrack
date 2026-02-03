"""
Backtrack Query Service

Unified query API combining vector similarity search with scene graph queries.
Supports natural language, visual, and structural queries.
"""

import asyncio
import time
import base64
from contextlib import asynccontextmanager
from typing import Optional, Literal
from uuid import UUID
from io import BytesIO

import httpx
import numpy as np
import structlog
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from starlette.responses import Response
from PIL import Image

logger = structlog.get_logger()


# Metrics
QUERIES_TOTAL = Counter(
    "queries_total",
    "Total queries executed",
    ["type", "status"]
)
QUERY_LATENCY = Histogram(
    "query_latency_seconds",
    "Query latency",
    ["type"],
    buckets=[0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0]
)


class Settings(BaseSettings):
    """Query service settings."""
    
    # Database
    database_url: str = "postgresql+asyncpg://backtrack:backtrack_dev@localhost:5433/backtrack"
    
    # Service URLs
    embedding_service_url: str = "http://localhost:8001"
    scene_graph_service_url: str = "http://localhost:8002"
    
    # Search defaults
    default_limit: int = 20
    max_limit: int = 100
    score_threshold: float = 0.3
    
    # Fusion
    vector_weight: float = 0.6
    graph_weight: float = 0.4
    
    class Config:
        env_prefix = "QUERY_"


settings = Settings()


# Request/Response models
class TextQueryRequest(BaseModel):
    """Text-based semantic query."""
    query: str = Field(..., description="Natural language query")
    limit: int = Field(default=20, ge=1, le=100)
    score_threshold: float = Field(default=0.3, ge=0.0, le=1.0)
    include_objects: bool = False
    include_scene_graph: bool = False


class ImageQueryRequest(BaseModel):
    """Image-based similarity query."""
    image_base64: str
    limit: int = Field(default=20, ge=1, le=100)
    score_threshold: float = Field(default=0.3)
    include_objects: bool = False


class SpatialQueryRequest(BaseModel):
    """Scene graph spatial query."""
    subject: str = Field(..., description="Subject object label")
    relation: str = Field(..., description="Spatial relation (left_of, above, contains, etc.)")
    target: str = Field(..., description="Target object label")
    limit: int = Field(default=20)


class HybridQueryRequest(BaseModel):
    """Hybrid query combining vector + spatial."""
    text_query: Optional[str] = None
    image_base64: Optional[str] = None
    spatial_constraints: Optional[list[dict]] = None  # [{subject, relation, target}]
    limit: int = Field(default=20)
    vector_weight: float = Field(default=0.6, ge=0.0, le=1.0)


class MemoryResult(BaseModel):
    """Single memory result."""
    memory_id: str
    score: float
    visual_content_url: Optional[str] = None
    content: Optional[str] = None
    object_count: int = 0
    has_scene_graph: bool = False
    created_at: Optional[str] = None
    metadata: Optional[dict] = None


class ObjectResult(BaseModel):
    """Object search result."""
    memory_id: str
    object_id: str
    label: str
    bbox: dict
    confidence: float
    score: float


class QueryResponse(BaseModel):
    """Query response."""
    results: list[MemoryResult]
    total: int
    query_time_ms: int
    query_type: str


class ObjectQueryResponse(BaseModel):
    """Object query response."""
    results: list[ObjectResult]
    total: int
    query_time_ms: int


# Global clients
_http_client: Optional[httpx.AsyncClient] = None
_database = None


async def get_http_client() -> httpx.AsyncClient:
    """Get HTTP client."""
    global _http_client
    if _http_client is None:
        _http_client = httpx.AsyncClient(timeout=30.0)
    return _http_client


async def get_database():
    """Get database connection."""
    global _database
    if _database is None:
        from backtrack_storage import Database, DatabaseSettings
        db_settings = DatabaseSettings(database_url=settings.database_url)
        _database = Database(db_settings)
        await _database.connect()
    return _database


async def get_text_embedding(text: str) -> np.ndarray:
    """Get embedding for text query from embedding service."""
    client = await get_http_client()
    response = await client.post(
        f"{settings.embedding_service_url}/embed",
        json={"text": text},
    )
    response.raise_for_status()
    data = response.json()
    return np.array(data["scene_embedding"])


async def get_image_embedding(image_bytes: bytes) -> np.ndarray:
    """Get embedding for image query."""
    client = await get_http_client()
    response = await client.post(
        f"{settings.embedding_service_url}/embed",
        json={
            "image_base64": base64.b64encode(image_bytes).decode(),
            "include_objects": False,
        },
    )
    response.raise_for_status()
    data = response.json()
    return np.array(data["scene_embedding"])


async def query_scene_graph(subject: str, relation: str, target: str) -> list[dict]:
    """Query scene graph service for spatial relationships."""
    client = await get_http_client()
    try:
        response = await client.post(
            f"{settings.scene_graph_service_url}/query/spatial",
            json={
                "subject": subject,
                "relation": relation,
                "target": target,
            },
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        logger.warning("Scene graph query failed", error=str(e))
        return []


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan."""
    logger.info("Starting Query Service", version="0.1.0")
    
    await get_http_client()
    await get_database()
    
    yield
    
    global _http_client, _database
    if _http_client:
        await _http_client.aclose()
    if _database:
        await _database.disconnect()
    
    logger.info("Shutting down Query Service")


app = FastAPI(
    title="Backtrack Query Service",
    description="Unified query API for VLM memory retrieval",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health")
async def health():
    """Health check."""
    return {"status": "healthy", "service": "query-service"}


@app.get("/metrics")
async def metrics():
    """Prometheus metrics."""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/query/text", response_model=QueryResponse)
async def query_by_text(request: TextQueryRequest):
    """
    Semantic text search.
    
    Converts the text query to an embedding and searches for similar memories.
    Cross-modal: finds visually similar content even without text descriptions.
    
    Example: "a chart showing sales data next to a table"
    """
    start_time = time.time()
    
    try:
        # Get text embedding
        query_embedding = await get_text_embedding(request.query)
        
        # Search PostgreSQL
        db = await get_database()
        from backtrack_storage import EmbeddingRepository, MemoryRepository
        
        async with db.session() as session:
            embed_repo = EmbeddingRepository(session)
            memory_repo = MemoryRepository(session)
            
            # Vector search
            search_results = await embed_repo.search_similar(
                query_embedding=query_embedding,
                user_id="default",
                tenant_id="default",
                limit=request.limit,
                score_threshold=request.score_threshold,
            )
            
            # Fetch memory details
            results = []
            for sr in search_results:
                memory = await memory_repo.get_by_id(
                    sr["memory_id"],
                    include_embeddings=request.include_objects,
                )
                if memory:
                    results.append(MemoryResult(
                        memory_id=str(memory.id),
                        score=sr["score"],
                        visual_content_url=memory.visual_content_url,
                        content=memory.content,
                        object_count=len(memory.object_embeddings) if request.include_objects else 0,
                        has_scene_graph=memory.has_scene_graph,
                        created_at=memory.created_at.isoformat() if memory.created_at else None,
                        metadata=memory.metadata_,
                    ))
        
        query_time = int((time.time() - start_time) * 1000)
        QUERIES_TOTAL.labels(type="text", status="success").inc()
        QUERY_LATENCY.labels(type="text").observe(time.time() - start_time)
        
        return QueryResponse(
            results=results,
            total=len(results),
            query_time_ms=query_time,
            query_type="text",
        )
    
    except Exception as e:
        QUERIES_TOTAL.labels(type="text", status="error").inc()
        logger.error("Text query failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/query/image", response_model=QueryResponse)
async def query_by_image(request: ImageQueryRequest):
    """
    Visual similarity search.
    
    Upload an image to find visually similar memories.
    """
    start_time = time.time()
    
    try:
        image_bytes = base64.b64decode(request.image_base64)
        query_embedding = await get_image_embedding(image_bytes)
        
        db = await get_database()
        from backtrack_storage import EmbeddingRepository, MemoryRepository
        
        async with db.session() as session:
            embed_repo = EmbeddingRepository(session)
            memory_repo = MemoryRepository(session)
            
            search_results = await embed_repo.search_similar(
                query_embedding=query_embedding,
                user_id="default",
                tenant_id="default",
                limit=request.limit,
                score_threshold=request.score_threshold,
            )
            
            results = []
            for sr in search_results:
                memory = await memory_repo.get_by_id(sr["memory_id"])
                if memory:
                    results.append(MemoryResult(
                        memory_id=str(memory.id),
                        score=sr["score"],
                        visual_content_url=memory.visual_content_url,
                        content=memory.content,
                        has_scene_graph=memory.has_scene_graph,
                    ))
        
        query_time = int((time.time() - start_time) * 1000)
        QUERIES_TOTAL.labels(type="image", status="success").inc()
        
        return QueryResponse(
            results=results,
            total=len(results),
            query_time_ms=query_time,
            query_type="image",
        )
    
    except Exception as e:
        QUERIES_TOTAL.labels(type="image", status="error").inc()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/query/spatial", response_model=QueryResponse)
async def query_by_spatial(request: SpatialQueryRequest):
    """
    Scene graph spatial query.
    
    Find memories where objects have specific spatial relationships.
    
    Example: subject="chart", relation="left_of", target="table"
    """
    start_time = time.time()
    
    try:
        # Query scene graph service
        graph_results = await query_scene_graph(
            request.subject,
            request.relation,
            request.target,
        )
        
        if not graph_results:
            return QueryResponse(
                results=[],
                total=0,
                query_time_ms=int((time.time() - start_time) * 1000),
                query_type="spatial",
            )
        
        # Fetch memory details
        db = await get_database()
        from backtrack_storage import MemoryRepository
        
        results = []
        async with db.session() as session:
            memory_repo = MemoryRepository(session)
            
            seen_ids = set()
            for gr in graph_results[:request.limit]:
                memory_id = gr.get("memory_id")
                if memory_id and memory_id not in seen_ids:
                    seen_ids.add(memory_id)
                    memory = await memory_repo.get_by_id(UUID(memory_id))
                    if memory:
                        results.append(MemoryResult(
                            memory_id=memory_id,
                            score=gr.get("confidence", 1.0),
                            visual_content_url=memory.visual_content_url,
                            content=memory.content,
                            has_scene_graph=True,
                        ))
        
        query_time = int((time.time() - start_time) * 1000)
        QUERIES_TOTAL.labels(type="spatial", status="success").inc()
        
        return QueryResponse(
            results=results,
            total=len(results),
            query_time_ms=query_time,
            query_type="spatial",
        )
    
    except Exception as e:
        QUERIES_TOTAL.labels(type="spatial", status="error").inc()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/query/hybrid", response_model=QueryResponse)
async def query_hybrid(request: HybridQueryRequest):
    """
    Hybrid query combining vector similarity with spatial constraints.
    
    Use cases:
    - "Find screenshots with charts" + spatial: chart left_of table
    - Visual query + spatial filtering
    
    Fusion: scores are combined using weighted average.
    """
    start_time = time.time()
    
    try:
        vector_results = {}
        graph_results = {}
        
        # Get vector results
        if request.text_query:
            query_embedding = await get_text_embedding(request.text_query)
            
            db = await get_database()
            from backtrack_storage import EmbeddingRepository
            
            async with db.session() as session:
                repo = EmbeddingRepository(session)
                results = await repo.search_similar(
                    query_embedding=query_embedding,
                    user_id="default",
                    tenant_id="default",
                    limit=request.limit * 2,  # Get more for fusion
                )
                for r in results:
                    vector_results[str(r["memory_id"])] = r["score"]
        
        elif request.image_base64:
            image_bytes = base64.b64decode(request.image_base64)
            query_embedding = await get_image_embedding(image_bytes)
            
            db = await get_database()
            from backtrack_storage import EmbeddingRepository
            
            async with db.session() as session:
                repo = EmbeddingRepository(session)
                results = await repo.search_similar(
                    query_embedding=query_embedding,
                    user_id="default",
                    tenant_id="default",
                    limit=request.limit * 2,
                )
                for r in results:
                    vector_results[str(r["memory_id"])] = r["score"]
        
        # Get spatial results
        if request.spatial_constraints:
            for constraint in request.spatial_constraints:
                spatial_results = await query_scene_graph(
                    constraint["subject"],
                    constraint["relation"],
                    constraint["target"],
                )
                for sr in spatial_results:
                    memory_id = sr.get("memory_id")
                    if memory_id:
                        # Use max confidence if memory appears multiple times
                        graph_results[memory_id] = max(
                            graph_results.get(memory_id, 0),
                            sr.get("confidence", 1.0),
                        )
        
        # Fuse results
        all_ids = set(vector_results.keys()) | set(graph_results.keys())
        fused_scores = {}
        
        for memory_id in all_ids:
            v_score = vector_results.get(memory_id, 0)
            g_score = graph_results.get(memory_id, 0)
            
            # Weighted fusion
            if v_score > 0 and g_score > 0:
                # Both match - bonus
                fused_scores[memory_id] = (
                    request.vector_weight * v_score +
                    (1 - request.vector_weight) * g_score
                ) * 1.2  # 20% bonus for matching both
            elif v_score > 0:
                fused_scores[memory_id] = v_score * request.vector_weight
            else:
                fused_scores[memory_id] = g_score * (1 - request.vector_weight)
        
        # Sort and limit
        sorted_ids = sorted(fused_scores.keys(), key=lambda x: fused_scores[x], reverse=True)
        top_ids = sorted_ids[:request.limit]
        
        # Fetch memory details
        db = await get_database()
        from backtrack_storage import MemoryRepository
        
        results = []
        async with db.session() as session:
            memory_repo = MemoryRepository(session)
            for memory_id in top_ids:
                memory = await memory_repo.get_by_id(UUID(memory_id))
                if memory:
                    results.append(MemoryResult(
                        memory_id=memory_id,
                        score=min(fused_scores[memory_id], 1.0),  # Cap at 1.0
                        visual_content_url=memory.visual_content_url,
                        content=memory.content,
                        has_scene_graph=memory.has_scene_graph,
                    ))
        
        query_time = int((time.time() - start_time) * 1000)
        QUERIES_TOTAL.labels(type="hybrid", status="success").inc()
        
        return QueryResponse(
            results=results,
            total=len(results),
            query_time_ms=query_time,
            query_type="hybrid",
        )
    
    except Exception as e:
        QUERIES_TOTAL.labels(type="hybrid", status="error").inc()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/query/objects", response_model=ObjectQueryResponse)
async def query_objects(
    text_query: str = Query(..., description="Search for objects by description"),
    label_filter: Optional[str] = Query(None, description="Filter by object label"),
    limit: int = Query(20, ge=1, le=100),
):
    """
    Search for specific objects within memories.
    
    Returns object-level results with bounding boxes.
    """
    start_time = time.time()
    
    try:
        query_embedding = await get_text_embedding(text_query)
        
        db = await get_database()
        from backtrack_storage import EmbeddingRepository
        
        async with db.session() as session:
            repo = EmbeddingRepository(session)
            results = await repo.search_objects(
                query_embedding=query_embedding,
                user_id="default",
                tenant_id="default",
                label_filter=label_filter,
                limit=limit,
            )
        
        query_time = int((time.time() - start_time) * 1000)
        
        return ObjectQueryResponse(
            results=[
                ObjectResult(
                    memory_id=str(r["memory_id"]),
                    object_id=str(r["object_id"]),
                    label=r["label"],
                    bbox=r["bbox"],
                    confidence=r["confidence"],
                    score=r["score"],
                )
                for r in results
            ],
            total=len(results),
            query_time_ms=query_time,
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/memory/{memory_id}")
async def get_memory(memory_id: str):
    """Get full memory details including scene graph."""
    db = await get_database()
    from backtrack_storage import MemoryRepository
    
    async with db.session() as session:
        repo = MemoryRepository(session)
        memory = await repo.get_by_id(UUID(memory_id), include_embeddings=True)
        
        if not memory:
            raise HTTPException(status_code=404, detail="Memory not found")
        
        result = {
            "id": str(memory.id),
            "content": memory.content,
            "visual_content_url": memory.visual_content_url,
            "resolution_levels": memory.resolution_levels,
            "has_scene_graph": memory.has_scene_graph,
            "metadata": memory.metadata_,
            "created_at": memory.created_at.isoformat(),
            "objects": [
                {
                    "id": str(obj.id),
                    "label": obj.label,
                    "bbox": obj.bbox,
                    "confidence": obj.confidence,
                }
                for obj in memory.object_embeddings
            ],
        }
        
        # Fetch scene graph if available
        if memory.has_scene_graph:
            try:
                client = await get_http_client()
                response = await client.get(
                    f"{settings.scene_graph_service_url}/graph/memory/{memory_id}"
                )
                if response.status_code == 200:
                    result["scene_graph"] = response.json()
            except Exception:
                pass
        
        return result


# ============================================================================
# ENTERPRISE ENDPOINTS - Detailed, Versions, Feedback
# ============================================================================

class FeedbackRequest(BaseModel):
    """Submit feedback on a memory."""
    rating: int = Field(..., ge=-1, le=1, description="-1: negative, 0: neutral, 1: positive")
    feedback_type: Optional[str] = None
    comment: Optional[str] = None


class MemoryVersionResponse(BaseModel):
    """Memory version in changelog."""
    version: int
    change_type: str
    content_snapshot: Optional[str]
    diff_summary: Optional[str]
    changed_by: Optional[str]
    created_at: str


@app.get("/memory/{memory_id}/detailed")
async def get_memory_detailed(memory_id: str):
    """
    Full memory details for sidebar view.
    
    Returns comprehensive data including metadata, source, and feedback.
    """
    db = await get_database()
    from backtrack_storage import MemoryRepository, MemoryVersion, MemoryFeedback, MemorySource
    from sqlalchemy import select
    
    async with db.session() as session:
        repo = MemoryRepository(session)
        memory = await repo.get_by_id(UUID(memory_id), include_embeddings=True)
        
        if not memory:
            raise HTTPException(status_code=404, detail="Memory not found")
        
        # Get source info
        source_result = await session.execute(
            select(MemorySource).where(MemorySource.memory_id == UUID(memory_id))
        )
        source = source_result.scalar_one_or_none()
        
        # Get latest feedback
        feedback_result = await session.execute(
            select(MemoryFeedback)
            .where(MemoryFeedback.memory_id == UUID(memory_id))
            .order_by(MemoryFeedback.created_at.desc())
            .limit(1)
        )
        feedback = feedback_result.scalar_one_or_none()
        
        # Get version count
        version_result = await session.execute(
            select(MemoryVersion)
            .where(MemoryVersion.memory_id == UUID(memory_id))
            .order_by(MemoryVersion.version.desc())
            .limit(1)
        )
        latest_version = version_result.scalar_one_or_none()
        
        return {
            # Core info
            "id": str(memory.id),
            "content": memory.content,
            "visual_content_url": memory.visual_content_url,
            "metadata": memory.metadata_,
            
            # Timestamps
            "created_at": memory.created_at.isoformat() if memory.created_at else None,
            "updated_at": memory.updated_at.isoformat() if memory.updated_at else None,
            "last_accessed_at": memory.last_accessed_at.isoformat() if memory.last_accessed_at else None,
            
            # User info
            "user_id": memory.user_id,
            "tenant_id": memory.tenant_id,
            "created_by": memory.created_by,
            
            # Stats
            "access_count": memory.access_count,
            "version": latest_version.version if latest_version else 1,
            
            # VLM features
            "has_scene_graph": memory.has_scene_graph,
            "has_attention_map": memory.has_attention_map,
            "resolution_levels": memory.resolution_levels,
            
            # Objects
            "objects": [
                {
                    "id": str(obj.id),
                    "label": obj.label,
                    "bbox": obj.bbox,
                    "confidence": obj.confidence,
                    "attributes": obj.attributes,
                }
                for obj in memory.object_embeddings
            ],
            
            # Source info
            "source": {
                "type": source.source_type if source else "unknown",
                "app": source.source_app if source else None,
                "version": source.source_version if source else None,
                "session_id": source.session_id if source else None,
                "ingestion_details": source.ingestion_details if source else None,
            } if source else None,
            
            # Feedback
            "feedback": {
                "rating": feedback.rating,
                "type": feedback.feedback_type,
                "comment": feedback.comment,
                "resolved": feedback.resolved,
            } if feedback else None,
        }


@app.get("/memory/{memory_id}/versions")
async def get_memory_versions(memory_id: str, limit: int = Query(20, ge=1, le=100)):
    """
    Get changelog/version history for a memory.
    
    Returns all versions in reverse chronological order.
    """
    db = await get_database()
    from backtrack_storage import MemoryVersion
    from sqlalchemy import select
    
    async with db.session() as session:
        result = await session.execute(
            select(MemoryVersion)
            .where(MemoryVersion.memory_id == UUID(memory_id))
            .order_by(MemoryVersion.version.desc())
            .limit(limit)
        )
        versions = result.scalars().all()
        
        return {
            "memory_id": memory_id,
            "versions": [
                {
                    "version": v.version,
                    "change_type": v.change_type,
                    "content_snapshot": v.content_snapshot,
                    "diff_summary": v.diff_summary,
                    "changed_by": v.changed_by,
                    "change_reason": v.change_reason,
                    "created_at": v.created_at.isoformat(),
                }
                for v in versions
            ],
            "total": len(versions),
        }


@app.post("/memory/{memory_id}/feedback")
async def submit_memory_feedback(
    memory_id: str,
    request: FeedbackRequest,
    user_id: str = Query("default"),
    tenant_id: str = Query("default"),
):
    """
    Submit feedback on a memory (Mem0-style).
    
    Rating: -1 (negative), 0 (neutral), 1 (positive)
    Types: no_strong_match, couldnt_save, conflicting_memories, wrong_extraction, missing_context
    """
    db = await get_database()
    from backtrack_storage import MemoryFeedback
    from uuid import uuid4
    
    async with db.session() as session:
        feedback = MemoryFeedback(
            id=uuid4(),
            memory_id=UUID(memory_id),
            user_id=user_id,
            tenant_id=tenant_id,
            rating=request.rating,
            feedback_type=request.feedback_type,
            comment=request.comment,
        )
        session.add(feedback)
        await session.commit()
        
        return {
            "id": str(feedback.id),
            "memory_id": memory_id,
            "rating": feedback.rating,
            "feedback_type": feedback.feedback_type,
            "created_at": feedback.created_at.isoformat(),
        }


@app.get("/memory/{memory_id}/similar")
async def get_similar_memories(
    memory_id: str,
    limit: int = Query(10, ge=1, le=50),
):
    """
    Find memories similar to the given memory.
    
    Uses the memory's embedding to find similar content.
    """
    db = await get_database()
    from backtrack_storage import EmbeddingRepository, MemoryRepository
    
    async with db.session() as session:
        memory_repo = MemoryRepository(session)
        embed_repo = EmbeddingRepository(session)
        
        # Get memory embedding
        memory = await memory_repo.get_by_id(UUID(memory_id), include_embeddings=True)
        if not memory:
            raise HTTPException(status_code=404, detail="Memory not found")
        
        # Get first embedding
        if not memory.embeddings:
            return {"memory_id": memory_id, "similar": [], "total": 0}
        
        embedding = memory.embeddings[0]
        if embedding.scene_embedding is None:
            return {"memory_id": memory_id, "similar": [], "total": 0}
        
        # Search for similar
        results = await embed_repo.search_similar(
            query_embedding=embedding.scene_embedding,
            user_id=memory.user_id,
            tenant_id=memory.tenant_id,
            limit=limit + 1,  # +1 to exclude self
        )
        
        # Filter out self
        similar = [
            {
                "memory_id": str(r["memory_id"]),
                "score": r["score"],
            }
            for r in results
            if str(r["memory_id"]) != memory_id
        ][:limit]
        
        return {
            "memory_id": memory_id,
            "similar": similar,
            "total": len(similar),
        }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8004)

