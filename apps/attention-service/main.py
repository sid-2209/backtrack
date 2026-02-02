"""
Backtrack Attention Service

Captures, processes, and stores VLM attention heatmaps.
Supports GPT-4V, Claude 3, Gemini Pro Vision attention patterns.
"""

import asyncio
import base64
import hashlib
import time
from contextlib import asynccontextmanager
from datetime import datetime
from io import BytesIO
from typing import Optional
from uuid import UUID, uuid4

import httpx
import numpy as np
import structlog
from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from starlette.responses import Response
from PIL import Image
from minio import Minio

logger = structlog.get_logger()


# Metrics
ATTENTION_PROCESSED = Counter(
    "attention_maps_processed_total",
    "Total attention maps processed",
    ["model", "status"]
)
ATTENTION_LATENCY = Histogram(
    "attention_processing_seconds",
    "Attention processing latency",
    ["model"],
    buckets=[0.1, 0.25, 0.5, 1.0, 2.5, 5.0]
)
SALIENCY_REGIONS = Counter(
    "saliency_regions_extracted_total",
    "Total saliency regions extracted",
)


class Settings(BaseSettings):
    """Attention service settings."""
    
    # MinIO
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "backtrack"
    minio_secret_key: str = "backtrack_dev"
    minio_secure: bool = False
    minio_bucket: str = "backtrack-attention"
    
    # Database
    database_url: str = "postgresql+asyncpg://backtrack:backtrack_dev@localhost:5433/backtrack"
    
    # Processing
    saliency_top_k: int = 5
    attention_embedding_dim: int = 256
    heatmap_resolution: int = 384
    
    # Redis for caching
    redis_url: str = "redis://localhost:6379/1"
    
    class Config:
        env_prefix = "ATTENTION_"


settings = Settings()


# Request/Response models
class AttentionCaptureRequest(BaseModel):
    """Request to capture VLM attention."""
    memory_id: str
    model: str = Field(..., description="VLM model (gpt-4o, claude-3-opus, gemini-pro-vision)")
    attention_data: str = Field(..., description="Base64 encoded attention weights or heatmap")
    image_base64: Optional[str] = Field(None, description="Original image for overlay")
    task_context: Optional[str] = Field(None, description="Task description for context")
    layer_weights: Optional[list[float]] = Field(None, description="Per-layer attention weights")


class SaliencyRegion(BaseModel):
    """A detected saliency region."""
    x: float
    y: float
    width: float
    height: float
    score: float
    label: Optional[str] = None


class AttentionResponse(BaseModel):
    """Response after attention processing."""
    attention_id: str
    memory_id: str
    model: str
    heatmap_url: str
    attention_embedding: list[float]
    saliency_regions: list[SaliencyRegion]
    processing_time_ms: int


class AttentionQueryRequest(BaseModel):
    """Query for similar attention patterns."""
    attention_embedding: list[float]
    top_k: int = Field(default=10, ge=1, le=100)
    model_filter: Optional[str] = None


class AttentionQueryResult(BaseModel):
    """Single attention query result."""
    attention_id: str
    memory_id: str
    model: str
    similarity: float
    heatmap_url: str
    saliency_regions: list[SaliencyRegion]


class AttentionQueryResponse(BaseModel):
    """Response for attention pattern query."""
    results: list[AttentionQueryResult]
    query_time_ms: int


# Global clients
_minio_client: Optional[Minio] = None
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
        if not _minio_client.bucket_exists(settings.minio_bucket):
            _minio_client.make_bucket(settings.minio_bucket)
        logger.info("Connected to MinIO", endpoint=settings.minio_endpoint)
    return _minio_client


async def get_database():
    """Get database connection."""
    global _database
    if _database is None:
        from backtrack_storage import Database, DatabaseSettings
        db_settings = DatabaseSettings(database_url=settings.database_url)
        _database = Database(db_settings)
        await _database.connect()
    return _database


