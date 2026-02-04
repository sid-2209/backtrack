"""
Backtrack VLM Embeddings Library

VLM-native embedding generation for visual memory.
"""

from backtrack_vlm_embeddings.config import EmbeddingConfig
from backtrack_vlm_embeddings.models import SigLIPEncoder, CLIPEncoder, SceneEncoder
from backtrack_vlm_embeddings.embedder import MultimodalEmbedder, EmbeddingSet
from backtrack_vlm_embeddings.pipeline import EmbeddingPipeline, EmbeddingResult
from backtrack_vlm_embeddings.cache import EmbeddingCache
from backtrack_vlm_embeddings.detection import ObjectDetector, TextRegionDetector, DetectedObject
from backtrack_vlm_embeddings.grounding_dino import (
    GroundingDINOConfig,
    GroundedDetection,
    GroundingDINODetector,
)
from backtrack_vlm_embeddings.ocr import (
    OCRConfig,
    TextRegion,
    OCRResult,
    OCREngine,
    BacktrackOCR,
)

__all__ = [
    # Config
    "EmbeddingConfig",
    
    # Encoders
    "SigLIPEncoder",
    "CLIPEncoder",
    "SceneEncoder",
    
    # Main interfaces
    "MultimodalEmbedder",
    "EmbeddingSet",
    "EmbeddingPipeline",
    "EmbeddingResult",
    
    # Detection
    "ObjectDetector",
    "TextRegionDetector",
    "DetectedObject",
    
    # Grounding DINO
    "GroundingDINOConfig",
    "GroundedDetection",
    "GroundingDINODetector",
    
    # OCR
    "OCRConfig",
    "TextRegion",
    "OCRResult",
    "OCREngine",
    "BacktrackOCR",
    
    # Cache
    "EmbeddingCache",
]

__version__ = "0.1.0"
