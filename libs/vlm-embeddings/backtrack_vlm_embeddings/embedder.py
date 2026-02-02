"""
Multimodal Embedder

Main class for generating VLM-native embeddings including scene-level,
object-level, and composition embeddings.
"""

from dataclasses import dataclass, field
from typing import Optional
import logging

from PIL import Image
import numpy as np

from backtrack_vlm_embeddings.config import EmbeddingConfig
from backtrack_vlm_embeddings.models import SigLIPEncoder, CLIPEncoder, SceneEncoder

logger = logging.getLogger(__name__)


@dataclass
class ObjectEmbedding:
    """Embedding for a detected object within an image."""
    
    label: str
    bbox: dict[str, float]  # {"x": 0, "y": 0, "width": 100, "height": 100}
    confidence: float
    embedding: np.ndarray
    attributes: dict = field(default_factory=dict)


@dataclass
class EmbeddingSet:
    """
    Complete set of embeddings for a visual memory.
    
    VLM-native approach: generates multiple embedding types for
    comprehensive cross-modal retrieval.
    """
    
    # Scene-level embedding (from primary model)
    scene: np.ndarray
    
    # Scene composition embedding (from custom encoder)
    composition: Optional[np.ndarray] = None
    
    # Per-object embeddings
    objects: list[ObjectEmbedding] = field(default_factory=list)
    
    # Text description embedding (if provided)
    text: Optional[np.ndarray] = None
    
    # Model versions for reproducibility
    model_versions: dict[str, str] = field(default_factory=dict)
    
    @property
    def scene_dim(self) -> int:
        return self.scene.shape[0]
    
    @property
    def composition_dim(self) -> Optional[int]:
        return self.composition.shape[0] if self.composition is not None else None
    
    @property
    def num_objects(self) -> int:
        return len(self.objects)


