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
    
    # VLM Description Service (Fireworks.ai)
    vlm_api_url: str = "https://api.fireworks.ai/inference/v1"
    vlm_api_key: str = ""  # Set via INGESTION_VLM_API_KEY
    vlm_model: str = "accounts/fireworks/models/qwen3-vl-235b-a22b-instruct"  # Best available VLM
    generate_descriptions: bool = True  # Enable VLM description generation
    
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
    generate_description: bool = True  # NEW: Generate VLM visual description


class IngestResponse(BaseModel):
    """Ingestion response."""
    memory_id: str
    visual_content_url: str
    embedding_generated: bool
    scene_graph_generated: bool
    object_count: int
    processing_time_ms: int
    description: Optional[str] = None  # NEW: VLM-generated visual description
    detected_objects: Optional[list[str]] = None  # NEW: List of detected object labels
    scene_graph: Optional[dict] = None  # NEW: Scene graph summary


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


async def generate_vlm_description(image_bytes: bytes, detected_objects: list[str] = None) -> str:
    """
    Generate a rich visual description using VLM.
    
    This creates enterprise-grade visual memory content that enables:
    - Accurate text-based retrieval
    - Rich context for downstream VLM queries
    - Semantic understanding of visual content
    
    NOTE: Fireworks.ai VLMs only support: png, jpg, jpeg, gif, bmp, tiff, ppm
    WebP is NOT supported, so we convert to JPEG before sending.
    """
    if not settings.vlm_api_key:
        logger.warning("VLM API key not configured, skipping description generation")
        return None
    
    # Convert image to JPEG for VLM compatibility (Fireworks doesn't support WebP!)
    try:
        img = Image.open(BytesIO(image_bytes))
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
        jpeg_buffer = BytesIO()
        img.save(jpeg_buffer, format="JPEG", quality=90)
        jpeg_bytes = jpeg_buffer.getvalue()
        logger.debug("Converted image to JPEG for VLM", original_size=len(image_bytes), jpeg_size=len(jpeg_bytes))
    except Exception as e:
        logger.warning("Failed to convert image to JPEG, using original", error=str(e))
        jpeg_bytes = image_bytes
    
    client = await get_http_client()
    
    # Build context-aware prompt
    object_context = ""
    if detected_objects and len(detected_objects) > 0:
        object_context = f"\nDetected objects in scene: {', '.join(detected_objects[:10])}"
    
    prompt = f"""Analyze this image and provide a comprehensive visual description for a memory retrieval system.

Include:
1. **Main subjects**: People, faces, key objects (describe appearance, clothing, expressions for people)
2. **Scene context**: Environment, setting, time of day, indoor/outdoor
3. **Spatial layout**: Where objects/people are positioned relative to each other
4. **Visual details**: Colors, textures, lighting, notable visual elements
5. **Text/signage**: Any visible text, labels, or writing
6. **Actions/activities**: What's happening in the scene
{object_context}

Write a detailed but concise description (2-4 sentences) that would help retrieve this image when searching for any of its contents. Be specific about people's appearances, facial features, and any identifying characteristics."""

    try:
        response = await client.post(
            f"{settings.vlm_api_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.vlm_api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.vlm_model,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{base64.b64encode(jpeg_bytes).decode()}"
                                }
                            },
                            {
                                "type": "text",
                                "text": prompt
                            }
                        ]
                    }
                ],
                "max_tokens": 500,
                "temperature": 0.3,  # Lower temperature for more factual descriptions
            },
            timeout=30.0,
        )
        response.raise_for_status()
        result = response.json()
        
        description = result.get("choices", [{}])[0].get("message", {}).get("content", "")
        logger.info("Generated VLM description", length=len(description))
        return description
    
    except Exception as e:
        logger.warning("VLM description generation failed", error=str(e))
        return None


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
            
            # Create memory with the SAME ID as used for MinIO storage
            # This ensures the image endpoint can find the images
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
                id=UUID(memory_id),  # Use the same ID as MinIO storage path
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
        
        # Extract detected object labels for context
        detected_objects = [obj["label"] for obj in embed_result.get("objects", [])]
        
        # Generate VLM description (enterprise feature)
        vlm_description = None
        if request.generate_description and settings.generate_descriptions:
            vlm_description = await generate_vlm_description(image_bytes, detected_objects)
            
            # Update memory with VLM description as content
            if vlm_description:
                async with db.session() as session:
                    memory_repo = MemoryRepository(session)
                    # Combine user content with VLM description
                    rich_content = vlm_description
                    if request.content:
                        rich_content = f"{request.content}\n\n---\n{vlm_description}"
                    
                    await memory_repo.update(
                        UUID(memory_id),
                        content=rich_content,
                        metadata={
                            **memory.metadata_,
                            "vlm_description": vlm_description,
                            "detected_objects": detected_objects,
                            "vlm_model": settings.vlm_model,
                        },
                    )
        
        # Generate scene graph (optional)
        scene_graph_generated = False
        scene_graph_result = None
        if request.generate_scene_graph and settings.generate_scene_graph:
            try:
                scene_graph_result = await call_scene_graph_service(image_bytes, memory_id)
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
            description=vlm_description,
            detected_objects=detected_objects if detected_objects else None,
            scene_graph=scene_graph_result,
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


