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
    
    # Cache
    "EmbeddingCache",
]

__version__ = "0.1.0"
