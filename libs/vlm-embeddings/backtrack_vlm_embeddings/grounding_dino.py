"""
Grounding DINO Integration

Open-vocabulary object detection using Grounding DINO for
enhanced scene graph generation with text-guided detection.
"""

from dataclasses import dataclass, field
from typing import Optional, Union
import logging

import numpy as np
import torch
from PIL import Image

logger = logging.getLogger(__name__)


@dataclass
class GroundingDINOConfig:
    """Configuration for Grounding DINO."""
    
    model_id: str = "IDEA-Research/grounding-dino-base"
    device: str = "cuda" if torch.cuda.is_available() else "cpu"
    box_threshold: float = 0.25
    text_threshold: float = 0.25
    use_fp16: bool = True
    max_detections: int = 100


@dataclass
class GroundedDetection:
    """A single grounded detection result."""
    
    label: str
    confidence: float
    bbox: tuple[float, float, float, float]  # x1, y1, x2, y2 normalized
    phrase: str  # The matched phrase from input text
    phrase_confidence: float


@dataclass
class GroundingResult:
    """Result from Grounding DINO inference."""
    
    detections: list[GroundedDetection] = field(default_factory=list)
    image_size: tuple[int, int] = (0, 0)  # width, height
    phrases: list[str] = field(default_factory=list)
    
    def to_dict(self) -> dict:
        return {
            "detections": [
                {
                    "label": d.label,
                    "confidence": d.confidence,
                    "bbox": list(d.bbox),
                    "phrase": d.phrase,
                    "phrase_confidence": d.phrase_confidence,
                }
                for d in self.detections
            ],
            "image_size": list(self.image_size),
            "phrases": self.phrases,
        }


