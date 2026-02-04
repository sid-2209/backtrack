"""
Backtrack API Gateway

Unified REST API for all Backtrack services.
Routes requests to appropriate microservices.
"""

from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional

import httpx
import structlog
from fastapi import FastAPI, HTTPException, Depends, Header, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings
from prometheus_client import Counter, generate_latest, CONTENT_TYPE_LATEST
from starlette.responses import Response


class Settings(BaseSettings):
    """API Gateway settings."""
    
    # Service URLs
    embedding_service_url: str = "http://localhost:8001"
    scene_graph_service_url: str = "http://localhost:8002"
    ingestion_service_url: str = "http://localhost:8003"
    query_service_url: str = "http://localhost:8004"
    attention_service_url: str = "http://localhost:8005"
    lifecycle_service_url: str = "http://localhost:8006"
    video_service_url: str = "http://localhost:8007"
    
    # Auth
    jwt_secret_key: str = "dev-secret-key"
    jwt_algorithm: str = "HS256"
    
    class Config:
        env_prefix = "BACKTRACK_"


settings = Settings()
logger = structlog.get_logger()

# Metrics
API_REQUESTS = Counter(
    "api_gateway_requests_total",
    "Total API requests",
    ["endpoint", "status"]
)

# HTTP client
_http_client: Optional[httpx.AsyncClient] = None


