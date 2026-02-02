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
    siglip_model: str = Field(
        default="google/siglip-so400m-patch14-384",
        description="SigLIP model variant",
        alias="siglip_model_name",
    )
    clip_model: str = Field(
        default="ViT-L-14",
        description="CLIP model variant",
        alias="clip_model_name",
    )
    clip_pretrained: str = Field(
        default="openai",
        description="CLIP pretrained weights source"
    )
    
    # Object detection
    extract_objects: bool = Field(
        default=True,
        description="Whether to run object detection"
    )
    object_detector_model: str = Field(
        default="yolov8x-worldv2.pt",
        description="YOLO-World model for object detection"
    )
    object_confidence_threshold: float = Field(
        default=0.3,
        description="Minimum confidence for object detection"
    )
    max_objects: int = Field(
        default=50,
        description="Maximum objects to embed per image"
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
    
    # Performance
    use_gpu: bool = Field(
        default=True,
        description="Use GPU for inference"
    )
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
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        description="Redis URL for embedding cache"
    )
    cache_ttl_seconds: int = Field(
        default=86400 * 7,  # 7 days
        description="Cache TTL in seconds"
    )
    
    class Config:
        extra = "forbid"
        populate_by_name = True