class GroundingDINODetector:
    """
    Grounding DINO detector for open-vocabulary object detection.
    
    Enables text-guided detection where you specify what objects
    to find using natural language descriptions.
    
    Example:
        detector = GroundingDINODetector()
        
        # Detect specific objects mentioned in text
        result = detector.detect(
            image,
            text_prompt="person. laptop. coffee cup. monitor."
        )
        
        # Use for scene graph generation
        for det in result.detections:
            print(f"{det.label}: {det.confidence:.2f} at {det.bbox}")
    """
    
    def __init__(self, config: Optional[GroundingDINOConfig] = None):
        self.config = config or GroundingDINOConfig()
        self._model = None
        self._processor = None
        self._loaded = False
    
    def _load_model(self):
        """Lazy load the model."""
        if self._loaded:
            return
        
        try:
            from transformers import AutoProcessor, AutoModelForZeroShotObjectDetection
            
            logger.info(f"Loading Grounding DINO: {self.config.model_id}")
            
            self._processor = AutoProcessor.from_pretrained(self.config.model_id)
            self._model = AutoModelForZeroShotObjectDetection.from_pretrained(
                self.config.model_id,
                torch_dtype=torch.float16 if self.config.use_fp16 else torch.float32,
            ).to(self.config.device)
            
            self._model.eval()
            self._loaded = True
            
            logger.info("Grounding DINO loaded successfully")
            
        except ImportError:
            logger.warning(
                "Grounding DINO requires transformers>=4.36. "
                "Install with: pip install transformers>=4.36"
            )
            raise
        except Exception as e:
            logger.error(f"Failed to load Grounding DINO: {e}")
            raise
    
    def detect(
        self,
        image: Union[Image.Image, np.ndarray],
        text_prompt: str,
        box_threshold: Optional[float] = None,
        text_threshold: Optional[float] = None,
    ) -> GroundingResult:
        """
        Detect objects in image guided by text prompt.
        
        Args:
            image: PIL Image or numpy array
            text_prompt: Text describing objects to detect, separated by periods.
                        Example: "person. laptop. coffee cup."
            box_threshold: Confidence threshold for box predictions
            text_threshold: Confidence threshold for text matching
        
        Returns:
            GroundingResult with detected objects
        """
        self._load_model()
        
        # Convert numpy to PIL if needed
        if isinstance(image, np.ndarray):
            image = Image.fromarray(image)
        
        # Ensure RGB
        if image.mode != "RGB":
            image = image.convert("RGB")
        
        box_threshold = box_threshold or self.config.box_threshold
        text_threshold = text_threshold or self.config.text_threshold
        
        # Parse phrases from text prompt
        phrases = [p.strip().lower() for p in text_prompt.split(".") if p.strip()]
        
        # Process inputs
        inputs = self._processor(
            images=image,
            text=text_prompt,
            return_tensors="pt"
        ).to(self.config.device)
        
        # Run inference
        with torch.no_grad():
            outputs = self._model(**inputs)
        
        # Post-process results
        results = self._processor.post_process_grounded_object_detection(
            outputs,
            inputs.input_ids,
            box_threshold=box_threshold,
            text_threshold=text_threshold,
            target_sizes=[image.size[::-1]]  # (height, width)
        )[0]
        
        # Convert to our format
        detections = []
        boxes = results["boxes"].cpu().numpy()
        scores = results["scores"].cpu().numpy()
        labels = results["labels"]
        
        # Normalize boxes to [0, 1]
        w, h = image.size
        
        for box, score, label in zip(boxes, scores, labels):
            x1, y1, x2, y2 = box
            
            # Normalize
            x1_norm = float(x1) / w
            y1_norm = float(y1) / h
            x2_norm = float(x2) / w
            y2_norm = float(y2) / h
            
            # Find matching phrase
            label_lower = label.lower()
            matched_phrase = label_lower
            phrase_conf = float(score)
            
            for phrase in phrases:
                if phrase in label_lower or label_lower in phrase:
                    matched_phrase = phrase
                    break
            
            detections.append(GroundedDetection(
                label=label,
                confidence=float(score),
                bbox=(x1_norm, y1_norm, x2_norm, y2_norm),
                phrase=matched_phrase,
                phrase_confidence=phrase_conf,
            ))
        
        # Sort by confidence and limit
        detections.sort(key=lambda d: d.confidence, reverse=True)
        detections = detections[:self.config.max_detections]
        
        return GroundingResult(
            detections=detections,
            image_size=(w, h),
            phrases=phrases,
        )
    
    def detect_with_classes(
        self,
        image: Union[Image.Image, np.ndarray],
        classes: list[str],
        box_threshold: Optional[float] = None,
    ) -> GroundingResult:
        """
        Detect specific object classes in image.
        
        Args:
            image: Input image
            classes: List of class names to detect
        
        Returns:
            GroundingResult with detected objects
        """
        # Convert classes to text prompt
        text_prompt = ". ".join(classes) + "."
        return self.detect(image, text_prompt, box_threshold)
    
    def detect_scene_objects(
        self,
        image: Union[Image.Image, np.ndarray],
        include_common: bool = True,
        additional_objects: Optional[list[str]] = None,
    ) -> GroundingResult:
        """
        Detect common scene objects for scene graph generation.
        
        Args:
            image: Input image
            include_common: Include common object categories
            additional_objects: Additional specific objects to detect
        
        Returns:
            GroundingResult with scene objects
        """
        objects = []
        
        if include_common:
            objects.extend([
                "person", "face", "hand",
                "chair", "table", "desk", "sofa", "bed",
                "monitor", "laptop", "keyboard", "mouse", "phone",
                "cup", "bottle", "book", "bag",
                "window", "door", "wall", "floor",
                "car", "bicycle", "plant", "lamp",
                "text", "sign", "button", "icon",
                "chart", "graph", "diagram", "image",
            ])
        
        if additional_objects:
            objects.extend(additional_objects)
        
        return self.detect_with_classes(image, objects)


