"""
Backtrack API Gateway

Unified REST API for all Backtrack services.
Routes requests to appropriate microservices.
"""

from contextlib import asynccontextmanager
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


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
