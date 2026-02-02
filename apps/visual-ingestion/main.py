"""
Backtrack Visual Ingestion Service

Ingests images/videos, generates VLM embeddings, and stores memories.
"""

import asyncio
import time
import base64
import hashlib
from contextlib import asynccontextmanager
from datetime import datetime
from io import BytesIO
from typing import Optional
from uuid import UUID, uuid4

import httpx
import structlog
from fastapi import FastAPI, HTTPException, UploadFile, File, Form, BackgroundTasks
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from starlette.responses import Response
from PIL import Image
from minio import Minio

logger = structlog.get_logger()


# Metrics
INGESTION_TOTAL = Counter(
    "visual_ingestion_total",
    "Total ingestion requests",
    ["status", "type"]
)
INGESTION_LATENCY = Histogram(
    "visual_ingestion_seconds",
    "Ingestion latency",
    ["type"],
    buckets=[0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0]
)


class Settings(BaseSettings):
    """Ingestion service settings."""
    
    # MinIO
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "backtrack"
    minio_secret_key: str = "backtrack_dev"
    minio_secure: bool = False
    minio_bucket: str = "backtrack-memories"
    
    # Service URLs
    embedding_service_url: str = "http://localhost:8001"
    scene_graph_service_url: str = "http://localhost:8002"
    
    # Database
    database_url: str = "postgresql+asyncpg://backtrack:backtrack_dev@localhost:5433/backtrack"
    
    # Processing
    generate_scene_graph: bool = True
    generate_thumbnails: bool = True
    thumbnail_sizes: list[int] = [128, 384, 768]
    
    class Config:
        env_prefix = "INGESTION_"


settings = Settings()


# Request/Response models
class IngestRequest(BaseModel):
    """Image ingestion request."""
    image_base64: Optional[str] = None
    image_url: Optional[str] = None
    content: Optional[str] = None
    metadata: Optional[dict] = None
    generate_scene_graph: bool = True


class IngestResponse(BaseModel):
    """Ingestion response."""
    memory_id: str
    visual_content_url: str
    embedding_generated: bool
    scene_graph_generated: bool
    object_count: int
    processing_time_ms: int


class IngestionStatus(BaseModel):
    """Status of an ingestion job."""
    memory_id: str
    status: str  # pending, processing, completed, failed
    progress_percent: int
    error: Optional[str] = None


# Global clients
_minio_client: Optional[Minio] = None
_http_client: Optional[httpx.AsyncClient] = None
_database = None


def get_minio() -> Minio:
    """Get MinIO client."""
    global _minio_client
    if _minio_client is None:
        _minio_client = Minio(
            settings.minio_endpoint,
            access_key=settings.minio_access_key,
            secret_key=settings.minio_secret_key,
            secure=settings.minio_secure,
        )
        # Ensure bucket exists
        if not _minio_client.bucket_exists(settings.minio_bucket):
            _minio_client.make_bucket(settings.minio_bucket)
        logger.info("Connected to MinIO", endpoint=settings.minio_endpoint)
    return _minio_client


