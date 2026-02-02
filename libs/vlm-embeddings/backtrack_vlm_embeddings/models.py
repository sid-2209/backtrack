"""
VLM Embedding Models

Provides unified interfaces for SigLIP 2, CLIP, and custom scene encoders.
"""

from abc import ABC, abstractmethod
from typing import Optional
import logging

import torch
import torch.nn as nn
from PIL import Image
import numpy as np

logger = logging.getLogger(__name__)


class BaseEncoder(ABC):
    """Base class for all embedding encoders."""
    
    @abstractmethod
    def encode_image(self, image: Image.Image) -> np.ndarray:
        """Encode an image to embedding vector."""
        pass
    
    @abstractmethod
    def encode_text(self, text: str) -> np.ndarray:
        """Encode text to embedding vector."""
        pass
    
    @abstractmethod
    def encode_batch(self, images: list[Image.Image]) -> np.ndarray:
        """Encode batch of images to embedding vectors."""
        pass
    
    @property
    @abstractmethod
    def embedding_dim(self) -> int:
        """Return the dimension of output embeddings."""
        pass


class SigLIPEncoder(BaseEncoder):
    """
    Google SigLIP 2 encoder for visual-text alignment.
    
    SigLIP uses sigmoid loss instead of softmax, providing better 
    scalability and robustness for enterprise-scale deployments.
    """
    
    def __init__(
        self,
        model_name: str = "google/siglip-so400m-patch14-384",
        device: str = "cuda",
        use_fp16: bool = True,
    ):
        self.model_name = model_name
        self.device = device
        self.use_fp16 = use_fp16
        self._model = None
        self._image_processor = None
        self._tokenizer = None
        
    def _load_model(self) -> None:
        """Lazy load the model."""
        if self._model is not None:
            return
            
        from transformers import SiglipModel, SiglipImageProcessor, SiglipTokenizer
        
        logger.info(f"Loading SigLIP model: {self.model_name}")
        # Use explicit classes for transformers 5.x compatibility
        self._image_processor = SiglipImageProcessor.from_pretrained(self.model_name)
        self._tokenizer = SiglipTokenizer.from_pretrained(self.model_name)
        self._model = SiglipModel.from_pretrained(self.model_name)
        
        if self.use_fp16 and self.device == "cuda":
            self._model = self._model.half()
        
        self._model = self._model.to(self.device)
        self._model.eval()
        logger.info("SigLIP model loaded successfully")
    
    def _extract_embedding(self, outputs) -> np.ndarray:
        """Extract embedding from model output (handles transformers 5.x API)."""
        if hasattr(outputs, 'pooler_output') and outputs.pooler_output is not None:
            return outputs.pooler_output.cpu().numpy()
        elif hasattr(outputs, 'last_hidden_state'):
            # Mean pool over sequence dimension
            return outputs.last_hidden_state.mean(dim=1).cpu().numpy()
        elif isinstance(outputs, torch.Tensor):
            return outputs.cpu().numpy()
        else:
            raise ValueError(f"Unknown output type: {type(outputs)}")
    
    @torch.no_grad()
    def encode_image(self, image: Image.Image) -> np.ndarray:
        """Encode a single image."""
        self._load_model()
        
        inputs = self._image_processor(images=image, return_tensors="pt")
        inputs = {k: v.to(self.device) for k, v in inputs.items()}
        
        if self.use_fp16 and self.device == "cuda":
            inputs = {k: v.half() if v.dtype == torch.float32 else v for k, v in inputs.items()}
        
        outputs = self._model.get_image_features(**inputs)
        embedding = self._extract_embedding(outputs).flatten()
        
        # L2 normalize
        embedding = embedding / np.linalg.norm(embedding)
        return embedding
    
    @torch.no_grad()
    def encode_text(self, text: str) -> np.ndarray:
        """Encode text."""
        self._load_model()
        
        inputs = self._tokenizer(text=text, return_tensors="pt", padding=True)
        inputs = {k: v.to(self.device) for k, v in inputs.items()}
        
        outputs = self._model.get_text_features(**inputs)
        embedding = self._extract_embedding(outputs).flatten()
        
        # L2 normalize
        embedding = embedding / np.linalg.norm(embedding)
        return embedding
    
    @torch.no_grad()
    def encode_batch(self, images: list[Image.Image]) -> np.ndarray:
        """Encode batch of images."""
        self._load_model()
        
        inputs = self._image_processor(images=images, return_tensors="pt", padding=True)
        inputs = {k: v.to(self.device) for k, v in inputs.items()}
        
        if self.use_fp16 and self.device == "cuda":
            inputs = {k: v.half() if v.dtype == torch.float32 else v for k, v in inputs.items()}
        
        outputs = self._model.get_image_features(**inputs)
        embeddings = self._extract_embedding(outputs)
        
        # L2 normalize each embedding
        norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
        embeddings = embeddings / norms
        return embeddings
    
    @property
    def embedding_dim(self) -> int:
        return 1152  # SigLIP SO400M dimension


