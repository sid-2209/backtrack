"""
Object Detection Integration

YOLO-World based object detection for VLM memory.
"""

from dataclasses import dataclass, field
from typing import Optional
import logging

from PIL import Image
import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class DetectedObject:
    """Detected object with bounding box and embedding."""
    
    label: str
    confidence: float
    bbox: dict  # {x, y, width, height}
    embedding: Optional[np.ndarray] = None
    attributes: dict = field(default_factory=dict)
    
    @property
    def area(self) -> float:
        return self.bbox["width"] * self.bbox["height"]
    
    @property
    def center(self) -> tuple[float, float]:
        return (
            self.bbox["x"] + self.bbox["width"] / 2,
            self.bbox["y"] + self.bbox["height"] / 2,
        )


class ObjectDetector:
    """
    YOLO-World based open-vocabulary object detector.
    
    Features:
    - Open-vocabulary detection (any object class)
    - Configurable confidence thresholds
    - Per-object cropping for embedding
    """
    
    def __init__(
        self,
        model_name: str = "yolov8x-worldv2.pt",
        confidence_threshold: float = 0.3,
        max_objects: int = 50,
        device: str = "cuda",
    ):
        self.model_name = model_name
        self.confidence_threshold = confidence_threshold
        self.max_objects = max_objects
        self.device = device
        self._model = None
    
    def _load_model(self):
        """Lazy load YOLO model."""
        if self._model is not None:
            return
        
        try:
            from ultralytics import YOLO
            logger.info(f"Loading YOLO model: {self.model_name}")
            self._model = YOLO(self.model_name)
            logger.info("YOLO model loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load YOLO model: {e}")
            raise
    
    def detect(
        self,
        image: Image.Image,
        custom_classes: Optional[list[str]] = None,
    ) -> list[DetectedObject]:
        """
        Detect objects in image.
        
        Args:
            image: PIL Image to process
            custom_classes: Optional specific classes to detect
        
        Returns:
            List of detected objects with bounding boxes
        """
        self._load_model()
        
        # Run detection
        results = self._model(image, verbose=False)
        
        objects = []
        for result in results:
            boxes = result.boxes
            for i in range(min(len(boxes), self.max_objects)):
                conf = float(boxes.conf[i])
                if conf < self.confidence_threshold:
                    continue
                
                box = boxes.xyxy[i].cpu().numpy()
                label = result.names[int(boxes.cls[i])]
                
                # Filter by custom classes if specified
                if custom_classes and label.lower() not in [c.lower() for c in custom_classes]:
                    continue
                
                objects.append(DetectedObject(
                    label=label,
                    confidence=conf,
                    bbox={
                        "x": float(box[0]),
                        "y": float(box[1]),
                        "width": float(box[2] - box[0]),
                        "height": float(box[3] - box[1]),
                    },
                ))
        
        # Sort by confidence
        objects.sort(key=lambda o: o.confidence, reverse=True)
        return objects[:self.max_objects]
    
    def detect_and_crop(
        self,
        image: Image.Image,
        padding: float = 0.1,
    ) -> list[tuple[DetectedObject, Image.Image]]:
        """
        Detect objects and crop them from the image.
        
        Args:
            image: PIL Image to process
            padding: Padding ratio around bounding box
        
        Returns:
            List of (object, cropped_image) tuples
        """
        objects = self.detect(image)
        width, height = image.size
        
        results = []
        for obj in objects:
            # Calculate padded bounding box
            pad_w = obj.bbox["width"] * padding
            pad_h = obj.bbox["height"] * padding
            
            x1 = max(0, obj.bbox["x"] - pad_w)
            y1 = max(0, obj.bbox["y"] - pad_h)
            x2 = min(width, obj.bbox["x"] + obj.bbox["width"] + pad_w)
            y2 = min(height, obj.bbox["y"] + obj.bbox["height"] + pad_h)
            
            cropped = image.crop((int(x1), int(y1), int(x2), int(y2)))
            results.append((obj, cropped))
        
        return results


class TextRegionDetector:
    """
    OCR-based text region detector.
    
    Uses EasyOCR to detect text regions for text-in-image understanding.
    """
    
    def __init__(
        self,
        languages: list[str] = ["en"],
        confidence_threshold: float = 0.3,
    ):
        self.languages = languages
        self.confidence_threshold = confidence_threshold
        self._reader = None
    
    def _load_reader(self):
        """Lazy load OCR reader."""
        if self._reader is not None:
            return
        
        try:
            import easyocr
            logger.info(f"Loading EasyOCR: {self.languages}")
            self._reader = easyocr.Reader(self.languages, gpu=True)
            logger.info("EasyOCR loaded successfully")
        except ImportError:
            logger.warning("EasyOCR not installed, text detection disabled")
            self._reader = None
        except Exception as e:
            logger.warning(f"Failed to load EasyOCR: {e}")
            self._reader = None
    
    def detect(self, image: Image.Image) -> list[DetectedObject]:
        """
        Detect text regions in image.
        
        Returns:
            List of text regions as DetectedObject
        """
        self._load_reader()
        
        if self._reader is None:
            return []
        
        import numpy as np
        image_np = np.array(image)
        
        try:
            results = self._reader.readtext(image_np)
        except Exception as e:
            logger.warning(f"OCR failed: {e}")
            return []
        
        objects = []
        for bbox_points, text, conf in results:
            if conf < self.confidence_threshold:
                continue
            
            # Convert polygon to bounding box
            x_coords = [p[0] for p in bbox_points]
            y_coords = [p[1] for p in bbox_points]
            
            objects.append(DetectedObject(
                label="text",
                confidence=conf,
                bbox={
                    "x": min(x_coords),
                    "y": min(y_coords),
                    "width": max(x_coords) - min(x_coords),
                    "height": max(y_coords) - min(y_coords),
                },
                attributes={"text_content": text},
            ))
        
        return objects
