"""
Backtrack Embedding Service

GPU-accelerated VLM embedding generation.
"""

import asyncio
import time
from contextlib import asynccontextmanager
from typing import Optional

import structlog
from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from starlette.responses import Response

# Metrics
EMBEDDINGS_GENERATED = Counter(
    "embeddings_generated_total",
    "Total embeddings generated",
    ["model", "status"]
)
EMBEDDING_LATENCY = Histogram(
    "embedding_latency_seconds",
    "Embedding generation latency",
    ["model"]
)

logger = structlog.get_logger()


class EmbeddingRequest(BaseModel):
    """Request for embedding generation."""
    image_base64: Optional[str] = None
    text: Optional[str] = None
    include_objects: bool = True
    include_scene: bool = True


class EmbeddingResponse(BaseModel):
    """Embedding response."""
    memory_id: str
    scene_embedding: list[float]
    composition_embedding: Optional[list[float]] = None
    text_embedding: Optional[list[float]] = None
    object_embeddings: Optional[list[dict]] = None
    processing_time_ms: int
    model: str


# Global embedder instance
_embedder = None


def get_embedder():
    """Get or initialize the embedder."""
    global _embedder
    if _embedder is None:
        from backtrack_vlm_embeddings import MultimodalEmbedder
        _embedder = MultimodalEmbedder()
        logger.info("Initialized MultimodalEmbedder")
    return _embedder


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    logger.info("Starting Embedding Service")
    # Warm up the model
    get_embedder()
    logger.info("Embedding models loaded and ready")
    yield
    logger.info("Shutting down Embedding Service")


app = FastAPI(
    title="Backtrack Embedding Service",
    description="VLM-native embedding generation for visual memories",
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
        get_embedder()
        return {"status": "ready"}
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
        - scene_embedding: 1152-dim SigLIP embedding
        - composition_embedding: 512-dim custom scene embedding
        - text_embedding: 1152-dim text embedding (if text provided)
        - object_embeddings: Per-object embeddings with bounding boxes
    """
    start_time = time.time()
    
    try:
        embedder = get_embedder()
        
        # Process image if provided
        if request.image_base64:
            import base64
            from io import BytesIO
            from PIL import Image
            
            image_bytes = base64.b64decode(request.image_base64)
            image = Image.open(BytesIO(image_bytes))
            
            # Generate embeddings
            result = await asyncio.to_thread(
                embedder.embed_image,
                image,
                detect_objects=request.include_objects,
                include_scene=request.include_scene,
            )
            
            processing_time = int((time.time() - start_time) * 1000)
            EMBEDDING_LATENCY.labels(model="siglip").observe(time.time() - start_time)
            EMBEDDINGS_GENERATED.labels(model="siglip", status="success").inc()
            
            return EmbeddingResponse(
                memory_id=result.id,
                scene_embedding=result.scene_embedding.tolist(),
                composition_embedding=(
                    result.composition_embedding.tolist()
                    if result.composition_embedding is not None else None
                ),
                object_embeddings=[
                    {
                        "label": obj.label,
                        "bbox": obj.bbox,
                        "embedding": obj.embedding.tolist(),
                        "confidence": obj.confidence,
                    }
                    for obj in result.object_embeddings
                ] if result.object_embeddings else None,
                processing_time_ms=processing_time,
                model="siglip-so400m",
            )
        
        # Text-only embedding
        elif request.text:
            text_embedding = await asyncio.to_thread(
                embedder.embed_text,
                request.text,
            )
            
            processing_time = int((time.time() - start_time) * 1000)
            
            return EmbeddingResponse(
                memory_id="",
                scene_embedding=[],
                text_embedding=text_embedding.tolist(),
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


@app.post("/embed/file")
async def generate_embedding_from_file(
    file: UploadFile = File(...),
    include_objects: bool = Form(True),
    include_scene: bool = Form(True),
):
    """
    Generate embeddings from an uploaded image file.
    """
    start_time = time.time()
    
    try:
        from PIL import Image
        from io import BytesIO
        
        contents = await file.read()
        image = Image.open(BytesIO(contents))
        
        embedder = get_embedder()
        result = await asyncio.to_thread(
            embedder.embed_image,
            image,
            detect_objects=include_objects,
            include_scene=include_scene,
        )
        
        processing_time = int((time.time() - start_time) * 1000)
        EMBEDDINGS_GENERATED.labels(model="siglip", status="success").inc()
        
        return {
            "memory_id": result.id,
            "scene_embedding": result.scene_embedding.tolist(),
            "object_count": len(result.object_embeddings) if result.object_embeddings else 0,
            "processing_time_ms": processing_time,
        }
    
    except Exception as e:
        EMBEDDINGS_GENERATED.labels(model="siglip", status="error").inc()
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
