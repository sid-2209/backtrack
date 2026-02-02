"""
Backtrack VLM Embeddings Library

VLM-native embedding generation with SigLIP 2, CLIP, and custom scene encoders.
"""

from backtrack_vlm_embeddings.embedder import (
    MultimodalEmbedder,
    EmbeddingSet,
    ObjectEmbedding,
)
from backtrack_vlm_embeddings.models import (
    SigLIPEncoder,
    CLIPEncoder,
    SceneEncoder,
)
from backtrack_vlm_embeddings.config import EmbeddingConfig

__all__ = [
    "MultimodalEmbedder",
    "EmbeddingSet",
    "ObjectEmbedding",
    "SigLIPEncoder",
    "CLIPEncoder",
    "SceneEncoder",
    "EmbeddingConfig",
]

__version__ = "0.1.0"
