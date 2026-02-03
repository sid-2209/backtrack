"""
OCR Integration for Backtrack

Text extraction from images using PaddleOCR and EasyOCR
for comprehensive document and UI understanding.
"""

from dataclasses import dataclass, field
from typing import Optional, Union, Literal
from enum import Enum
import logging

import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)


class OCREngine(str, Enum):
    """Available OCR engines."""
    PADDLE = "paddle"
    EASY = "easy"
    AUTO = "auto"  # Try PaddleOCR first, fallback to EasyOCR


@dataclass
class TextRegion:
    """A detected text region in an image."""
    
    text: str
    confidence: float
    bbox: tuple[float, float, float, float]  # x1, y1, x2, y2 normalized [0,1]
    bbox_pixels: tuple[int, int, int, int]  # x1, y1, x2, y2 in pixels
    language: Optional[str] = None
    
    # Text properties
    is_title: bool = False
    is_paragraph: bool = False
    font_size_estimate: Optional[str] = None  # "small", "medium", "large"
    
    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "confidence": self.confidence,
            "bbox": list(self.bbox),
            "bbox_pixels": list(self.bbox_pixels),
            "language": self.language,
            "is_title": self.is_title,
            "is_paragraph": self.is_paragraph,
            "font_size_estimate": self.font_size_estimate,
        }


@dataclass
class OCRResult:
    """Result from OCR processing."""
    
    regions: list[TextRegion] = field(default_factory=list)
    full_text: str = ""
    image_size: tuple[int, int] = (0, 0)
    language_detected: Optional[str] = None
    engine_used: str = ""
    
    def to_dict(self) -> dict:
        return {
            "regions": [r.to_dict() for r in self.regions],
            "full_text": self.full_text,
            "image_size": list(self.image_size),
            "language_detected": self.language_detected,
            "engine_used": self.engine_used,
        }
    
    def get_text_in_region(
        self,
        x1: float, y1: float, x2: float, y2: float
    ) -> list[TextRegion]:
        """Get text regions within a bounding box (normalized coords)."""
        matching = []
        for region in self.regions:
            rx1, ry1, rx2, ry2 = region.bbox
            # Check if region center is within the query box
            cx = (rx1 + rx2) / 2
            cy = (ry1 + ry2) / 2
            if x1 <= cx <= x2 and y1 <= cy <= y2:
                matching.append(region)
        return matching


@dataclass
class OCRConfig:
    """Configuration for OCR processing."""
    
    engine: OCREngine = OCREngine.AUTO
    languages: list[str] = field(default_factory=lambda: ["en"])
    use_gpu: bool = True
    confidence_threshold: float = 0.5
    
    # PaddleOCR specific
    paddle_use_angle_cls: bool = True
    paddle_det_db_thresh: float = 0.3
    
    # EasyOCR specific
    easy_detail: int = 1
    easy_paragraph: bool = False
    
    # Post-processing
    merge_nearby_text: bool = True
    merge_distance_threshold: float = 0.02  # Normalized distance


