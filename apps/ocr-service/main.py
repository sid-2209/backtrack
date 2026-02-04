"""
Backtrack OCR Service

High-accuracy OCR with precise bounding box extraction.
Supports EasyOCR (default) or PaddleOCR backends.

Architecture:
    User Request → OCR Service (precise coords) → Frontend (draw boxes)
                 ↘ VLM Service (semantic context) ↗

Why dedicated OCR instead of VLM:
- VLMs understand semantics but cannot provide precise pixel coordinates
- OCR provides pixel-accurate bounding boxes for text localization
- Much faster (200-500ms vs 2-4s for VLM)
"""

import asyncio
import base64
import io
import os
import time
from abc import ABC, abstractmethod
from contextlib import asynccontextmanager
from typing import Optional

import numpy as np
import structlog
from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from starlette.responses import Response

logger = structlog.get_logger()


# =============================================================================
# Metrics
# =============================================================================

OCR_REQUESTS = Counter(
    "ocr_requests_total",
    "Total OCR requests",
    ["status", "backend"]
)

OCR_LATENCY = Histogram(
    "ocr_latency_seconds",
    "OCR processing latency",
    ["backend"],
    buckets=[0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0]
)

TEXT_DETECTIONS = Counter(
    "ocr_text_detections_total",
    "Total text regions detected"
)


# =============================================================================
# Settings
# =============================================================================

class Settings(BaseSettings):
    """OCR service configuration."""
    
    # Server
    host: str = "0.0.0.0"
    port: int = 8010
    
    # OCR Backend: "easyocr" or "paddleocr"
    backend: str = "easyocr"
    
    # Languages to support
    languages: str = "en"  # Comma-separated: "en,ch_sim"
    
    # Use GPU if available
    use_gpu: bool = False
    
    # Model storage
    model_dir: str = "./ocr_models"
    
    # Detection settings
    min_confidence: float = 0.3
    
    class Config:
        env_prefix = "OCR_"


settings = Settings()


# =============================================================================
# Models
# =============================================================================

class BoundingBox(BaseModel):
    """Precise bounding box for detected text."""
    x1: int = Field(..., description="Left x coordinate")
    y1: int = Field(..., description="Top y coordinate")
    x2: int = Field(..., description="Right x coordinate")
    y2: int = Field(..., description="Bottom y coordinate")
    points: list[list[int]] = Field(
        default_factory=list,
        description="Full polygon points [[x1,y1], [x2,y2], [x3,y3], [x4,y4]]"
    )


class TextDetection(BaseModel):
    """A single detected text region."""
    text: str = Field(..., description="Detected text content")
    confidence: float = Field(..., ge=0, le=1, description="Detection confidence")
    bbox: BoundingBox = Field(..., description="Bounding box coordinates")
    word_count: int = Field(default=1)
    is_multiline: bool = Field(default=False)


class OCRRequest(BaseModel):
    """OCR extraction request."""
    image_base64: str = Field(..., description="Base64 encoded image data")
    languages: Optional[list[str]] = Field(default=None, description="Languages to detect")
    filter_keywords: Optional[list[str]] = Field(default=None, description="Only return matching keywords")
    min_confidence: float = Field(default=0.3, ge=0, le=1)
    paragraph_mode: bool = Field(default=False)


class OCRResponse(BaseModel):
    """OCR extraction response."""
    success: bool
    detections: list[TextDetection] = Field(default_factory=list)
    filtered_detections: list[TextDetection] = Field(default_factory=list)
    image_width: int
    image_height: int
    processing_time_ms: int
    total_detections: int
    backend: str
    error: Optional[str] = None


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    ocr_ready: bool
    backend: str
    gpu_available: bool
    languages_loaded: list[str]


# =============================================================================
# OCR Backend Interface
# =============================================================================

class OCRBackend(ABC):
    """Abstract base class for OCR backends."""
    
    @abstractmethod
    async def initialize(self, languages: list[str], use_gpu: bool, model_dir: str) -> None:
        """Initialize the OCR engine."""
        pass
    
    @abstractmethod
    async def extract_text(
        self,
        image: Image.Image,
        min_confidence: float = 0.3,
        paragraph_mode: bool = False
    ) -> list[TextDetection]:
        """Extract text with bounding boxes from image."""
        pass
    
    @abstractmethod
    def get_name(self) -> str:
        """Get backend name."""
        pass
    
    @abstractmethod
    def is_ready(self) -> bool:
        """Check if backend is ready."""
        pass
    
    @abstractmethod
    def get_languages(self) -> list[str]:
        """Get loaded languages."""
        pass


# =============================================================================
# EasyOCR Backend
# =============================================================================