class AttentionProcessor:
    """
    Processes VLM attention patterns.
    
    Supports:
    - Raw attention weights (transformer layers)
    - Pre-computed heatmaps
    - Gradient-based saliency maps
    """
    
    def __init__(self):
        self.embedding_dim = settings.attention_embedding_dim
        self.heatmap_resolution = settings.heatmap_resolution
        self.top_k = settings.saliency_top_k
    
    def process_attention(
        self,
        attention_data: bytes,
        model: str,
        original_image: Optional[Image.Image] = None,
    ) -> tuple[Image.Image, np.ndarray, list[SaliencyRegion]]:
        """
        Process attention data into heatmap, embedding, and saliency regions.
        
        Args:
            attention_data: Raw attention weights or heatmap image
            model: VLM model identifier
            original_image: Optional original image for overlay
            
        Returns:
            (heatmap_image, attention_embedding, saliency_regions)
        """
        # Try to decode as image first (pre-computed heatmap)
        try:
            heatmap = Image.open(BytesIO(attention_data))
            attention_matrix = np.array(heatmap.convert("L"))
        except Exception:
            # Assume it's raw attention weights
            attention_matrix = self._decode_attention_weights(attention_data, model)
        
        # Normalize to heatmap resolution
        attention_matrix = self._resize_attention(
            attention_matrix, 
            self.heatmap_resolution
        )
        
        # Generate heatmap visualization
        heatmap = self._create_heatmap(attention_matrix, original_image)
        
        # Generate compressed embedding
        embedding = self._compute_embedding(attention_matrix)
        
        # Extract saliency regions
        saliency_regions = self._extract_saliency_regions(attention_matrix)
        
        return heatmap, embedding, saliency_regions
    
    def _decode_attention_weights(
        self, 
        data: bytes, 
        model: str
    ) -> np.ndarray:
        """Decode raw attention weights based on model format."""
        # Try numpy format
        try:
            attention = np.load(BytesIO(data))
            if isinstance(attention, np.lib.npyio.NpzFile):
                # Handle multiple layers
                keys = list(attention.keys())
                if "attention" in keys:
                    attention = attention["attention"]
                else:
                    # Average across layers
                    attention = np.mean([attention[k] for k in keys], axis=0)
            return attention
        except Exception:
            pass
        
        # Try JSON format (list of lists)
        try:
            import json
            attention_list = json.loads(data.decode())
            return np.array(attention_list)
        except Exception:
            pass
        
        # Fallback: treat as grayscale image bytes
        return np.frombuffer(data, dtype=np.float32).reshape(-1, -1)
    
    def _resize_attention(
        self, 
        attention: np.ndarray, 
        target_size: int
    ) -> np.ndarray:
        """Resize attention matrix to target resolution."""
        from PIL import Image as PILImage
        
        # Normalize to 0-255
        attention = attention.astype(np.float32)
        attention = (attention - attention.min()) / (attention.max() - attention.min() + 1e-8)
        attention = (attention * 255).astype(np.uint8)
        
        # Resize
        img = PILImage.fromarray(attention)
        img = img.resize((target_size, target_size), PILImage.Resampling.BILINEAR)
        
        return np.array(img).astype(np.float32) / 255.0
    
    def _create_heatmap(
        self, 
        attention: np.ndarray,
        original_image: Optional[Image.Image] = None,
    ) -> Image.Image:
        """Create colored heatmap visualization."""
        import colorsys
        
        # Create colormap (blue -> red)
        height, width = attention.shape
        heatmap = np.zeros((height, width, 3), dtype=np.uint8)
        
        for y in range(height):
            for x in range(width):
                value = attention[y, x]
                # Blue (0.67) to Red (0.0) in HSV
                hue = 0.67 * (1 - value)
                r, g, b = colorsys.hsv_to_rgb(hue, 1.0, 1.0)
                heatmap[y, x] = [int(r * 255), int(g * 255), int(b * 255)]
        
        heatmap_img = Image.fromarray(heatmap)
        
        # Overlay on original image if provided
        if original_image is not None:
            original = original_image.resize(
                (width, height), 
                Image.Resampling.LANCZOS
            ).convert("RGBA")
            heatmap_rgba = heatmap_img.convert("RGBA")
            
            # Blend with alpha
            blended = Image.blend(original, heatmap_rgba, alpha=0.5)
            return blended.convert("RGB")
        
        return heatmap_img
    
    def _compute_embedding(self, attention: np.ndarray) -> np.ndarray:
        """
        Compute compact embedding from attention pattern.
        Uses spatial pyramid pooling for position-aware compression.
        """
        embeddings = []
        
        # Multi-scale pooling (1x1, 2x2, 4x4, 8x8)
        for pool_size in [1, 2, 4, 8]:
            h, w = attention.shape
            pool_h, pool_w = h // pool_size, w // pool_size
            
            for i in range(pool_size):
                for j in range(pool_size):
                    region = attention[
                        i * pool_h:(i + 1) * pool_h,
                        j * pool_w:(j + 1) * pool_w
                    ]
                    # Stats for each region
                    embeddings.extend([
                        region.mean(),
                        region.std(),
                        region.max(),
                    ])
        
        embedding = np.array(embeddings)
        
        # Pad or truncate to target dim
        if len(embedding) < self.embedding_dim:
            embedding = np.pad(embedding, (0, self.embedding_dim - len(embedding)))
        else:
            embedding = embedding[:self.embedding_dim]
        
        # L2 normalize
        embedding = embedding / (np.linalg.norm(embedding) + 1e-8)
        
        return embedding.astype(np.float32)
    
    def _extract_saliency_regions(
        self, 
        attention: np.ndarray
    ) -> list[SaliencyRegion]:
        """Extract top-K salient regions using connected components."""
        from scipy import ndimage
        
        # Threshold to binary
        threshold = np.percentile(attention, 90)
        binary = attention > threshold
        
        # Label connected components
        labeled, num_features = ndimage.label(binary)
        
        regions = []
        for i in range(1, num_features + 1):
            mask = labeled == i
            ys, xs = np.where(mask)
            
            if len(xs) == 0:
                continue
            
            x_min, x_max = xs.min(), xs.max()
            y_min, y_max = ys.min(), ys.max()
            
            # Compute score as mean attention in region
            score = float(attention[mask].mean())
            
            regions.append(SaliencyRegion(
                x=float(x_min) / attention.shape[1],
                y=float(y_min) / attention.shape[0],
                width=float(x_max - x_min + 1) / attention.shape[1],
                height=float(y_max - y_min + 1) / attention.shape[0],
                score=score,
            ))
        
        # Sort by score and take top-K
        regions.sort(key=lambda r: r.score, reverse=True)
        return regions[:self.top_k]