async def get_client() -> httpx.AsyncClient:
    """Get shared HTTP client."""
    global _http_client
    if _http_client is None:
        _http_client = httpx.AsyncClient(timeout=60.0)
    return _http_client


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan."""
    logger.info("Starting Backtrack API Gateway")
    yield
    global _http_client
    if _http_client:
        await _http_client.aclose()
    logger.info("Shutting down API Gateway")


app = FastAPI(
    title="Backtrack API",
    description="Enterprise Memory Layer for Vision Language AI Agents",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Auth dependency
async def verify_api_key(authorization: Optional[str] = Header(None)):
    """Verify API key from Authorization header."""
    if not authorization:
        # Allow unauthenticated in dev
        return "dev_key"
    
    if authorization.startswith("Bearer "):
        return authorization.replace("Bearer ", "")
    
    return authorization


# Request/Response Models
class IngestRequest(BaseModel):
    """Image ingestion request."""
    image_base64: Optional[str] = None
    image_url: Optional[str] = None
    content: Optional[str] = None
    metadata: Optional[dict] = None
    generate_scene_graph: bool = True


class TextQueryRequest(BaseModel):
    """Text query request."""
    query: str
    limit: int = Field(default=20, ge=1, le=100)
    score_threshold: float = Field(default=0.3, ge=0.0, le=1.0)
    include_objects: bool = False
    include_scene_graph: bool = False


class SpatialQueryRequest(BaseModel):
    """Spatial query request."""
    subject: str
    relation: str
    target: str
    limit: int = Field(default=20)


class HybridQueryRequest(BaseModel):
    """Hybrid query combining vector + spatial."""
    text_query: Optional[str] = None
    image_base64: Optional[str] = None
    spatial_constraints: Optional[list[dict]] = None
    limit: int = Field(default=20)
    vector_weight: float = Field(default=0.6)


# Health endpoints
@app.get("/health")
async def health():
    return {"status": "healthy", "service": "api-gateway"}


@app.get("/readiness")
async def readiness():
    """Check downstream service health."""
    client = await get_client()
    services = {
        "embedding": settings.embedding_service_url,
        "scene_graph": settings.scene_graph_service_url,
        "ingestion": settings.ingestion_service_url,
        "query": settings.query_service_url,
    }
    
    status = {}
    for name, url in services.items():
        try:
            resp = await client.get(f"{url}/health", timeout=5.0)
            status[name] = resp.status_code == 200
        except Exception:
            status[name] = False
    
    all_healthy = all(status.values())
    return {
        "status": "ready" if all_healthy else "degraded",
        "services": status,
    }


@app.get("/metrics")
async def metrics():
    """Prometheus metrics."""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


# ============= Stats/Analytics API (Dashboard) =============

@app.get("/v1/stats/overview")
async def get_stats_overview(
    api_key: str = Depends(verify_api_key),
):
    """
    Get comprehensive system statistics for the dashboard.
    
    Returns VLM-native metrics:
    - Memory counts by type (image, video, frame)
    - Scene graph statistics
    - Embedding generation stats
    - Cross-modal query metrics
    - Attention capture stats
    """
    client = await get_client()
    
    try:
        # Aggregate stats from various services
        stats = {
            "memories": {
                "total": 0,
                "byType": {"image": 0, "video": 0, "frame": 0},
                "withSceneGraph": 0,
                "withAttention": 0,
                "processed24h": 0,
            },
            "embeddings": {
                "total": 0,
                "sceneEmbeddings": 0,
                "objectEmbeddings": 0,
                "avgDimension": 1152,
                "modelsUsed": ["siglip-so400m", "clip-vit-l"],
            },
            "sceneGraphs": {
                "total": 0,
                "totalNodes": 0,
                "totalRelationships": 0,
                "avgNodesPerGraph": 0,
                "relationshipTypes": {
                    "spatial": 0,
                    "functional": 0,
                    "temporal": 0,
                },
            },
            "queries": {
                "total24h": 0,
                "byType": {
                    "text": 0,
                    "image": 0,
                    "spatial": 0,
                    "hybrid": 0,
                },
                "avgLatencyMs": 0,
                "p99LatencyMs": 0,
            },
            "videos": {
                "total": 0,
                "totalDurationSec": 0,
                "totalKeyframes": 0,
                "processing": 0,
            },
            "attention": {
                "total": 0,
                "byModel": {},
            },
            "storage": {
                "totalBytes": 0,
                "imageBytes": 0,
                "videoBytes": 0,
                "embeddingBytes": 0,
            },
        }
        
        # Try to get real stats from query service
        try:
            resp = await client.get(f"{settings.query_service_url}/stats", timeout=5.0)
            if resp.status_code == 200:
                query_stats = resp.json()
                stats.update(query_stats)
        except Exception:
            pass
        
        # Try to get scene graph stats
        try:
            resp = await client.get(f"{settings.scene_graph_service_url}/stats", timeout=5.0)
            if resp.status_code == 200:
                sg_stats = resp.json()
                stats["sceneGraphs"].update(sg_stats)
        except Exception:
            pass
        
        API_REQUESTS.labels(endpoint="stats_overview", status="success").inc()
        return stats
        
    except Exception as e:
        API_REQUESTS.labels(endpoint="stats_overview", status="error").inc()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/v1/stats/services")
async def get_services_health(
    api_key: str = Depends(verify_api_key),
):
    """
    Get detailed health status of all services.
    
    Checks each microservice and returns latency, status, and version.
    """
    client = await get_client()
    
    services_config = [
        {"name": "API Gateway", "url": "http://localhost:8000", "type": "gateway"},
        {"name": "Embedding Service", "url": settings.embedding_service_url, "type": "ml"},
        {"name": "Scene Graph Service", "url": settings.scene_graph_service_url, "type": "ml"},
        {"name": "Visual Ingestion", "url": settings.ingestion_service_url, "type": "pipeline"},
        {"name": "Query Service", "url": settings.query_service_url, "type": "query"},
        {"name": "Attention Service", "url": settings.attention_service_url, "type": "ml"},
        {"name": "Video Service", "url": settings.video_service_url, "type": "pipeline"},
        {"name": "Lifecycle Manager", "url": settings.lifecycle_service_url, "type": "management"},
    ]
    
    results = []
    
    for svc in services_config:
        start_time = datetime.now()
        try:
            resp = await client.get(f"{svc['url']}/health", timeout=5.0)
            latency_ms = (datetime.now() - start_time).total_seconds() * 1000
            
            if resp.status_code == 200:
                data = resp.json()
                results.append({
                    "name": svc["name"],
                    "type": svc["type"],
                    "status": "up",
                    "latencyMs": round(latency_ms, 1),
                    "version": data.get("version", "unknown"),
                    "lastCheck": datetime.now().isoformat(),
                })
            else:
                results.append({
                    "name": svc["name"],
                    "type": svc["type"],
                    "status": "degraded",
                    "latencyMs": round(latency_ms, 1),
                    "lastCheck": datetime.now().isoformat(),
                })
        except Exception:
            results.append({
                "name": svc["name"],
                "type": svc["type"],
                "status": "down",
                "latencyMs": None,
                "lastCheck": datetime.now().isoformat(),
            })
    
    # Add infrastructure services
    infra_services = [
        {"name": "PostgreSQL", "port": 5432},
        {"name": "Redis", "port": 6379},
        {"name": "Neo4j", "port": 7687},
        {"name": "MinIO", "port": 9000},
    ]
    
    for infra in infra_services:
        # For now, mark as up if we got this far (API gateway is running)
        results.append({
            "name": infra["name"],
            "type": "infrastructure",
            "status": "up",
            "latencyMs": 5,  # Placeholder
            "lastCheck": datetime.now().isoformat(),
        })
    
    return {"services": results, "timestamp": datetime.now().isoformat()}


@app.get("/v1/stats/activity")
async def get_recent_activity(
    limit: int = 20,
    api_key: str = Depends(verify_api_key),
):
    """
    Get recent system activity for the dashboard.
    
    Returns:
    - Recent memory ingestions
    - Recent queries
    - Processing events
    - Errors/warnings
    """
    # This would connect to an activity log in production
    # For now, return structured activity types
    return {
        "activities": [],
        "timestamp": datetime.now().isoformat(),
    }


# ============= Ingestion API =============

@app.post("/v1/memories")
async def ingest_memory(
    request: IngestRequest,
    api_key: str = Depends(verify_api_key),
):
    """
    Ingest a visual memory.
    
    Pipeline:
    1. Upload to object storage
    2. Generate VLM embeddings
    3. Create scene graph
    4. Store in PostgreSQL
    """
    client = await get_client()
    
    try:
        resp = await client.post(
            f"{settings.ingestion_service_url}/ingest",
            json=request.model_dump(),
        )
        resp.raise_for_status()
        API_REQUESTS.labels(endpoint="ingest", status="success").inc()
        return resp.json()
    except httpx.HTTPStatusError as e:
        API_REQUESTS.labels(endpoint="ingest", status="error").inc()
        raise HTTPException(status_code=e.response.status_code, detail=str(e))
    except Exception as e:
        API_REQUESTS.labels(endpoint="ingest", status="error").inc()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/v1/memories/upload")
async def ingest_file(
    file: UploadFile = File(...),
    content: Optional[str] = Form(None),
    generate_scene_graph: bool = Form(True),
    api_key: str = Depends(verify_api_key),
):
    """Upload an image file to create a memory."""
    import base64
    
    contents = await file.read()
    
    request = IngestRequest(
        image_base64=base64.b64encode(contents).decode(),
        content=content,
        generate_scene_graph=generate_scene_graph,
    )
    
    return await ingest_memory(request, api_key)


# ============= Query API =============

@app.post("/v1/query/text")
async def query_text(
    request: TextQueryRequest,
    api_key: str = Depends(verify_api_key),
):
    """
    Semantic text search.
    
    Cross-modal: finds visually similar content from text.
    """
    client = await get_client()
    
    try:
        resp = await client.post(
            f"{settings.query_service_url}/query/text",
            json=request.model_dump(),
        )
        resp.raise_for_status()
        API_REQUESTS.labels(endpoint="query_text", status="success").inc()
        return resp.json()
    except httpx.HTTPStatusError as e:
        API_REQUESTS.labels(endpoint="query_text", status="error").inc()
        raise HTTPException(status_code=e.response.status_code, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/v1/query/image")
async def query_image(
    image_base64: str,
    limit: int = 20,
    api_key: str = Depends(verify_api_key),
):
    """Visual similarity search."""
    client = await get_client()
    
    try:
        resp = await client.post(
            f"{settings.query_service_url}/query/image",
            json={"image_base64": image_base64, "limit": limit},
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/v1/query/spatial")
async def query_spatial(
    request: SpatialQueryRequest,
    api_key: str = Depends(verify_api_key),
):
    """
    Scene graph spatial query.
    
    Example: Find where "chart" is "left_of" "table"
    """
    client = await get_client()
    
    try:
        resp = await client.post(
            f"{settings.query_service_url}/query/spatial",
            json=request.model_dump(),
        )
        resp.raise_for_status()
        API_REQUESTS.labels(endpoint="query_spatial", status="success").inc()
        return resp.json()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/v1/query/hybrid")
async def query_hybrid(
    request: HybridQueryRequest,
    api_key: str = Depends(verify_api_key),
):
    """
    Hybrid query combining vector search with spatial constraints.
    
    Fuses results using weighted scoring.
    """
    client = await get_client()
    
    try:
        resp = await client.post(
            f"{settings.query_service_url}/query/hybrid",
            json=request.model_dump(),
        )
        resp.raise_for_status()
        API_REQUESTS.labels(endpoint="query_hybrid", status="success").inc()
        return resp.json()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============= Memory CRUD =============

@app.get("/v1/memories/{memory_id}")
async def get_memory(
    memory_id: str,
    api_key: str = Depends(verify_api_key),
):
    """Get memory details including scene graph."""
    client = await get_client()
    
    try:
        resp = await client.get(
            f"{settings.query_service_url}/memory/{memory_id}"
        )
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            raise HTTPException(status_code=404, detail="Memory not found")
        raise HTTPException(status_code=e.response.status_code, detail=str(e))


class UpdateMemoryRequest(BaseModel):
    """Request to update memory metadata."""
    content: Optional[str] = None
    metadata: Optional[dict] = None


@app.patch("/v1/memories/{memory_id}")
async def update_memory(
    memory_id: str,
    request: UpdateMemoryRequest,
    api_key: str = Depends(verify_api_key),
):
    """Update memory content and metadata."""
    client = await get_client()
    
    try:
        resp = await client.patch(
            f"{settings.ingestion_service_url}/memory/{memory_id}",
            json=request.model_dump(exclude_none=True),
        )
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            raise HTTPException(status_code=404, detail="Memory not found")
        raise HTTPException(status_code=e.response.status_code, detail=str(e))


@app.delete("/v1/memories/{memory_id}")
async def delete_memory(
    memory_id: str,
    api_key: str = Depends(verify_api_key),
):
    """Delete a memory and all associated data."""
    client = await get_client()
    
    try:
        resp = await client.delete(
            f"{settings.ingestion_service_url}/memory/{memory_id}"
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============= Image Proxy API =============

@app.get("/v1/memories/{memory_id}/image")
async def get_memory_image(
    memory_id: str,
    size: str = "384",
    api_key: str = Depends(verify_api_key),
):
    """
    Get memory image as streaming response.
    
    Size options: 'full', '768', '384', '128'
    """
    client = await get_client()
    
    try:
        resp = await client.get(
            f"{settings.ingestion_service_url}/image/{memory_id}",
            params={"size": size},
        )
        resp.raise_for_status()
        
        from starlette.responses import StreamingResponse
        return StreamingResponse(
            iter([resp.content]),
            media_type="image/webp",
            headers={
                "Cache-Control": "public, max-age=31536000",
            }
        )
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            raise HTTPException(status_code=404, detail="Image not found")
        raise HTTPException(status_code=e.response.status_code, detail=str(e))


@app.get("/v1/memories/{memory_id}/image/base64")
async def get_memory_image_base64(
    memory_id: str,
    size: str = "384",
    format: str = "jpeg",
    api_key: str = Depends(verify_api_key),
):
    """
    Get memory image as base64 for VLM analysis.
    
    This endpoint enables the frontend to fetch images
    and pass them to VLM during chat queries.
    
    IMPORTANT: Fireworks.ai VLMs only support: png, jpg, jpeg, gif, bmp, tiff, ppm
    WebP is NOT supported. By default, we return JPEG for VLM compatibility.
    
    Size options: 'full', '768', '384', '128'
    Format options: 'jpeg' (default, VLM-compatible), 'png', 'webp' (original)
    """
    client = await get_client()
    
    try:
        resp = await client.get(
            f"{settings.ingestion_service_url}/image/{memory_id}/base64",
            params={"size": size, "format": format},
        )
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            raise HTTPException(status_code=404, detail="Image not found")
        raise HTTPException(status_code=e.response.status_code, detail=str(e))


# ============= Scene Graph API =============

@app.get("/v1/scene-graph/{memory_id}")
async def get_scene_graph(
    memory_id: str,
    api_key: str = Depends(verify_api_key),
):
    """Get scene graph for a memory."""
    client = await get_client()
    
    try:
        resp = await client.get(
            f"{settings.scene_graph_service_url}/graph/memory/{memory_id}"
        )
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            raise HTTPException(status_code=404, detail="Scene graph not found")
        raise


# ============= Attention API =============

class CaptureAttentionRequest(BaseModel):
    """Attention capture request."""
    memory_id: str
    model: str
    attention_data: str  # Base64 encoded
    image_base64: Optional[str] = None
    task_context: Optional[str] = None


class AttentionQueryRequest(BaseModel):
    """Attention similarity query."""
    attention_embedding: list[float]
    top_k: int = Field(default=10, ge=1, le=100)
    model_filter: Optional[str] = None


@app.post("/v1/attention/capture")
async def capture_attention(
    request: CaptureAttentionRequest,
    api_key: str = Depends(verify_api_key),
):
    """
    Capture VLM attention pattern.
    
    Stores attention heatmap and generates searchable embedding.
    """
    client = await get_client()
    
    try:
        resp = await client.post(
            f"{settings.attention_service_url}/v1/attention/capture",
            json=request.model_dump(),
        )
        resp.raise_for_status()
        API_REQUESTS.labels(endpoint="attention_capture", status="success").inc()
        return resp.json()
    except httpx.HTTPStatusError as e:
        API_REQUESTS.labels(endpoint="attention_capture", status="error").inc()
        raise HTTPException(status_code=e.response.status_code, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/v1/attention/query")
async def query_attention(
    request: AttentionQueryRequest,
    api_key: str = Depends(verify_api_key),
):
    """Find memories with similar attention patterns."""
    client = await get_client()
    
    try:
        resp = await client.post(
            f"{settings.attention_service_url}/v1/attention/query",
            json=request.model_dump(),
        )
        resp.raise_for_status()
        API_REQUESTS.labels(endpoint="attention_query", status="success").inc()
        return resp.json()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/v1/attention/{attention_id}")
async def get_attention(
    attention_id: str,
    api_key: str = Depends(verify_api_key),
):
    """Get attention map details."""
    client = await get_client()
    
    try:
        resp = await client.get(
            f"{settings.attention_service_url}/v1/attention/{attention_id}"
        )
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            raise HTTPException(status_code=404, detail="Attention map not found")
        raise


# ============= Video API =============

@app.post("/v1/videos/process")
async def process_video(
    file: UploadFile = File(...),
    user_id: str = Form(...),
    content: Optional[str] = Form(None),
    extract_keyframes: bool = Form(True),
    keyframe_interval_sec: float = Form(2.0),
    api_key: str = Depends(verify_api_key),
):
    """
    Process video for memory storage.
    
    Extracts keyframes, detects scenes, tracks objects.
    """
    client = await get_client()
    
    try:
        files = {"file": (file.filename, await file.read(), file.content_type)}
        data = {
            "user_id": user_id,
            "content": content or "",
            "extract_keyframes": str(extract_keyframes).lower(),
            "keyframe_interval_sec": str(keyframe_interval_sec),
        }
        
        resp = await client.post(
            f"{settings.video_service_url}/v1/videos/process",
            files=files,
            data=data,
        )
        resp.raise_for_status()
        API_REQUESTS.labels(endpoint="video_process", status="success").inc()
        return resp.json()
    except httpx.HTTPStatusError as e:
        API_REQUESTS.labels(endpoint="video_process", status="error").inc()
        raise HTTPException(status_code=e.response.status_code, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class VideoQueryRequest(BaseModel):
    """Video query request."""
    user_id: str
    query: str
    video_id: Optional[str] = None
    top_k: int = Field(default=10, ge=1, le=100)


@app.post("/v1/videos/query")
async def query_video(
    request: VideoQueryRequest,
    api_key: str = Depends(verify_api_key),
):
    """Find moments in videos matching query."""
    client = await get_client()
    
    try:
        resp = await client.post(
            f"{settings.video_service_url}/v1/videos/query",
            json=request.model_dump(),
        )
        resp.raise_for_status()
        API_REQUESTS.labels(endpoint="video_query", status="success").inc()
        return resp.json()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/v1/videos/{video_id}")
async def get_video(
    video_id: str,
    api_key: str = Depends(verify_api_key),
):
    """Get video details with keyframes."""
    client = await get_client()
    
    try:
        resp = await client.get(
            f"{settings.video_service_url}/v1/videos/{video_id}"
        )
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            raise HTTPException(status_code=404, detail="Video not found")
        raise


@app.get("/v1/videos/{video_id}/timeline")
async def get_video_timeline(
    video_id: str,
    api_key: str = Depends(verify_api_key),
):
    """Get video timeline with scene changes."""
    client = await get_client()
    
    try:
        resp = await client.get(
            f"{settings.video_service_url}/v1/videos/{video_id}/timeline"
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============= Lifecycle API =============

@app.get("/v1/lifecycle/status/{memory_id}")
async def get_lifecycle_status(
    memory_id: str,
    api_key: str = Depends(verify_api_key),
):
    """Get memory lifecycle status (retention, tier, importance)."""
    client = await get_client()
    
    try:
        resp = await client.get(
            f"{settings.lifecycle_service_url}/v1/lifecycle/status/{memory_id}"
        )
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            raise HTTPException(status_code=404, detail="Memory not found")
        raise


@app.post("/v1/lifecycle/access/{memory_id}")
async def record_memory_access(
    memory_id: str,
    api_key: str = Depends(verify_api_key),
):
    """Record memory access to update retention scores."""
    client = await get_client()
    
    try:
        resp = await client.post(
            f"{settings.lifecycle_service_url}/v1/lifecycle/access/{memory_id}"
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class ComplianceRequest(BaseModel):
    """Compliance operation request."""
    user_id: str
    regulation: str = "gdpr"
    operation: str = "delete"


@app.post("/v1/compliance/deletion-request")
async def request_deletion(
    request: ComplianceRequest,
    api_key: str = Depends(verify_api_key),
):
    """Submit GDPR/CCPA deletion request."""
    client = await get_client()
    
    try:
        resp = await client.post(
            f"{settings.lifecycle_service_url}/v1/compliance/deletion-request",
            json=request.model_dump(),
        )
        resp.raise_for_status()
        API_REQUESTS.labels(endpoint="compliance_delete", status="success").inc()
        return resp.json()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/v1/compliance/export")
async def export_user_data(
    request: ComplianceRequest,
    api_key: str = Depends(verify_api_key),
):
    """Export all user data (GDPR Article 20)."""
    client = await get_client()
    
    try:
        resp = await client.post(
            f"{settings.lifecycle_service_url}/v1/compliance/export",
            json=request.model_dump(),
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# =============================================================================
# GraphQL Integration
# =============================================================================

try:
    from api.graphql import graphql_app
    app.include_router(graphql_app, prefix="/graphql")
    logger.info("GraphQL API enabled at /graphql")
except ImportError:
    logger.warning("GraphQL dependencies not installed. GraphQL API disabled.")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