class EasyOCRBackend(OCRBackend):
    """EasyOCR-based text detection."""
    
    def __init__(self):
        self.reader = None
        self.languages: list[str] = []
        self._ready = False
    
    async def initialize(self, languages: list[str], use_gpu: bool, model_dir: str) -> None:
        """Initialize EasyOCR reader."""
        import easyocr
        
        logger.info("Initializing EasyOCR", languages=languages, gpu=use_gpu)
        
        # Run in thread pool (blocking operation)
        loop = asyncio.get_event_loop()
        self.reader = await loop.run_in_executor(
            None,
            lambda: easyocr.Reader(
                languages,
                gpu=use_gpu,
                model_storage_directory=model_dir,
                verbose=False
            )
        )
        
        self.languages = languages
        self._ready = True
        logger.info("EasyOCR initialized", languages=languages)
    
    async def extract_text(
        self,
        image: Image.Image,
        min_confidence: float = 0.3,
        paragraph_mode: bool = False
    ) -> list[TextDetection]:
        """Extract text using EasyOCR."""
        if not self._ready or self.reader is None:
            raise RuntimeError("EasyOCR not initialized")
        
        img_array = np.array(image)
        width, height = image.size
        
        # Run OCR in thread pool
        loop = asyncio.get_event_loop()
        results = await loop.run_in_executor(
            None,
            lambda: self.reader.readtext(img_array, paragraph=paragraph_mode)
        )
        
        detections: list[TextDetection] = []
        
        for bbox_points, text, confidence in results:
            if confidence < min_confidence:
                continue
            
            # Convert polygon to axis-aligned bbox
            points = [[int(p[0]), int(p[1])] for p in bbox_points]
            x_coords = [p[0] for p in points]
            y_coords = [p[1] for p in points]
            
            bbox = BoundingBox(
                x1=max(0, min(x_coords)),
                y1=max(0, min(y_coords)),
                x2=min(width, max(x_coords)),
                y2=min(height, max(y_coords)),
                points=points
            )
            
            detections.append(TextDetection(
                text=text.strip(),
                confidence=round(confidence, 4),
                bbox=bbox,
                word_count=len(text.split()),
                is_multiline="\n" in text
            ))
        
        # Sort top-to-bottom, left-to-right
        detections.sort(key=lambda d: (d.bbox.y1, d.bbox.x1))
        return detections
    
    def get_name(self) -> str:
        return "easyocr"
    
    def is_ready(self) -> bool:
        return self._ready
    
    def get_languages(self) -> list[str]:
        return self.languages


# =============================================================================
# PaddleOCR Backend
# =============================================================================

class PaddleOCRBackend(OCRBackend):
    """PaddleOCR-based text detection (excellent for CJK)."""
    
    def __init__(self):
        self.ocr = None
        self.languages: list[str] = []
        self._ready = False
    
    async def initialize(self, languages: list[str], use_gpu: bool, model_dir: str) -> None:
        """Initialize PaddleOCR."""
        from paddleocr import PaddleOCR
        
        # PaddleOCR uses different language codes
        lang_map = {
            "en": "en",
            "ch": "ch",
            "ch_sim": "ch",
            "chinese": "ch",
            "ja": "japan",
            "japanese": "japan",
            "ko": "korean",
            "korean": "korean",
        }
        
        # Use first language for PaddleOCR (it handles multi-language differently)
        primary_lang = lang_map.get(languages[0], "en")
        
        logger.info("Initializing PaddleOCR", language=primary_lang, gpu=use_gpu)
        
        loop = asyncio.get_event_loop()
        self.ocr = await loop.run_in_executor(
            None,
            lambda: PaddleOCR(
                use_angle_cls=True,
                lang=primary_lang,
                use_gpu=use_gpu,
                show_log=False
            )
        )
        
        self.languages = languages
        self._ready = True
        logger.info("PaddleOCR initialized", language=primary_lang)
    
    async def extract_text(
        self,
        image: Image.Image,
        min_confidence: float = 0.3,
        paragraph_mode: bool = False
    ) -> list[TextDetection]:
        """Extract text using PaddleOCR."""
        if not self._ready or self.ocr is None:
            raise RuntimeError("PaddleOCR not initialized")
        
        img_array = np.array(image)
        width, height = image.size
        
        loop = asyncio.get_event_loop()
        results = await loop.run_in_executor(
            None,
            lambda: self.ocr.ocr(img_array, cls=True)
        )
        
        detections: list[TextDetection] = []
        
        # PaddleOCR returns [[line1, line2, ...]] where each line is [bbox, (text, conf)]
        if results and results[0]:
            for line in results[0]:
                bbox_points, (text, confidence) = line
                
                if confidence < min_confidence:
                    continue
                
                # Convert polygon to axis-aligned bbox
                points = [[int(p[0]), int(p[1])] for p in bbox_points]
                x_coords = [p[0] for p in points]
                y_coords = [p[1] for p in points]
                
                bbox = BoundingBox(
                    x1=max(0, min(x_coords)),
                    y1=max(0, min(y_coords)),
                    x2=min(width, max(x_coords)),
                    y2=min(height, max(y_coords)),
                    points=points
                )
                
                detections.append(TextDetection(
                    text=text.strip(),
                    confidence=round(confidence, 4),
                    bbox=bbox,
                    word_count=len(text.split()),
                    is_multiline="\n" in text
                ))
        
        detections.sort(key=lambda d: (d.bbox.y1, d.bbox.x1))
        return detections
    
    def get_name(self) -> str:
        return "paddleocr"
    
    def is_ready(self) -> bool:
        return self._ready
    
    def get_languages(self) -> list[str]:
        return self.languages