async def get_http_client() -> httpx.AsyncClient:
    """Get HTTP client for service calls."""
    global _http_client
    if _http_client is None:
        _http_client = httpx.AsyncClient(timeout=60.0)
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


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan."""
    logger.info("Starting Visual Ingestion Service", version="0.1.0")
    
    # Initialize clients
    get_minio()
    await get_http_client()
    await get_database()
    
    yield
    
    # Cleanup
    global _http_client, _database
    if _http_client:
        await _http_client.aclose()
    if _database:
        await _database.disconnect()
    
    logger.info("Shutting down Visual Ingestion Service")


app = FastAPI(
    title="Backtrack Visual Ingestion",
    description="Ingest images and videos into VLM memory",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health")
async def health():
    """Health check."""
    return {"status": "healthy", "service": "visual-ingestion"}


@app.get("/metrics")
async def metrics():
    """Prometheus metrics."""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


def compute_content_hash(data: bytes) -> str:
    """Compute SHA-256 hash of content."""
    return hashlib.sha256(data).hexdigest()


async def upload_to_minio(
    data: bytes,
    object_name: str,
    content_type: str = "image/png",
) -> str:
    """Upload data to MinIO and return URL."""
    minio = get_minio()
    
    minio.put_object(
        settings.minio_bucket,
        object_name,
        BytesIO(data),
        length=len(data),
        content_type=content_type,
    )
    
    return f"s3://{settings.minio_bucket}/{object_name}"


async def generate_thumbnails(image: Image.Image, memory_id: str) -> dict:
    """Generate and upload thumbnails at multiple resolutions."""
    minio = get_minio()
    resolution_levels = {}
    
    for size in settings.thumbnail_sizes:
        # Resize maintaining aspect ratio
        img_copy = image.copy()
        img_copy.thumbnail((size, size), Image.Resampling.LANCZOS)
        
        # Save to bytes
        buffer = BytesIO()
        img_copy.save(buffer, format="WEBP", quality=85)
        buffer.seek(0)
        
        object_name = f"memories/{memory_id}/thumb_{size}.webp"
        await upload_to_minio(buffer.getvalue(), object_name, "image/webp")
        
        resolution_levels[f"{size}"] = f"s3://{settings.minio_bucket}/{object_name}"
    
    return resolution_levels


async def call_embedding_service(image_bytes: bytes) -> dict:
    """Call embedding service to generate embeddings."""
    client = await get_http_client()
    
    response = await client.post(
        f"{settings.embedding_service_url}/embed",
        json={
            "image_base64": base64.b64encode(image_bytes).decode(),
            "include_objects": True,
            "include_scene": True,
        },
    )
    response.raise_for_status()
    return response.json()


async def call_scene_graph_service(image_bytes: bytes, memory_id: str) -> dict:
    """Call scene graph service to generate and store graph."""
    client = await get_http_client()
    
    response = await client.post(
        f"{settings.scene_graph_service_url}/generate",
        json={
            "image_base64": base64.b64encode(image_bytes).decode(),
            "memory_id": memory_id,
            "include_text": True,
            "store_in_neo4j": True,
        },
    )
    response.raise_for_status()
    return response.json()


@app.post("/ingest", response_model=IngestResponse)
async def ingest_image(request: IngestRequest):
    """
    Ingest an image into VLM memory.
    
    Pipeline:
    1. Decode/fetch image
    2. Upload to MinIO
    3. Generate thumbnails
    4. Call embedding service
    5. Store memory + embeddings in PostgreSQL
    6. Optionally generate scene graph
    """
    start_time = time.time()
    
    try:
        # Get image bytes
        if request.image_base64:
            image_bytes = base64.b64decode(request.image_base64)
        elif request.image_url:
            client = await get_http_client()
            response = await client.get(request.image_url)
            response.raise_for_status()
            image_bytes = response.content
        else:
            raise HTTPException(status_code=400, detail="No image provided")
        
        # Load and validate image
        image = Image.open(BytesIO(image_bytes))
        if image.mode != "RGB":
            image = image.convert("RGB")
        
        # Generate memory ID
        memory_id = str(uuid4())
        content_hash = compute_content_hash(image_bytes)
        
        # Upload full image
        full_buffer = BytesIO()
        image.save(full_buffer, format="WEBP", quality=90)
        full_buffer.seek(0)
        
        object_name = f"memories/{memory_id}/full.webp"
        visual_url = await upload_to_minio(full_buffer.getvalue(), object_name, "image/webp")
        
        # Generate thumbnails
        resolution_levels = await generate_thumbnails(image, memory_id)
        resolution_levels["full"] = visual_url
        
        # Call embedding service
        embed_result = await call_embedding_service(image_bytes)
        
        # Store in database
        db = await get_database()
        from backtrack_storage import MemoryRepository, EmbeddingRepository
        import numpy as np
        
        async with db.session() as session:
            memory_repo = MemoryRepository(session)
            embed_repo = EmbeddingRepository(session)
            
            # Create memory
            memory = await memory_repo.create(
                user_id="default",  # TODO: from auth
                tenant_id="default",
                content=request.content,
                visual_content_url=visual_url,
                metadata={
                    "content_hash": content_hash,
                    "width": image.width,
                    "height": image.height,
                    "format": "webp",
                    **(request.metadata or {}),
                },
            )
            memory.resolution_levels = resolution_levels
            
            # Store embeddings
            await embed_repo.create(
                memory_id=memory.id,
                user_id="default",
                tenant_id="default",
                scene_embedding=np.array(embed_result["scene_embedding"]),
                composition_embedding=(
                    np.array(embed_result["composition_embedding"])
                    if embed_result.get("composition_embedding") else None
                ),
                embedding_model=embed_result.get("model", "siglip-so400m"),
            )
            
            # Store object embeddings
            for obj in embed_result.get("objects", []):
                if obj.get("embedding"):
                    await embed_repo.add_object_embedding(
                        memory_id=memory.id,
                        label=obj["label"],
                        bbox=obj["bbox"],
                        confidence=obj["confidence"],
                        embedding=np.array(obj["embedding"]),
                        attributes=obj.get("attributes"),
                    )
        
        # Generate scene graph (optional)
        scene_graph_generated = False
        if request.generate_scene_graph and settings.generate_scene_graph:
            try:
                await call_scene_graph_service(image_bytes, memory_id)
                scene_graph_generated = True
                
                # Update memory
                async with db.session() as session:
                    memory_repo = MemoryRepository(session)
                    await memory_repo.update(
                        UUID(memory_id),
                        has_scene_graph=True,
                    )
            except Exception as e:
                logger.warning("Scene graph generation failed", error=str(e))
        
        processing_time = int((time.time() - start_time) * 1000)
        INGESTION_TOTAL.labels(status="success", type="image").inc()
        INGESTION_LATENCY.labels(type="image").observe(time.time() - start_time)
        
        return IngestResponse(
            memory_id=memory_id,
            visual_content_url=visual_url,
            embedding_generated=True,
            scene_graph_generated=scene_graph_generated,
            object_count=len(embed_result.get("objects", [])),
            processing_time_ms=processing_time,
        )
    
    except HTTPException:
        raise
    except Exception as e:
        INGESTION_TOTAL.labels(status="error", type="image").inc()
        logger.error("Ingestion failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/ingest/file")
async def ingest_file(
    file: UploadFile = File(...),
    content: Optional[str] = Form(None),
    generate_scene_graph: bool = Form(True),
):
    """Ingest from file upload."""
    contents = await file.read()
    
    request = IngestRequest(
        image_base64=base64.b64encode(contents).decode(),
        content=content,
        generate_scene_graph=generate_scene_graph,
    )
    
    return await ingest_image(request)


@app.post("/ingest/batch")
async def ingest_batch(
    images: list[str],  # Base64 encoded
    background_tasks: BackgroundTasks,
):
    """
    Batch ingestion for multiple images.
    
    Returns job ID for status tracking.
    """
    job_id = str(uuid4())
    
    # Process in background
    async def process_batch():
        results = []
        for img_b64 in images:
            try:
                request = IngestRequest(image_base64=img_b64)
                result = await ingest_image(request)
                results.append({"memory_id": result.memory_id, "status": "success"})
            except Exception as e:
                results.append({"error": str(e), "status": "failed"})
        
        logger.info("Batch ingestion complete", job_id=job_id, count=len(results))
    
    background_tasks.add_task(process_batch)
    
    return {
        "job_id": job_id,
        "count": len(images),
        "status": "processing",
    }


@app.get("/memory/{memory_id}")
async def get_memory(memory_id: str):
    """Get memory details."""
    db = await get_database()
    from backtrack_storage import MemoryRepository
    
    async with db.session() as session:
        repo = MemoryRepository(session)
        memory = await repo.get_by_id(UUID(memory_id), include_embeddings=True)
        
        if not memory:
            raise HTTPException(status_code=404, detail="Memory not found")
        
        return {
            "id": str(memory.id),
            "content": memory.content,
            "visual_content_url": memory.visual_content_url,
            "resolution_levels": memory.resolution_levels,
            "has_scene_graph": memory.has_scene_graph,
            "object_count": len(memory.object_embeddings),
            "metadata": memory.metadata_,
            "created_at": memory.created_at.isoformat(),
            "access_count": memory.access_count,
        }


@app.delete("/memory/{memory_id}")
async def delete_memory(memory_id: str):
    """Delete a memory and associated data."""
    db = await get_database()
    from backtrack_storage import MemoryRepository
    
    async with db.session() as session:
        repo = MemoryRepository(session)
        deleted = await repo.delete(UUID(memory_id))
        
        if not deleted:
            raise HTTPException(status_code=404, detail="Memory not found")
    
    # Also try to delete scene graph from Neo4j
    try:
        client = await get_http_client()
        await client.delete(f"{settings.scene_graph_service_url}/graph/memory/{memory_id}")
    except Exception:
        pass  # Scene graph might not exist
    
    return {"deleted": True, "memory_id": memory_id}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8003)