class CLIPEncoder(BaseEncoder):
    """
    OpenAI CLIP encoder (fallback/compatibility).
    
    Uses OpenCLIP for flexibility in model selection.
    """
    
    def __init__(
        self,
        model_name: str = "ViT-L-14",
        pretrained: str = "openai",
        device: str = "cuda",
        use_fp16: bool = True,
    ):
        self.model_name = model_name
        self.pretrained = pretrained
        self.device = device
        self.use_fp16 = use_fp16
        self._model = None
        self._preprocess = None
        self._tokenizer = None
        
    def _load_model(self) -> None:
        """Lazy load the model."""
        if self._model is not None:
            return
            
        import open_clip
        
        logger.info(f"Loading CLIP model: {self.model_name}")
        self._model, _, self._preprocess = open_clip.create_model_and_transforms(
            self.model_name, 
            pretrained=self.pretrained
        )
        self._tokenizer = open_clip.get_tokenizer(self.model_name)
        
        if self.use_fp16 and self.device == "cuda":
            self._model = self._model.half()
        
        self._model = self._model.to(self.device)
        self._model.eval()
        logger.info("CLIP model loaded successfully")
    
    @torch.no_grad()
    def encode_image(self, image: Image.Image) -> np.ndarray:
        """Encode a single image."""
        self._load_model()
        
        image_tensor = self._preprocess(image).unsqueeze(0).to(self.device)
        
        if self.use_fp16 and self.device == "cuda":
            image_tensor = image_tensor.half()
        
        features = self._model.encode_image(image_tensor)
        embedding = features.cpu().numpy().flatten()
        
        # L2 normalize
        embedding = embedding / np.linalg.norm(embedding)
        return embedding
    
    @torch.no_grad()
    def encode_text(self, text: str) -> np.ndarray:
        """Encode text."""
        self._load_model()
        
        tokens = self._tokenizer([text]).to(self.device)
        features = self._model.encode_text(tokens)
        embedding = features.cpu().numpy().flatten()
        
        # L2 normalize
        embedding = embedding / np.linalg.norm(embedding)
        return embedding
    
    @torch.no_grad()
    def encode_batch(self, images: list[Image.Image]) -> np.ndarray:
        """Encode batch of images."""
        self._load_model()
        
        image_tensors = torch.stack([self._preprocess(img) for img in images]).to(self.device)
        
        if self.use_fp16 and self.device == "cuda":
            image_tensors = image_tensors.half()
        
        features = self._model.encode_image(image_tensors)
        embeddings = features.cpu().numpy()
        
        # L2 normalize
        norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
        embeddings = embeddings / norms
        return embeddings
    
    @property
    def embedding_dim(self) -> int:
        return 768  # CLIP ViT-L/14 dimension


class SceneEncoder(nn.Module):
    """
    Custom scene composition encoder.
    
    Takes scene-level and object-level embeddings and produces
    a compact representation of the overall scene composition.
    """
    
    def __init__(
        self,
        input_dim: int = 1152,
        output_dim: int = 512,
        num_attention_heads: int = 8,
        device: str = "cuda",
    ):
        super().__init__()
        self.input_dim = input_dim
        self.output_dim = output_dim
        self.device = device
        
        # Attention pooling over object embeddings
        self.attention = nn.MultiheadAttention(
            embed_dim=input_dim,
            num_heads=num_attention_heads,
            batch_first=True,
        )
        
        # Projection layers
        self.scene_proj = nn.Linear(input_dim, output_dim)
        self.object_proj = nn.Linear(input_dim, output_dim)
        self.fusion = nn.Sequential(
            nn.Linear(output_dim * 2, output_dim),
            nn.ReLU(),
            nn.Linear(output_dim, output_dim),
        )
        
        self.to(device)
        self.eval()
    
    @torch.no_grad()
    def forward(
        self,
        scene_embedding: torch.Tensor,
        object_embeddings: Optional[torch.Tensor] = None,
    ) -> torch.Tensor:
        """
        Generate scene composition embedding.
        
        Args:
            scene_embedding: Shape (batch, input_dim) - Scene-level embedding
            object_embeddings: Shape (batch, num_objects, input_dim) - Per-object embeddings
        
        Returns:
            Shape (batch, output_dim) - Scene composition embedding
        """
        # Project scene embedding
        scene_feat = self.scene_proj(scene_embedding)
        
        if object_embeddings is not None and object_embeddings.shape[1] > 0:
            # Attention pooling over objects
            attn_out, _ = self.attention(
                scene_embedding.unsqueeze(1),
                object_embeddings,
                object_embeddings,
            )
            object_feat = self.object_proj(attn_out.squeeze(1))
            
            # Fuse scene and object features
            combined = torch.cat([scene_feat, object_feat], dim=-1)
            output = self.fusion(combined)
        else:
            # No objects, just use scene features
            output = scene_feat
        
        # L2 normalize
        output = output / output.norm(dim=-1, keepdim=True)
        return output
    
    def encode(
        self,
        scene_embedding: np.ndarray,
        object_embeddings: Optional[list[np.ndarray]] = None,
    ) -> np.ndarray:
        """
        Numpy interface for scene encoding.
        """
        scene_tensor = torch.tensor(scene_embedding, device=self.device).unsqueeze(0)
        
        if object_embeddings and len(object_embeddings) > 0:
            obj_tensor = torch.tensor(
                np.stack(object_embeddings), 
                device=self.device
            ).unsqueeze(0)
        else:
            obj_tensor = None
        
        output = self.forward(scene_tensor, obj_tensor)
        return output.cpu().numpy().flatten()
    
    @property
    def embedding_dim(self) -> int:
        return self.output_dim