# =============================================================================
# OCR Engine (manages backend)
# =============================================================================

class OCREngine:
    """OCR engine that manages the selected backend."""
    
    _instance: Optional["OCREngine"] = None
    _lock = asyncio.Lock()
    
    def __init__(self):
        self.backend: Optional[OCRBackend] = None
    
    @classmethod
    async def get_instance(cls) -> "OCREngine":
        """Get singleton instance."""
        if cls._instance is None:
            async with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
                    await cls._instance.initialize()
        return cls._instance
    
    async def initialize(self):
        """Initialize the selected backend."""
        languages = [l.strip() for l in settings.languages.split(",")]
        
        # Create model directory
        os.makedirs(settings.model_dir, exist_ok=True)
        
        # Try to initialize the selected backend
        if settings.backend == "paddleocr":
            try:
                self.backend = PaddleOCRBackend()
                await self.backend.initialize(languages, settings.use_gpu, settings.model_dir)
                logger.info("Using PaddleOCR backend")
                return
            except ImportError:
                logger.warning("PaddleOCR not installed, falling back to EasyOCR")
        
        # Default to EasyOCR
        try:
            self.backend = EasyOCRBackend()
            await self.backend.initialize(languages, settings.use_gpu, settings.model_dir)
            logger.info("Using EasyOCR backend")
        except ImportError as e:
            logger.error("No OCR backend available", error=str(e))
            raise RuntimeError(
                "No OCR backend installed. Install with:\n"
                "  pip install easyocr    # For EasyOCR\n"
                "  pip install paddlepaddle paddleocr    # For PaddleOCR"
            )
    
    async def extract_text(
        self,
        image: Image.Image,
        min_confidence: float = 0.3,
        paragraph_mode: bool = False
    ) -> tuple[list[TextDetection], int, int]:
        """Extract text from image."""
        if self.backend is None:
            raise RuntimeError("OCR engine not initialized")
        
        width, height = image.size
        detections = await self.backend.extract_text(image, min_confidence, paragraph_mode)
        return detections, width, height
    
    def filter_by_keywords(
        self,
        detections: list[TextDetection],
        keywords: list[str]
    ) -> list[TextDetection]:
        """Filter detections to only those matching keywords."""
        if not keywords:
            return detections
        
        normalized_keywords = [k.lower().strip() for k in keywords if k.strip()]
        filtered: list[TextDetection] = []
        
        for detection in detections:
            text_lower = detection.text.lower()
            
            for keyword in normalized_keywords:
                if self._matches_keyword(text_lower, keyword):
                    filtered.append(detection)
                    break
        
        return filtered
    
    def _matches_keyword(self, text: str, keyword: str) -> bool:
        """Check if text matches keyword using fuzzy matching."""
        # Exact match
        if text == keyword:
            return True
        
        # Keyword in text
        if keyword in text:
            return True
        
        # Text in keyword (partial OCR)
        if len(text) > 2 and text in keyword:
            return True
        
        # Word boundary match
        for word in text.split():
            clean_word = word.strip(".,!?;:'\"()[]{}").lower()
            if clean_word == keyword:
                return True
        
        return False


# =============================================================================
# Application
# =============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    logger.info("Starting OCR service", backend=settings.backend)
    
    try:
        engine = await OCREngine.get_instance()
        if engine.backend:
            logger.info(
                "OCR service ready",
                backend=engine.backend.get_name(),
                languages=engine.backend.get_languages()
            )
    except Exception as e:
        logger.error("Failed to initialize OCR", error=str(e))
        raise
    
    yield
    
    logger.info("Shutting down OCR service")