# Global processor
_processor: Optional[AttentionProcessor] = None


def get_processor() -> AttentionProcessor:
    """Get attention processor."""
    global _processor
    if _processor is None:
        _processor = AttentionProcessor()
    return _processor


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan."""
    logger.info("Starting Attention Service", version="0.1.0")
    get_minio()
    get_processor()
    yield
    logger.info("Shutting down Attention Service")


app = FastAPI(
    title="Backtrack Attention Service",
    description="VLM Attention Heatmap Processing",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health")
async def health():
    """Health check."""
    return {"status": "healthy", "service": "attention-service"}


@app.get("/metrics")
async def metrics():
    """Prometheus metrics."""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/v1/attention/capture", response_model=AttentionResponse)
async def capture_attention(request: AttentionCaptureRequest):
    """
    Capture and process VLM attention pattern.
    
    Accepts attention data from various VLM providers and processes it into:
    - Normalized heatmap visualization
    - Compact attention embedding for similarity search
    - Extracted saliency regions with bounding boxes
    """
    start_time = time.time()
    attention_id = str(uuid4())
    
    try:
        processor = get_processor()
        minio = get_minio()
        
        # Decode attention data
        attention_data = base64.b64decode(request.attention_data)
        
        # Decode original image if provided
        original_image = None
        if request.image_base64:
            image_data = base64.b64decode(request.image_base64)
            original_image = Image.open(BytesIO(image_data))
        
        # Process attention
        heatmap, embedding, saliency_regions = processor.process_attention(
            attention_data,
            request.model,
            original_image,
        )
        
        # Save heatmap to MinIO
        heatmap_buffer = BytesIO()
        heatmap.save(heatmap_buffer, format="PNG")
        heatmap_buffer.seek(0)
        
        heatmap_key = f"heatmaps/{request.memory_id}/{attention_id}.png"
        minio.put_object(
            settings.minio_bucket,
            heatmap_key,
            heatmap_buffer,
            length=heatmap_buffer.getbuffer().nbytes,
            content_type="image/png",
        )
        
        heatmap_url = f"s3://{settings.minio_bucket}/{heatmap_key}"
        
        # Store in database
        db = await get_database()
        async with db.session() as session:
            from backtrack_storage.models import AttentionMap
            
            attention_map = AttentionMap(
                id=UUID(attention_id),
                memory_id=UUID(request.memory_id),
                vlm_model=request.model,
                heatmap_url=heatmap_url,
                attention_embedding=embedding.tolist(),
                saliency_regions={
                    "regions": [r.model_dump() for r in saliency_regions]
                },
                task_context=request.task_context,
            )
            session.add(attention_map)
            await session.commit()
        
        processing_time_ms = int((time.time() - start_time) * 1000)
        
        ATTENTION_PROCESSED.labels(model=request.model, status="success").inc()
        ATTENTION_LATENCY.labels(model=request.model).observe(processing_time_ms / 1000)
        SALIENCY_REGIONS.inc(len(saliency_regions))
        
        logger.info(
            "Attention captured",
            attention_id=attention_id,
            memory_id=request.memory_id,
            model=request.model,
            saliency_count=len(saliency_regions),
            processing_time_ms=processing_time_ms,
        )
        
        return AttentionResponse(
            attention_id=attention_id,
            memory_id=request.memory_id,
            model=request.model,
            heatmap_url=heatmap_url,
            attention_embedding=embedding.tolist(),
            saliency_regions=saliency_regions,
            processing_time_ms=processing_time_ms,
        )
        
    except Exception as e:
        ATTENTION_PROCESSED.labels(model=request.model, status="error").inc()
        logger.error("Attention capture failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/v1/attention/query", response_model=AttentionQueryResponse)
async def query_attention(request: AttentionQueryRequest):
    """
    Find memories with similar attention patterns.
    
    Uses attention embeddings for similarity search.
    """
    start_time = time.time()
    
    try:
        db = await get_database()
        async with db.session() as session:
            from sqlalchemy import text
            
            # Vector similarity search using pgvector
            query_embedding = request.attention_embedding
            
            sql = text("""
                SELECT 
                    id,
                    memory_id,
                    vlm_model,
                    heatmap_url,
                    saliency_regions,
                    1 - (attention_embedding <=> :embedding::vector) as similarity
                FROM attention_maps
                WHERE (:model_filter IS NULL OR vlm_model = :model_filter)
                ORDER BY attention_embedding <=> :embedding::vector
                LIMIT :limit
            """)
            
            result = await session.execute(
                sql,
                {
                    "embedding": query_embedding,
                    "model_filter": request.model_filter,
                    "limit": request.top_k,
                }
            )
            
            rows = result.fetchall()
            
            results = []
            for row in rows:
                regions = row.saliency_regions.get("regions", []) if row.saliency_regions else []
                results.append(AttentionQueryResult(
                    attention_id=str(row.id),
                    memory_id=str(row.memory_id),
                    model=row.vlm_model,
                    similarity=float(row.similarity),
                    heatmap_url=row.heatmap_url,
                    saliency_regions=[SaliencyRegion(**r) for r in regions],
                ))
        
        query_time_ms = int((time.time() - start_time) * 1000)
        
        return AttentionQueryResponse(
            results=results,
            query_time_ms=query_time_ms,
        )
        
    except Exception as e:
        logger.error("Attention query failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/v1/attention/{attention_id}")
async def get_attention(attention_id: str):
    """Get attention map by ID."""
    try:
        db = await get_database()
        async with db.session() as session:
            from sqlalchemy import select
            from backtrack_storage.models import AttentionMap
            
            stmt = select(AttentionMap).where(AttentionMap.id == UUID(attention_id))
            result = await session.execute(stmt)
            attention = result.scalar_one_or_none()
            
            if not attention:
                raise HTTPException(status_code=404, detail="Attention map not found")
            
            regions = attention.saliency_regions.get("regions", []) if attention.saliency_regions else []
            
            return {
                "attention_id": str(attention.id),
                "memory_id": str(attention.memory_id),
                "model": attention.vlm_model,
                "heatmap_url": attention.heatmap_url,
                "saliency_regions": regions,
                "task_context": attention.task_context,
                "created_at": attention.created_at.isoformat(),
            }
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Get attention failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/v1/attention/memory/{memory_id}")
async def get_attention_by_memory(memory_id: str):
    """Get all attention maps for a memory."""
    try:
        db = await get_database()
        async with db.session() as session:
            from sqlalchemy import select
            from backtrack_storage.models import AttentionMap
            
            stmt = select(AttentionMap).where(
                AttentionMap.memory_id == UUID(memory_id)
            ).order_by(AttentionMap.created_at.desc())
            
            result = await session.execute(stmt)
            attentions = result.scalars().all()
            
            return {
                "memory_id": memory_id,
                "attention_maps": [
                    {
                        "attention_id": str(a.id),
                        "model": a.vlm_model,
                        "heatmap_url": a.heatmap_url,
                        "saliency_regions": a.saliency_regions.get("regions", []) if a.saliency_regions else [],
                        "task_context": a.task_context,
                        "created_at": a.created_at.isoformat(),
                    }
                    for a in attentions
                ],
            }
            
    except Exception as e:
        logger.error("Get attention by memory failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8005)
