"""
Backtrack Embedding Service

GPU-accelerated VLM embedding generation using SigLIP 2.
"""

import asyncio
import time
from contextlib import asynccontextmanager
from typing import Optional
from io import BytesIO
import base64

import structlog
from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from starlette.responses import Response

logger = structlog.get_logger()


# Metrics
EMBEDDINGS_GENERATED = Counter(
    "embeddings_generated_total",
    "Total embeddings generated",
    ["model", "status"]
)
EMBEDDING_LATENCY = Histogram(
    "embedding_latency_seconds",
    "Embedding generation latency",
    ["model"],
    buckets=[0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]
)
OBJECTS_DETECTED = Counter(
    "objects_detected_total",
    "Total objects detected",
)
CACHE_HITS = Counter(
    "embedding_cache_hits_total",
    "Total embedding cache hits",
)
CACHE_MISSES = Counter(
    "embedding_cache_misses_total",
    "Total embedding cache misses",
)


class Settings(BaseSettings):
    """Embedding service settings."""
    
    # Model config
    siglip_model: str = "google/siglip-so400m-patch14-384"
    yolo_model: str = "yolov8x-worldv2.pt"
    
    # Performance
    use_gpu: bool = True
    use_fp16: bool = True
    max_objects: int = 50
    object_confidence: float = 0.3
    
    # Cache
    redis_url: str = "redis://localhost:6379/0"
    cache_enabled: bool = True
    cache_ttl: int = 86400 * 7
    
    class Config:
        env_prefix = "EMBEDDING_"


settings = Settings()


class EmbeddingRequest(BaseModel):
    """Request for embedding generation."""
    image_base64: Optional[str] = None
    text: Optional[str] = None
    include_objects: bool = True
    include_scene: bool = True
    detect_text: bool = False


class ObjectData(BaseModel):
    """Detected object with embedding."""
    label: str
    confidence: float
    bbox: dict
    embedding: list[float]
    attributes: dict = Field(default_factory=dict)


class EmbeddingResponse(BaseModel):
    """Embedding response."""
    memory_id: str
    scene_embedding: list[float]
    composition_embedding: Optional[list[float]] = None
    text_embedding: Optional[list[float]] = None
    objects: list[ObjectData] = Field(default_factory=list)
    text_regions: list[dict] = Field(default_factory=list)
    processing_time_ms: int
    model: str
    cached: bool = False


# Global pipeline instance
_pipeline = None
_cache = None


def get_pipeline():
    """Get or initialize the embedding pipeline."""
    global _pipeline, _cache
    
    if _pipeline is None:
        from backtrack_vlm_embeddings import EmbeddingPipeline, EmbeddingConfig, EmbeddingCache
        
        config = EmbeddingConfig(
            siglip_model=settings.siglip_model,
            object_detector_model=settings.yolo_model,
            use_gpu=settings.use_gpu,
            use_fp16=settings.use_fp16,
            max_objects=settings.max_objects,
            object_confidence_threshold=settings.object_confidence,
        )
        
        # Initialize cache if enabled
        if settings.cache_enabled:
            _cache = EmbeddingCache(
                redis_url=settings.redis_url,
                ttl_seconds=settings.cache_ttl,
            )
        
        _pipeline = EmbeddingPipeline(config=config, cache=_cache)
        logger.info("Initialized EmbeddingPipeline", 
                   model=settings.siglip_model,
                   gpu=settings.use_gpu)
    
    return _pipeline


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    logger.info("Starting Embedding Service", version="0.1.0")
    
    # Warm up the model
    try:
        pipeline = get_pipeline()
        # Small test image to warm up
        from PIL import Image
        test_img = Image.new("RGB", (64, 64), color="white")
        pipeline.scene_encoder.encode_image(test_img)
        logger.info("Embedding models warmed up and ready")
    except Exception as e:
        logger.error("Failed to initialize models", error=str(e))
    
    yield
    logger.info("Shutting down Embedding Service")


app = FastAPI(
    title="Backtrack Embedding Service",
    description="VLM-native embedding generation using SigLIP 2, YOLO-World, and scene composition encoding",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "embedding-service"}


