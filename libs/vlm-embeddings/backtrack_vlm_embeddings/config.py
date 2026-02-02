"""
Configuration for VLM embedding models.
"""

from pydantic import BaseModel, Field
from typing import Literal


class EmbeddingConfig(BaseModel):
    """Configuration for multimodal embedding generation."""
    
    # Model selection
    primary_model: Literal["siglip", "clip"] = Field(
        default="siglip",
        description="Primary visual-text embedding model"
    )
    siglip_model_name: str = Field(
        default="google/siglip-so400m-patch14-384",
        description="SigLIP model variant"
    )
    clip_model_name: str = Field(
        default="ViT-L-14",
        description="CLIP model variant"
    )
    clip_pretrained: str = Field(
        default="openai",
        description="CLIP pretrained weights source"
    )
    
    # Scene encoder
    use_scene_encoder: bool = Field(
        default=True,
        description="Whether to generate scene composition embeddings"
    )
    scene_encoder_dim: int = Field(
        default=512,
        description="Output dimension of scene encoder"
    )
    
    # Object embeddings
    extract_objects: bool = Field(
        default=True,
        description="Whether to extract per-object embeddings"
    )
    max_objects: int = Field(
        default=50,
        description="Maximum objects to embed per image"
    )
    min_object_confidence: float = Field(
        default=0.3,
        description="Minimum confidence for object detection"
    )
    
    # Performance
    device: str = Field(
        default="cuda",
        description="Device for inference (cuda/cpu)"
    )
    batch_size: int = Field(
        default=32,
        description="Batch size for embedding generation"
    )
    use_fp16: bool = Field(
        default=True,
        description="Use FP16 for faster inference"
    )
    
    # Caching
    cache_models: bool = Field(
        default=True,
        description="Cache loaded models in memory"
    )
    
    class Config:
        extra = "forbid"