class BacktrackOCR:
    """
    Multi-engine OCR for text extraction from images.
    
    Supports:
    - PaddleOCR: Fast, accurate, multi-language
    - EasyOCR: Good accuracy, easy setup
    
    Example:
        ocr = BacktrackOCR()
        
        result = ocr.extract_text(image)
        print(result.full_text)
        
        for region in result.regions:
            print(f"'{region.text}' at {region.bbox}")
    """
    
    def __init__(self, config: Optional[OCRConfig] = None):
        self.config = config or OCRConfig()
        self._paddle_ocr = None
        self._easy_ocr = None
        self._engine_available = {
            OCREngine.PADDLE: None,
            OCREngine.EASY: None,
        }
    
    def _init_paddle(self) -> bool:
        """Initialize PaddleOCR."""
        if self._engine_available[OCREngine.PADDLE] is not None:
            return self._engine_available[OCREngine.PADDLE]
        
        try:
            from paddleocr import PaddleOCR
            
            self._paddle_ocr = PaddleOCR(
                use_angle_cls=self.config.paddle_use_angle_cls,
                lang=self.config.languages[0] if self.config.languages else "en",
                use_gpu=self.config.use_gpu,
                det_db_thresh=self.config.paddle_det_db_thresh,
                show_log=False,
            )
            self._engine_available[OCREngine.PADDLE] = True
            logger.info("PaddleOCR initialized successfully")
            return True
            
        except ImportError:
            logger.warning(
                "PaddleOCR not installed. Install with: "
                "pip install paddlepaddle paddleocr"
            )
            self._engine_available[OCREngine.PADDLE] = False
            return False
        except Exception as e:
            logger.warning(f"Failed to initialize PaddleOCR: {e}")
            self._engine_available[OCREngine.PADDLE] = False
            return False
    
    def _init_easy(self) -> bool:
        """Initialize EasyOCR."""
        if self._engine_available[OCREngine.EASY] is not None:
            return self._engine_available[OCREngine.EASY]
        
        try:
            import easyocr
            
            self._easy_ocr = easyocr.Reader(
                self.config.languages,
                gpu=self.config.use_gpu,
            )
            self._engine_available[OCREngine.EASY] = True
            logger.info("EasyOCR initialized successfully")
            return True
            
        except ImportError:
            logger.warning(
                "EasyOCR not installed. Install with: pip install easyocr"
            )
            self._engine_available[OCREngine.EASY] = False
            return False
        except Exception as e:
            logger.warning(f"Failed to initialize EasyOCR: {e}")
            self._engine_available[OCREngine.EASY] = False
            return False
    
    def extract_text(
        self,
        image: Union[Image.Image, np.ndarray, str],
        engine: Optional[OCREngine] = None,
    ) -> OCRResult:
        """
        Extract text from an image.
        
        Args:
            image: PIL Image, numpy array, or file path
            engine: Specific engine to use (default: auto)
        
        Returns:
            OCRResult with detected text regions
        """
        engine = engine or self.config.engine
        
        # Load image
        if isinstance(image, str):
            image = Image.open(image)
        if isinstance(image, Image.Image):
            image_np = np.array(image.convert("RGB"))
        else:
            image_np = image
        
        h, w = image_np.shape[:2]
        
        # Try engines based on preference
        if engine == OCREngine.AUTO:
            if self._init_paddle():
                result = self._run_paddle(image_np, w, h)
            elif self._init_easy():
                result = self._run_easy(image_np, w, h)
            else:
                logger.error("No OCR engine available")
                return OCRResult(image_size=(w, h))
        elif engine == OCREngine.PADDLE:
            if not self._init_paddle():
                raise RuntimeError("PaddleOCR not available")
            result = self._run_paddle(image_np, w, h)
        elif engine == OCREngine.EASY:
            if not self._init_easy():
                raise RuntimeError("EasyOCR not available")
            result = self._run_easy(image_np, w, h)
        else:
            raise ValueError(f"Unknown engine: {engine}")
        
        # Post-process
        if self.config.merge_nearby_text:
            result = self._merge_nearby_regions(result)
        
        # Classify text regions
        result = self._classify_regions(result)
        
        # Build full text
        result.full_text = self._build_full_text(result)
        
        return result
    
    def _run_paddle(self, image: np.ndarray, w: int, h: int) -> OCRResult:
        """Run PaddleOCR on image."""
        results = self._paddle_ocr.ocr(image, cls=True)
        
        regions = []
        for line in results:
            if line is None:
                continue
            for item in line:
                bbox_points, (text, confidence) = item
                
                if confidence < self.config.confidence_threshold:
                    continue
                
                # Convert polygon to bbox
                xs = [p[0] for p in bbox_points]
                ys = [p[1] for p in bbox_points]
                x1, x2 = min(xs), max(xs)
                y1, y2 = min(ys), max(ys)
                
                regions.append(TextRegion(
                    text=text,
                    confidence=float(confidence),
                    bbox=(x1/w, y1/h, x2/w, y2/h),
                    bbox_pixels=(int(x1), int(y1), int(x2), int(y2)),
                ))
        
        return OCRResult(
            regions=regions,
            image_size=(w, h),
            engine_used="paddleocr",
        )
    
    def _run_easy(self, image: np.ndarray, w: int, h: int) -> OCRResult:
        """Run EasyOCR on image."""
        results = self._easy_ocr.readtext(
            image,
            detail=self.config.easy_detail,
            paragraph=self.config.easy_paragraph,
        )
        
        regions = []
        for item in results:
            bbox_points, text, confidence = item
            
            if confidence < self.config.confidence_threshold:
                continue
            
            # Convert polygon to bbox
            xs = [p[0] for p in bbox_points]
            ys = [p[1] for p in bbox_points]
            x1, x2 = min(xs), max(xs)
            y1, y2 = min(ys), max(ys)
            
            regions.append(TextRegion(
                text=text,
                confidence=float(confidence),
                bbox=(x1/w, y1/h, x2/w, y2/h),
                bbox_pixels=(int(x1), int(y1), int(x2), int(y2)),
            ))
        
        return OCRResult(
            regions=regions,
            image_size=(w, h),
            engine_used="easyocr",
        )
    
    def _merge_nearby_regions(self, result: OCRResult) -> OCRResult:
        """Merge text regions that are close together horizontally."""
        if not result.regions:
            return result
        
        # Sort by y position then x position
        sorted_regions = sorted(
            result.regions,
            key=lambda r: (r.bbox[1], r.bbox[0])
        )
        
        merged = []
        current_line = [sorted_regions[0]]
        
        for region in sorted_regions[1:]:
            prev = current_line[-1]
            
            # Check if on same line (similar y)
            y_overlap = (
                abs(region.bbox[1] - prev.bbox[1]) < self.config.merge_distance_threshold
            )
            
            # Check if close horizontally
            x_close = (
                region.bbox[0] - prev.bbox[2] < self.config.merge_distance_threshold * 3
            )
            
            if y_overlap and x_close:
                current_line.append(region)
            else:
                # Merge current line
                if len(current_line) > 1:
                    merged.append(self._merge_regions(current_line, result.image_size))
                else:
                    merged.append(current_line[0])
                current_line = [region]
        
        # Don't forget last line
        if len(current_line) > 1:
            merged.append(self._merge_regions(current_line, result.image_size))
        else:
            merged.append(current_line[0])
        
        result.regions = merged
        return result
    
    def _merge_regions(
        self,
        regions: list[TextRegion],
        image_size: tuple[int, int]
    ) -> TextRegion:
        """Merge multiple regions into one."""
        w, h = image_size
        
        # Combine text
        text = " ".join(r.text for r in regions)
        
        # Combine bboxes
        x1 = min(r.bbox[0] for r in regions)
        y1 = min(r.bbox[1] for r in regions)
        x2 = max(r.bbox[2] for r in regions)
        y2 = max(r.bbox[3] for r in regions)
        
        # Average confidence
        confidence = sum(r.confidence for r in regions) / len(regions)
        
        return TextRegion(
            text=text,
            confidence=confidence,
            bbox=(x1, y1, x2, y2),
            bbox_pixels=(int(x1*w), int(y1*h), int(x2*w), int(y2*h)),
        )
    
    def _classify_regions(self, result: OCRResult) -> OCRResult:
        """Classify text regions as title, paragraph, etc."""
        if not result.regions:
            return result
        
        # Calculate average height
        heights = [r.bbox[3] - r.bbox[1] for r in result.regions]
        avg_height = sum(heights) / len(heights)
        
        for i, region in enumerate(result.regions):
            height = region.bbox[3] - region.bbox[1]
            
            # Estimate font size
            if height > avg_height * 1.5:
                region.font_size_estimate = "large"
                region.is_title = True
            elif height < avg_height * 0.7:
                region.font_size_estimate = "small"
            else:
                region.font_size_estimate = "medium"
            
            # Check if paragraph (long text)
            if len(region.text) > 100:
                region.is_paragraph = True
        
        return result
    
    def _build_full_text(self, result: OCRResult) -> str:
        """Build full text from regions in reading order."""
        if not result.regions:
            return ""
        
        # Sort by y then x for reading order
        sorted_regions = sorted(
            result.regions,
            key=lambda r: (r.bbox[1], r.bbox[0])
        )
        
        lines = []
        current_y = sorted_regions[0].bbox[1]
        current_line = []
        
        for region in sorted_regions:
            if abs(region.bbox[1] - current_y) > 0.02:  # New line
                if current_line:
                    lines.append(" ".join(r.text for r in current_line))
                current_line = [region]
                current_y = region.bbox[1]
            else:
                current_line.append(region)
        
        if current_line:
            lines.append(" ".join(r.text for r in current_line))
        
        return "\n".join(lines)