@app.get("/readiness")
async def readiness_check():
    """Readiness check - ensures models are loaded."""
    try:
        get_pipeline()
        return {"status": "ready", "models_loaded": True}
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Not ready: {e}")


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint."""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/embed", response_model=EmbeddingResponse)
async def generate_embedding(request: EmbeddingRequest):
    """
    Generate VLM embeddings for an image and/or text.
    
    Returns:
    - **scene_embedding**: 1152-dim SigLIP scene-level embedding
    - **composition_embedding**: 512-dim scene composition embedding
    - **objects**: Detected objects with individual embeddings
    - **text_regions**: OCR-detected text regions (if enabled)
    
    Cross-modal: scene_embedding works for both image and text queries.
    """
    start_time = time.time()
    
    try:
        pipeline = get_pipeline()
        
        # Process image
        if request.image_base64:
            image_bytes = base64.b64decode(request.image_base64)
            
            # Run pipeline in thread pool
            result = await asyncio.to_thread(
                pipeline.process,
                image_bytes,
                detect_objects=request.include_objects,
                detect_text=request.detect_text,
                compute_composition=request.include_scene,
            )
            
            # Update metrics
            processing_time = time.time() - start_time
            EMBEDDING_LATENCY.labels(model="siglip").observe(processing_time)
            EMBEDDINGS_GENERATED.labels(model="siglip", status="success").inc()
            OBJECTS_DETECTED.inc(len(result.objects))
            
            if result.cached:
                CACHE_HITS.inc()
            else:
                CACHE_MISSES.inc()
            
            return EmbeddingResponse(
                memory_id=result.id,
                scene_embedding=result.scene_embedding.tolist(),
                composition_embedding=(
                    result.composition_embedding.tolist()
                    if result.composition_embedding is not None else None
                ),
                objects=[
                    ObjectData(
                        label=obj.label,
                        confidence=obj.confidence,
                        bbox=obj.bbox,
                        embedding=obj.embedding.tolist() if obj.embedding is not None else [],
                        attributes=obj.attributes,
                    )
                    for obj in result.objects
                ],
                text_regions=[
                    {
                        "bbox": tr.bbox,
                        "text": tr.attributes.get("text_content", ""),
                        "confidence": tr.confidence,
                    }
                    for tr in result.text_regions
                ],
                processing_time_ms=result.processing_time_ms,
                model="siglip-so400m",
                cached=result.cached,
            )
        
        # Text-only embedding
        elif request.text:
            text_embedding = await asyncio.to_thread(
                pipeline.embed_text,
                request.text,
            )
            
            processing_time = int((time.time() - start_time) * 1000)
            EMBEDDINGS_GENERATED.labels(model="siglip-text", status="success").inc()
            
            return EmbeddingResponse(
                memory_id="",
                scene_embedding=text_embedding.tolist(),
                processing_time_ms=processing_time,
                model="siglip-so400m",
            )
        
        else:
            raise HTTPException(
                status_code=400,
                detail="Either image_base64 or text must be provided"
            )
    
    except Exception as e:
        EMBEDDINGS_GENERATED.labels(model="siglip", status="error").inc()
        logger.error("Embedding generation failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/embed/batch")
async def generate_batch_embeddings(
    images: list[str],  # Base64 encoded images
    detect_objects: bool = True,
):
    """
    Batch embedding generation for multiple images.
    
    More efficient than individual calls.
    """
    start_time = time.time()
    
    try:
        pipeline = get_pipeline()
        
        # Decode all images
        image_bytes_list = [base64.b64decode(img) for img in images]
        
        # Process batch
        results = await asyncio.to_thread(
            pipeline.process_batch,
            image_bytes_list,
            detect_objects=detect_objects,
        )
        
        processing_time = int((time.time() - start_time) * 1000)
        
        return {
            "results": [
                {
                    "memory_id": r.id,
                    "scene_embedding": r.scene_embedding.tolist(),
                    "object_count": len(r.objects),
                }
                for r in results
            ],
            "count": len(results),
            "processing_time_ms": processing_time,
        }
    
    except Exception as e:
        EMBEDDINGS_GENERATED.labels(model="siglip", status="error").inc()
        logger.error("Batch embedding failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/embed/file")
async def generate_embedding_from_file(
    file: UploadFile = File(...),
    include_objects: bool = Form(True),
    include_scene: bool = Form(True),
    detect_text: bool = Form(False),
):
    """
    Generate embeddings from an uploaded image file.
    """
    try:
        contents = await file.read()
        
        pipeline = get_pipeline()
        result = await asyncio.to_thread(
            pipeline.process,
            contents,
            detect_objects=include_objects,
            detect_text=detect_text,
            compute_composition=include_scene,
        )
        
        EMBEDDINGS_GENERATED.labels(model="siglip", status="success").inc()
        
        return {
            "memory_id": result.id,
            "scene_embedding": result.scene_embedding.tolist(),
            "object_count": len(result.objects),
            "processing_time_ms": result.processing_time_ms,
            "cached": result.cached,
        }
    
    except Exception as e:
        EMBEDDINGS_GENERATED.labels(model="siglip", status="error").inc()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/similarity")
async def compute_similarity(
    embedding1: list[float],
    embedding2: list[float],
):
    """Compute cosine similarity between two embeddings."""
    import numpy as np
    
    e1 = np.array(embedding1)
    e2 = np.array(embedding2)
    
    similarity = float(np.dot(e1, e2) / (np.linalg.norm(e1) * np.linalg.norm(e2)))
    
    return {"similarity": similarity}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
