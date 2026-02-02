"""
VLM Embedding Pipeline

Production-grade pipeline for generating VLM-native embeddings.
"""

from dataclasses import dataclass, field
from typing import Optional, Union
from io import BytesIO
import uuid
import logging
import time

from PIL import Image
import numpy as np

from backtrack_vlm_embeddings.config import EmbeddingConfig
from backtrack_vlm_embeddings.models import SigLIPEncoder, CLIPEncoder, SceneEncoder
from backtrack_vlm_embeddings.detection import ObjectDetector, TextRegionDetector, DetectedObject
from backtrack_vlm_embeddings.cache import EmbeddingCache

logger = logging.getLogger(__name__)


@dataclass
class EmbeddingResult:
    """Result from embedding pipeline."""
    
    id: str
    
    # Embeddings
    scene_embedding: np.ndarray
    composition_embedding: Optional[np.ndarray] = None
    text_embedding: Optional[np.ndarray] = None
    
    # Detected objects with embeddings
    objects: list[DetectedObject] = field(default_factory=list)
    
    # Text regions
    text_regions: list[DetectedObject] = field(default_factory=list)
    
    # Metadata
    model: str = "siglip-so400m"
    processing_time_ms: int = 0
    cached: bool = False
    
    @property
    def object_embeddings(self) -> list[np.ndarray]:
        """Get list of object embeddings."""
        return [o.embedding for o in self.objects if o.embedding is not None]