app = FastAPI(
    title="Backtrack OCR Service",
    description="High-accuracy OCR with precise bounding boxes (EasyOCR/PaddleOCR)",
    version="0.1.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =============================================================================
# Endpoints
# =============================================================================

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    try:
        engine = await OCREngine.get_instance()
        backend = engine.backend
        
        return HealthResponse(
            status="healthy",
            ocr_ready=backend.is_ready() if backend else False,
            backend=backend.get_name() if backend else "none",
            gpu_available=settings.use_gpu,
            languages_loaded=backend.get_languages() if backend else []
        )
    except Exception:
        return HealthResponse(
            status="unhealthy",
            ocr_ready=False,
            backend="none",
            gpu_available=False,
            languages_loaded=[]
        )


@app.get("/metrics")
async def metrics():
    """Prometheus metrics."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/extract", response_model=OCRResponse)
async def extract_text(request: OCRRequest):
    """
    Extract text with precise bounding boxes from an image.
    
    Uses EasyOCR or PaddleOCR for pixel-accurate text localization.
    """
    start_time = time.time()
    
    try:
        # Decode image
        try:
            if "," in request.image_base64:
                image_data = request.image_base64.split(",", 1)[1]
            else:
                image_data = request.image_base64
            
            image_bytes = base64.b64decode(image_data)
            image = Image.open(io.BytesIO(image_bytes))
            
            if image.mode not in ("RGB", "L"):
                image = image.convert("RGB")
        except Exception as e:
            logger.error("Failed to decode image", error=str(e))
            OCR_REQUESTS.labels(status="error", backend="unknown").inc()
            raise HTTPException(status_code=400, detail=f"Invalid image: {str(e)}")
        
        # Get OCR engine
        engine = await OCREngine.get_instance()
        backend_name = engine.backend.get_name() if engine.backend else "unknown"
        
        # Extract text
        detections, width, height = await engine.extract_text(
            image=image,
            min_confidence=request.min_confidence,
            paragraph_mode=request.paragraph_mode
        )
        
        TEXT_DETECTIONS.inc(len(detections))
        
        # Filter by keywords
        filtered = []
        if request.filter_keywords:
            filtered = engine.filter_by_keywords(detections, request.filter_keywords)
            logger.info(
                "Filtered detections",
                keywords=request.filter_keywords,
                total=len(detections),
                filtered=len(filtered)
            )
        
        processing_time = int((time.time() - start_time) * 1000)
        
        OCR_REQUESTS.labels(status="success", backend=backend_name).inc()
        OCR_LATENCY.labels(backend=backend_name).observe(processing_time / 1000)
        
        return OCRResponse(
            success=True,
            detections=detections,
            filtered_detections=filtered,
            image_width=width,
            image_height=height,
            processing_time_ms=processing_time,
            total_detections=len(detections),
            backend=backend_name
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error("OCR extraction failed", error=str(e))
        OCR_REQUESTS.labels(status="error", backend="unknown").inc()
        
        processing_time = int((time.time() - start_time) * 1000)
        
        return OCRResponse(
            success=False,
            detections=[],
            filtered_detections=[],
            image_width=0,
            image_height=0,
            processing_time_ms=processing_time,
            total_detections=0,
            backend="unknown",
            error=str(e)
        )


@app.post("/extract/upload", response_model=OCRResponse)
async def extract_text_upload(
    file: UploadFile = File(...),
    languages: str = Form(default="en"),
    filter_keywords: Optional[str] = Form(default=None),
    min_confidence: float = Form(default=0.3),
    paragraph_mode: bool = Form(default=False)
):
    """Extract text from an uploaded image file."""
    start_time = time.time()
    
    try:
        contents = await file.read()
        image = Image.open(io.BytesIO(contents))
        
        if image.mode not in ("RGB", "L"):
            image = image.convert("RGB")
        
        keywords = None
        if filter_keywords:
            keywords = [k.strip() for k in filter_keywords.split(",")]
        
        engine = await OCREngine.get_instance()
        backend_name = engine.backend.get_name() if engine.backend else "unknown"
        
        detections, width, height = await engine.extract_text(
            image=image,
            min_confidence=min_confidence,
            paragraph_mode=paragraph_mode
        )
        
        filtered = []
        if keywords:
            filtered = engine.filter_by_keywords(detections, keywords)
        
        processing_time = int((time.time() - start_time) * 1000)
        
        OCR_REQUESTS.labels(status="success", backend=backend_name).inc()
        
        return OCRResponse(
            success=True,
            detections=detections,
            filtered_detections=filtered,
            image_width=width,
            image_height=height,
            processing_time_ms=processing_time,
            total_detections=len(detections),
            backend=backend_name
        )
    
    except Exception as e:
        logger.error("OCR extraction failed", error=str(e))
        OCR_REQUESTS.labels(status="error", backend="unknown").inc()
        
        processing_time = int((time.time() - start_time) * 1000)
        
        return OCRResponse(
            success=False,
            detections=[],
            filtered_detections=[],
            image_width=0,
            image_height=0,
            processing_time_ms=processing_time,
            total_detections=0,
            backend="unknown",
            error=str(e)
        )


# =============================================================================
# Main
# =============================================================================

if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=False,
        workers=1  # Single worker for model memory
    )