class MultimodalEmbedder:
    """
    Main class for generating VLM-native multimodal embeddings.
    
    Produces:
    - Scene-level embeddings via SigLIP 2 or CLIP
    - Object-level embeddings for each detected object
    - Scene composition embeddings combining scene + objects
    
    Example:
        embedder = MultimodalEmbedder()
        embedding_set = embedder.embed_image(image)
        
        # Access different embedding types
        scene_embedding = embedding_set.scene  # 1152-dim
        composition_embedding = embedding_set.composition  # 512-dim
        object_embeddings = embedding_set.objects  # List of ObjectEmbedding
    """
    
    def __init__(self, config: Optional[EmbeddingConfig] = None):
        self.config = config or EmbeddingConfig()
        self._visual_encoder = None
        self._scene_encoder = None
        self._object_detector = None
    
    def _get_visual_encoder(self):
        """Get or initialize the visual encoder."""
        if self._visual_encoder is None:
            if self.config.primary_model == "siglip":
                self._visual_encoder = SigLIPEncoder(
                    model_name=self.config.siglip_model_name,
                    device=self.config.device,
                    use_fp16=self.config.use_fp16,
                )
            else:
                self._visual_encoder = CLIPEncoder(
                    model_name=self.config.clip_model_name,
                    pretrained=self.config.clip_pretrained,
                    device=self.config.device,
                    use_fp16=self.config.use_fp16,
                )
        return self._visual_encoder
    
    def _get_scene_encoder(self) -> SceneEncoder:
        """Get or initialize the scene encoder."""
        if self._scene_encoder is None:
            encoder = self._get_visual_encoder()
            self._scene_encoder = SceneEncoder(
                input_dim=encoder.embedding_dim,
                output_dim=self.config.scene_encoder_dim,
                device=self.config.device,
            )
        return self._scene_encoder
    
    def _detect_objects(self, image: Image.Image) -> list[dict]:
        """
        Detect objects in image using YOLO-World.
        
        Returns list of detected objects with bboxes and labels.
        """
        # Lazy import to avoid loading ultralytics if not needed
        if not self.config.extract_objects:
            return []
        
        if self._object_detector is None:
            try:
                from ultralytics import YOLO
                self._object_detector = YOLO("yolov8x-worldv2.pt")
                logger.info("YOLO-World object detector loaded")
            except Exception as e:
                logger.warning(f"Failed to load object detector: {e}")
                return []
        
        # Run detection
        results = self._object_detector(image, verbose=False)
        
        objects = []
        for result in results:
            boxes = result.boxes
            for i in range(len(boxes)):
                conf = float(boxes.conf[i])
                if conf < self.config.min_object_confidence:
                    continue
                
                box = boxes.xyxy[i].cpu().numpy()
                label = result.names[int(boxes.cls[i])]
                
                objects.append({
                    "label": label,
                    "bbox": {
                        "x": float(box[0]),
                        "y": float(box[1]),
                        "width": float(box[2] - box[0]),
                        "height": float(box[3] - box[1]),
                    },
                    "confidence": conf,
                })
        
        # Limit to max_objects
        objects = sorted(objects, key=lambda x: x["confidence"], reverse=True)
        objects = objects[:self.config.max_objects]
        
        return objects
    
    def _crop_object(self, image: Image.Image, bbox: dict) -> Image.Image:
        """Crop object region from image."""
        x, y, w, h = bbox["x"], bbox["y"], bbox["width"], bbox["height"]
        return image.crop((int(x), int(y), int(x + w), int(y + h)))
    
    def embed_image(
        self,
        image: Image.Image,
        text_description: Optional[str] = None,
    ) -> EmbeddingSet:
        """
        Generate complete VLM-native embedding set for an image.
        
        Args:
            image: PIL Image to embed
            text_description: Optional text description to also embed
        
        Returns:
            EmbeddingSet with scene, composition, and object embeddings
        """
        encoder = self._get_visual_encoder()
        
        # Generate scene-level embedding
        scene_embedding = encoder.encode_image(image)
        
        # Detect and embed objects
        object_embeddings = []
        if self.config.extract_objects:
            detected_objects = self._detect_objects(image)
            
            for obj in detected_objects:
                crop = self._crop_object(image, obj["bbox"])
                obj_embedding = encoder.encode_image(crop)
                
                object_embeddings.append(ObjectEmbedding(
                    label=obj["label"],
                    bbox=obj["bbox"],
                    confidence=obj["confidence"],
                    embedding=obj_embedding,
                ))
        
        # Generate scene composition embedding
        composition_embedding = None
        if self.config.use_scene_encoder:
            scene_encoder = self._get_scene_encoder()
            obj_embs = [o.embedding for o in object_embeddings] if object_embeddings else None
            composition_embedding = scene_encoder.encode(scene_embedding, obj_embs)
        
        # Generate text embedding if provided
        text_embedding = None
        if text_description:
            text_embedding = encoder.encode_text(text_description)
        
        return EmbeddingSet(
            scene=scene_embedding,
            composition=composition_embedding,
            objects=object_embeddings,
            text=text_embedding,
            model_versions={
                "visual": self.config.primary_model,
                "model_name": (
                    self.config.siglip_model_name 
                    if self.config.primary_model == "siglip" 
                    else self.config.clip_model_name
                ),
                "scene_encoder": "backtrack-scene-v1" if self.config.use_scene_encoder else None,
            }
        )
    
    def embed_batch(
        self,
        images: list[Image.Image],
    ) -> list[EmbeddingSet]:
        """
        Generate embeddings for a batch of images.
        
        More efficient than calling embed_image repeatedly.
        """
        encoder = self._get_visual_encoder()
        
        # Batch encode scene embeddings
        scene_embeddings = encoder.encode_batch(images)
        
        results = []
        for i, image in enumerate(images):
            # Objects still processed individually (detector limitation)
            object_embeddings = []
            if self.config.extract_objects:
                detected_objects = self._detect_objects(image)
                for obj in detected_objects:
                    crop = self._crop_object(image, obj["bbox"])
                    obj_embedding = encoder.encode_image(crop)
                    object_embeddings.append(ObjectEmbedding(
                        label=obj["label"],
                        bbox=obj["bbox"],
                        confidence=obj["confidence"],
                        embedding=obj_embedding,
                    ))
            
            # Scene composition
            composition_embedding = None
            if self.config.use_scene_encoder:
                scene_encoder = self._get_scene_encoder()
                obj_embs = [o.embedding for o in object_embeddings] if object_embeddings else None
                composition_embedding = scene_encoder.encode(
                    scene_embeddings[i], 
                    obj_embs
                )
            
            results.append(EmbeddingSet(
                scene=scene_embeddings[i],
                composition=composition_embedding,
                objects=object_embeddings,
                model_versions={
                    "visual": self.config.primary_model,
                    "scene_encoder": "backtrack-scene-v1",
                }
            ))
        
        return results
    
    def embed_text(self, text: str) -> np.ndarray:
        """
        Generate embedding for text query.
        
        Used for cross-modal text-to-visual retrieval.
        """
        encoder = self._get_visual_encoder()
        return encoder.encode_text(text)
    
    def compute_similarity(
        self,
        query_embedding: np.ndarray,
        memory_embeddings: np.ndarray,
    ) -> np.ndarray:
        """
        Compute cosine similarity between query and memory embeddings.
        
        Args:
            query_embedding: Shape (dim,)
            memory_embeddings: Shape (n, dim)
        
        Returns:
            Shape (n,) similarity scores
        """
        # Embeddings are already L2 normalized, so dot product = cosine similarity
        return np.dot(memory_embeddings, query_embedding)