class EmbeddingPipeline:
    """
    Production VLM embedding pipeline.
    
    Features:
    - SigLIP 2 scene-level embeddings
    - YOLO-World object detection
    - Per-object embedding extraction
    - Scene composition encoding
    - Redis caching
    - Text region detection
    
    Example:
        pipeline = EmbeddingPipeline()
        
        result = pipeline.process(image)
        
        print(f"Scene embedding: {result.scene_embedding.shape}")
        print(f"Objects detected: {len(result.objects)}")
        for obj in result.objects:
            print(f"  {obj.label}: {obj.confidence:.2f}")
    """
    
    def __init__(
        self,
        config: Optional[EmbeddingConfig] = None,
        cache: Optional[EmbeddingCache] = None,
    ):
        self.config = config or EmbeddingConfig()
        self.cache = cache
        
        # Initialize encoders (lazy loaded)
        self._scene_encoder: Optional[SigLIPEncoder] = None
        self._clip_encoder: Optional[CLIPEncoder] = None
        self._composition_encoder: Optional[SceneEncoder] = None
        self._object_detector: Optional[ObjectDetector] = None
        self._text_detector: Optional[TextRegionDetector] = None
        
        self._device = "cuda" if self.config.use_gpu else "cpu"
    
    @property
    def scene_encoder(self) -> SigLIPEncoder:
        """Get scene encoder (SigLIP)."""
        if self._scene_encoder is None:
            self._scene_encoder = SigLIPEncoder(
                model_name=self.config.siglip_model,
                device=self._device,
                use_fp16=self.config.use_fp16,
            )
        return self._scene_encoder
    
    @property
    def clip_encoder(self) -> CLIPEncoder:
        """Get CLIP encoder (fallback)."""
        if self._clip_encoder is None:
            self._clip_encoder = CLIPEncoder(
                model_name=self.config.clip_model,
                device=self._device,
                use_fp16=self.config.use_fp16,
            )
        return self._clip_encoder
    
    @property
    def composition_encoder(self) -> SceneEncoder:
        """Get scene composition encoder."""
        if self._composition_encoder is None:
            self._composition_encoder = SceneEncoder(
                input_dim=self.scene_encoder.embedding_dim,
                output_dim=512,
                device=self._device,
            )
        return self._composition_encoder
    
    @property
    def object_detector(self) -> ObjectDetector:
        """Get object detector."""
        if self._object_detector is None:
            self._object_detector = ObjectDetector(
                model_name=self.config.object_detector_model,
                confidence_threshold=self.config.object_confidence_threshold,
                device=self._device,
            )
        return self._object_detector
    
    @property
    def text_detector(self) -> TextRegionDetector:
        """Get text detector."""
        if self._text_detector is None:
            self._text_detector = TextRegionDetector()
        return self._text_detector
    
    def process(
        self,
        image: Union[Image.Image, bytes],
        *,
        detect_objects: bool = True,
        detect_text: bool = True,
        compute_composition: bool = True,
        text_description: Optional[str] = None,
        use_cache: bool = True,
    ) -> EmbeddingResult:
        """
        Process image through full embedding pipeline.
        
        Args:
            image: PIL Image or raw bytes
            detect_objects: Run object detection
            detect_text: Run OCR text detection
            compute_composition: Generate scene composition embedding
            text_description: Optional text to embed
            use_cache: Use Redis cache if available
        
        Returns:
            EmbeddingResult with all embeddings and detected objects
        """
        start_time = time.time()
        result_id = str(uuid.uuid4())
        
        # Convert bytes to image if needed
        image_bytes = None
        if isinstance(image, bytes):
            image_bytes = image
            image = Image.open(BytesIO(image))
        
        # Convert to RGB if needed
        if image.mode != "RGB":
            image = image.convert("RGB")
        
        # Check cache
        cached = False
        scene_embedding = None
        if use_cache and self.cache and image_bytes:
            scene_embedding = self.cache.get(
                image_bytes, 
                model="siglip",
                dim=self.scene_encoder.embedding_dim,
            )
            if scene_embedding is not None:
                cached = True
                logger.debug("Using cached scene embedding")
        
        # Generate scene embedding
        if scene_embedding is None:
            scene_embedding = self.scene_encoder.encode_image(image)
            
            # Cache it
            if self.cache and image_bytes:
                self.cache.set(image_bytes, scene_embedding, model="siglip")
        
        # Detect objects and generate per-object embeddings
        objects = []
        if detect_objects:
            detected = self.object_detector.detect_and_crop(image)
            
            for obj, crop in detected:
                # Generate object embedding
                obj.embedding = self.scene_encoder.encode_image(crop)
                objects.append(obj)
        
        # Detect text regions
        text_regions = []
        if detect_text:
            text_regions = self.text_detector.detect(image)
        
        # Generate composition embedding
        composition_embedding = None
        if compute_composition and objects:
            object_embeddings = [o.embedding for o in objects if o.embedding is not None]
            if object_embeddings:
                composition_embedding = self.composition_encoder.encode(
                    scene_embedding,
                    object_embeddings,
                )
        
        # Generate text embedding if description provided
        text_embedding = None
        if text_description:
            text_embedding = self.scene_encoder.encode_text(text_description)
        
        processing_time = int((time.time() - start_time) * 1000)
        
        return EmbeddingResult(
            id=result_id,
            scene_embedding=scene_embedding,
            composition_embedding=composition_embedding,
            text_embedding=text_embedding,
            objects=objects,
            text_regions=text_regions,
            processing_time_ms=processing_time,
            cached=cached,
        )
    
    def process_batch(
        self,
        images: list[Union[Image.Image, bytes]],
        *,
        detect_objects: bool = True,
    ) -> list[EmbeddingResult]:
        """
        Process batch of images.
        
        More efficient than calling process() in a loop.
        """
        # Convert to PIL images
        pil_images = []
        for img in images:
            if isinstance(img, bytes):
                img = Image.open(BytesIO(img))
            if img.mode != "RGB":
                img = img.convert("RGB")
            pil_images.append(img)
        
        # Batch encode scene embeddings
        scene_embeddings = self.scene_encoder.encode_batch(pil_images)
        
        results = []
        for i, (image, scene_emb) in enumerate(zip(pil_images, scene_embeddings)):
            result_id = str(uuid.uuid4())
            
            objects = []
            if detect_objects:
                detected = self.object_detector.detect_and_crop(image)
                for obj, crop in detected:
                    obj.embedding = self.scene_encoder.encode_image(crop)
                    objects.append(obj)
            
            results.append(EmbeddingResult(
                id=result_id,
                scene_embedding=scene_emb,
                objects=objects,
            ))
        
        return results
    
    def embed_text(self, text: str) -> np.ndarray:
        """Embed text for cross-modal queries."""
        return self.scene_encoder.encode_text(text)
    
    def similarity(
        self,
        embedding1: np.ndarray,
        embedding2: np.ndarray,
    ) -> float:
        """Compute cosine similarity between embeddings."""
        return float(np.dot(embedding1, embedding2))