# ============= Image Proxy Endpoints =============

@app.get("/image/{memory_id}")
async def get_image(memory_id: str, size: str = "full"):
    """
    Proxy endpoint to serve images from MinIO.
    
    Args:
        memory_id: The memory ID
        size: Image size - 'full', '768', '384', or '128'
    
    Returns:
        Image bytes with appropriate content-type
    """
    from starlette.responses import StreamingResponse
    
    minio = get_minio()
    
    # Determine object name based on size
    if size == "full":
        object_name = f"memories/{memory_id}/full.webp"
    else:
        object_name = f"memories/{memory_id}/thumb_{size}.webp"
    
    try:
        response = minio.get_object(settings.minio_bucket, object_name)
        return StreamingResponse(
            response,
            media_type="image/webp",
            headers={
                "Cache-Control": "public, max-age=31536000",
                "Content-Disposition": f"inline; filename={memory_id}_{size}.webp"
            }
        )
    except Exception as e:
        logger.warning("Image not found", memory_id=memory_id, size=size, error=str(e))
        raise HTTPException(status_code=404, detail="Image not found")


@app.get("/image/{memory_id}/base64")
async def get_image_base64(memory_id: str, size: str = "384", format: str = "jpeg"):
    """
    Get image as base64 for VLM analysis.
    
    This endpoint is used by the frontend to fetch images
    for passing to VLM during chat queries.
    
    IMPORTANT: Fireworks.ai VLMs only support: png, jpg, jpeg, gif, bmp, tiff, ppm
    WebP is NOT supported. By default, we convert to JPEG for VLM compatibility.
    
    Args:
        memory_id: The memory ID
        size: Image size - 'full', '768', '384', '128' or named: 'large', 'medium', 'small', 'thumb'
        format: Output format - 'jpeg' (default, VLM-compatible), 'png', or 'webp' (original)
    
    Returns:
        JSON with base64-encoded image in requested format
    """
    minio = get_minio()
    
    # Map named sizes to numeric sizes
    size_map = {
        "large": "768",
        "medium": "384",
        "small": "128",
        "thumb": "128",
    }
    actual_size = size_map.get(size.lower(), size)
    
    # Determine object name based on size
    if actual_size == "full":
        object_name = f"memories/{memory_id}/full.webp"
    else:
        object_name = f"memories/{memory_id}/thumb_{actual_size}.webp"
    
    try:
        response = minio.get_object(settings.minio_bucket, object_name)
        image_bytes = response.read()
        response.close()
        
        # Convert format if needed (Fireworks VLM doesn't support WebP!)
        if format.lower() in ("jpeg", "jpg", "png"):
            # Load WebP and convert to VLM-compatible format
            img = Image.open(BytesIO(image_bytes))
            
            # Convert to RGB if needed (for JPEG compatibility)
            if format.lower() in ("jpeg", "jpg") and img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
            
            output_buffer = BytesIO()
            output_format = "JPEG" if format.lower() in ("jpeg", "jpg") else "PNG"
            img.save(output_buffer, format=output_format, quality=90)
            output_bytes = output_buffer.getvalue()
            
            content_type = f"image/{format.lower()}"
            if format.lower() == "jpg":
                content_type = "image/jpeg"
            
            return {
                "memory_id": memory_id,
                "size": size,
                "content_type": content_type,
                "base64": base64.b64encode(output_bytes).decode(),
                "data_uri": f"data:{content_type};base64,{base64.b64encode(output_bytes).decode()}"
            }
        else:
            # Return original WebP
            return {
                "memory_id": memory_id,
                "size": size,
                "content_type": "image/webp",
                "base64": base64.b64encode(image_bytes).decode(),
                "data_uri": f"data:image/webp;base64,{base64.b64encode(image_bytes).decode()}"
            }
    except Exception as e:
        logger.warning("Image not found", memory_id=memory_id, size=size, error=str(e))
        raise HTTPException(status_code=404, detail="Image not found")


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


class UpdateMemoryRequest(BaseModel):
    """Request to update memory content/metadata."""
    content: Optional[str] = None
    metadata: Optional[dict] = None


@app.patch("/memory/{memory_id}")
async def update_memory(memory_id: str, request: UpdateMemoryRequest):
    """Update memory content and/or metadata."""
    db = await get_database()
    from backtrack_storage import MemoryRepository
    
    async with db.session() as session:
        repo = MemoryRepository(session)
        memory = await repo.get_by_id(UUID(memory_id))
        
        if not memory:
            raise HTTPException(status_code=404, detail="Memory not found")
        
        # Update fields
        if request.content is not None:
            memory.content = request.content
        
        if request.metadata is not None:
            # Merge with existing metadata
            existing_meta = memory.metadata_ or {}
            existing_meta.update(request.metadata)
            memory.metadata_ = existing_meta
        
        await session.commit()
        
        logger.info("Updated memory", memory_id=memory_id)
        
        return {
            "memory_id": str(memory.id),
            "content": memory.content,
            "metadata": memory.metadata_,
            "updated": True,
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