class DocumentOCR(BacktrackOCR):
    """
    Specialized OCR for document images.
    
    Optimized for:
    - Multi-column layouts
    - Tables and forms
    - Headers and footers
    """
    
    def __init__(self, config: Optional[OCRConfig] = None):
        config = config or OCRConfig()
        config.merge_nearby_text = True
        super().__init__(config)
    
    def extract_document(
        self,
        image: Union[Image.Image, np.ndarray, str],
    ) -> dict:
        """
        Extract structured content from a document image.
        
        Returns:
            Dictionary with title, headers, paragraphs, tables
        """
        result = self.extract_text(image)
        
        # Organize by type
        titles = [r for r in result.regions if r.is_title]
        paragraphs = [r for r in result.regions if r.is_paragraph]
        other = [r for r in result.regions if not r.is_title and not r.is_paragraph]
        
        return {
            "full_text": result.full_text,
            "titles": [t.text for t in titles],
            "paragraphs": [p.text for p in paragraphs],
            "other_text": [o.text for o in other],
            "regions": result.to_dict()["regions"],
        }


class UIOCR(BacktrackOCR):
    """
    Specialized OCR for UI screenshots.
    
    Optimized for:
    - Button labels
    - Menu items
    - Form fields
    - Error messages
    """
    
    def __init__(self, config: Optional[OCRConfig] = None):
        config = config or OCRConfig()
        config.confidence_threshold = 0.3  # Lower threshold for UI text
        super().__init__(config)
    
    def extract_ui_elements(
        self,
        image: Union[Image.Image, np.ndarray, str],
    ) -> dict:
        """
        Extract UI text elements from a screenshot.
        
        Returns:
            Dictionary with buttons, labels, inputs, etc.
        """
        result = self.extract_text(image)
        
        buttons = []
        labels = []
        inputs = []
        errors = []
        
        for region in result.regions:
            text_lower = region.text.lower()
            
            # Classify by common UI patterns
            if any(kw in text_lower for kw in ["click", "submit", "save", "cancel", "ok", "yes", "no"]):
                buttons.append(region)
            elif any(kw in text_lower for kw in ["error", "failed", "invalid", "warning"]):
                errors.append(region)
            elif region.font_size_estimate == "small":
                labels.append(region)
            else:
                inputs.append(region)
        
        return {
            "full_text": result.full_text,
            "buttons": [{"text": b.text, "bbox": b.bbox} for b in buttons],
            "labels": [{"text": l.text, "bbox": l.bbox} for l in labels],
            "inputs": [{"text": i.text, "bbox": i.bbox} for i in inputs],
            "errors": [{"text": e.text, "bbox": e.bbox} for e in errors],
            "all_regions": result.to_dict()["regions"],
        }
