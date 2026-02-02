"""
Backtrack API Gateway

Unified REST API for all Backtrack services.
"""

from contextlib import asynccontextmanager
from typing import Optional

import structlog
from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """API Gateway settings."""
    
    # Service URLs
    embedding_service_url: str = "http://embedding-service:8001"
    scene_graph_service_url: str = "http://scene-graph-service:8002"
    
    # Database
    database_url: str = "postgresql://backtrack:backtrack_dev@postgres:5432/backtrack"
    redis_url: str = "redis://redis:6379/0"
    
    # Auth
    jwt_secret_key: str = "dev-secret-key"
    jwt_algorithm: str = "HS256"
    
    class Config:
        env_prefix = "BACKTRACK_"


settings = Settings()
logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan."""
    logger.info("Starting Backtrack API Gateway")
    yield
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
    allow_origins=["*"],  # Configure properly in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Auth dependency
async def verify_api_key(authorization: Optional[str] = Header(None)):
    """Verify API key from Authorization header."""
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing API key")
    
    if not authorization.startswith("Bearer bt_"):
        raise HTTPException(status_code=401, detail="Invalid API key format")
    
    # In production, verify against database
    return authorization.replace("Bearer ", "")


# Models
class VisualMemoryRequest(BaseModel):
    """Request to store visual memory."""
    user_id: str
    content: str = ""
    visual_content: dict  # {data: base64, mime_type: str}
    extract_scene_graph: bool = True
    store_multi_resolution: bool = True
    metadata: dict = {}


class QueryRequest(BaseModel):
    """Query request."""
    user_id: str
    text: Optional[str] = None
    reference_image: Optional[dict] = None
    top_k: int = 10
    min_similarity: float = 0.0
    include_scene_graph: bool = False


# Health endpoints
@app.get("/health")
async def health():
    return {"status": "healthy", "service": "api-gateway"}


@app.get("/readiness")
async def readiness():
    # Check downstream services
    return {"status": "ready"}


# Visual Memory API
@app.post("/v1/visual/memories")
async def store_visual_memory(
    request: VisualMemoryRequest,
    api_key: str = Depends(verify_api_key),
):
    """
    Store a visual memory with VLM embeddings.
    
    Features:
    - Automatic scene graph extraction
    - Multi-resolution storage
    - Object detection and embedding
    """
    import httpx
    import uuid
    
    memory_id = str(uuid.uuid4())
    
    # Generate embeddings
    async with httpx.AsyncClient() as client:
        embed_response = await client.post(
            f"{settings.embedding_service_url}/embed",
            json={
                "image_base64": request.visual_content.get("data"),
                "include_objects": request.extract_scene_graph,
                "include_scene": True,
            },
            timeout=60.0,
        )
    
    if embed_response.status_code != 200:
        raise HTTPException(status_code=500, detail="Embedding generation failed")
    
    embeddings = embed_response.json()
    
    # TODO: Store in database
    # TODO: Generate scene graph if requested
    # TODO: Store in object storage
    
    return {
        "memory": {
            "id": memory_id,
            "user_id": request.user_id,
            "content": request.content,
            "has_scene_graph": request.extract_scene_graph,
            "metadata": request.metadata,
        },
        "embedding_model": embeddings.get("model"),
        "processing_time_ms": embeddings.get("processing_time_ms"),
    }


@app.post("/v1/visual/query")
async def query_visual_memories(
    request: QueryRequest,
    api_key: str = Depends(verify_api_key),
):
    """
    Query visual memories using text or image.
    
    Supports:
    - Text → Visual cross-modal search
    - Visual → Visual similarity search
    - Hybrid queries
    """
    # TODO: Generate query embedding
    # TODO: Vector similarity search
    # TODO: Return ranked results
    
    return {
        "memories": [],
        "total_count": 0,
        "query_time_ms": 0,
    }


@app.post("/v1/visual/spatial-query")
async def spatial_query(
    user_id: str,
    find: str,
    relationship: Optional[str] = None,
    target: Optional[str] = None,
    api_key: str = Depends(verify_api_key),
):
    """
    Query using spatial relationships.
    
    Example: Find images where "chart" is "left_of" "table"
    """
    # TODO: Query scene graph database
    return {
        "memories": [],
        "total_count": 0,
    }


# Video Memory API
@app.post("/v1/video/memories")
async def store_video_memory(
    user_id: str,
    api_key: str = Depends(verify_api_key),
):
    """Store video with keyframe extraction."""
    return {"status": "not_implemented"}


@app.get("/v1/video/{video_id}/keyframes")
async def get_keyframes(
    video_id: str,
    api_key: str = Depends(verify_api_key),
):
    """Get video keyframes."""
    return {"frames": []}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