class HybridObjectDetector:
    """
    Combines YOLO-World (fast) with Grounding DINO (accurate)
    for optimal scene understanding.
    
    Strategy:
    1. Use YOLO-World for fast initial detection
    2. Use Grounding DINO for specific text-guided queries
    3. Merge results with NMS for final output
    """
    
    def __init__(
        self,
        yolo_model: str = "yolov8x-worldv2.pt",
        grounding_dino_config: Optional[GroundingDINOConfig] = None,
        use_grounding_dino: bool = True,
    ):
        self.yolo_model_path = yolo_model
        self.grounding_config = grounding_dino_config or GroundingDINOConfig()
        self.use_grounding_dino = use_grounding_dino
        
        self._yolo = None
        self._grounding_dino = None
    
    def _load_yolo(self):
        """Load YOLO-World model."""
        if self._yolo is not None:
            return
        
        try:
            from ultralytics import YOLO
            self._yolo = YOLO(self.yolo_model_path)
            logger.info(f"YOLO-World loaded: {self.yolo_model_path}")
        except Exception as e:
            logger.warning(f"Failed to load YOLO-World: {e}")
    
    def _load_grounding_dino(self):
        """Load Grounding DINO model."""
        if self._grounding_dino is not None or not self.use_grounding_dino:
            return
        
        try:
            self._grounding_dino = GroundingDINODetector(self.grounding_config)
            logger.info("Grounding DINO initialized")
        except Exception as e:
            logger.warning(f"Failed to initialize Grounding DINO: {e}")
            self.use_grounding_dino = False
    
    def detect(
        self,
        image: Union[Image.Image, np.ndarray],
        text_queries: Optional[list[str]] = None,
        use_yolo: bool = True,
        confidence_threshold: float = 0.25,
    ) -> list[dict]:
        """
        Detect objects using hybrid approach.
        
        Args:
            image: Input image
            text_queries: Optional text queries for Grounding DINO
            use_yolo: Whether to use YOLO-World
            confidence_threshold: Minimum confidence
        
        Returns:
            List of detection dictionaries
        """
        all_detections = []
        
        # Convert to PIL
        if isinstance(image, np.ndarray):
            pil_image = Image.fromarray(image)
        else:
            pil_image = image
        
        # YOLO-World detection
        if use_yolo:
            self._load_yolo()
            if self._yolo:
                try:
                    results = self._yolo(pil_image, conf=confidence_threshold)
                    for r in results:
                        for box in r.boxes:
                            x1, y1, x2, y2 = box.xyxyn[0].tolist()
                            all_detections.append({
                                "label": r.names[int(box.cls)],
                                "confidence": float(box.conf),
                                "bbox": [x1, y1, x2, y2],
                                "source": "yolo-world",
                            })
                except Exception as e:
                    logger.warning(f"YOLO detection failed: {e}")
        
        # Grounding DINO for text queries
        if text_queries and self.use_grounding_dino:
            self._load_grounding_dino()
            if self._grounding_dino:
                try:
                    text_prompt = ". ".join(text_queries) + "."
                    result = self._grounding_dino.detect(
                        pil_image,
                        text_prompt,
                        box_threshold=confidence_threshold,
                    )
                    for det in result.detections:
                        all_detections.append({
                            "label": det.label,
                            "confidence": det.confidence,
                            "bbox": list(det.bbox),
                            "source": "grounding-dino",
                            "phrase": det.phrase,
                        })
                except Exception as e:
                    logger.warning(f"Grounding DINO detection failed: {e}")
        
        # Apply NMS to merge overlapping detections
        all_detections = self._nms_merge(all_detections, iou_threshold=0.5)
        
        return all_detections
    
    def _nms_merge(
        self,
        detections: list[dict],
        iou_threshold: float = 0.5,
    ) -> list[dict]:
        """Apply NMS to merge overlapping detections."""
        if not detections:
            return []
        
        # Sort by confidence
        detections = sorted(detections, key=lambda d: d["confidence"], reverse=True)
        
        kept = []
        suppressed = set()
        
        for i, det in enumerate(detections):
            if i in suppressed:
                continue
            
            kept.append(det)
            
            for j in range(i + 1, len(detections)):
                if j in suppressed:
                    continue
                
                iou = self._compute_iou(det["bbox"], detections[j]["bbox"])
                if iou > iou_threshold:
                    # Keep higher confidence or prefer Grounding DINO for same object
                    suppressed.add(j)
        
        return kept
    
    def _compute_iou(self, box1: list, box2: list) -> float:
        """Compute IoU between two boxes."""
        x1 = max(box1[0], box2[0])
        y1 = max(box1[1], box2[1])
        x2 = min(box1[2], box2[2])
        y2 = min(box1[3], box2[3])
        
        if x2 <= x1 or y2 <= y1:
            return 0.0
        
        intersection = (x2 - x1) * (y2 - y1)
        area1 = (box1[2] - box1[0]) * (box1[3] - box1[1])
        area2 = (box2[2] - box2[0]) * (box2[3] - box2[1])
        union = area1 + area2 - intersection
        
        return intersection / union if union > 0 else 0.0
