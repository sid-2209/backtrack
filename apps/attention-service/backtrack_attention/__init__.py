"""
Backtrack Attention Service - Attention tracking and saliency detection.

This service provides attention-aware visual memory by tracking what users
look at, detecting salient regions, and prioritizing memory based on attention.
"""

from __future__ import annotations

import asyncio
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Optional, Tuple
from collections import defaultdict

import numpy as np

logger = logging.getLogger(__name__)


class AttentionSource(Enum):
    """Source of attention data."""
    GAZE_TRACKER = "gaze_tracker"  # Eye tracking hardware
    MOUSE_POSITION = "mouse_position"  # Mouse cursor
    TOUCH = "touch"  # Touch screen
    HEAD_POSE = "head_pose"  # Head tracking
    SALIENCY_MODEL = "saliency_model"  # AI-predicted saliency
    EXPLICIT_SELECTION = "explicit_selection"  # User selection
    INFERRED = "inferred"  # Inferred from context


class AttentionType(Enum):
    """Type of attention event."""
    FIXATION = "fixation"  # Sustained focus on point
    SACCADE = "saccade"  # Quick eye movement
    SMOOTH_PURSUIT = "smooth_pursuit"  # Following moving object
    BLINK = "blink"  # Blink event
    DWELL = "dwell"  # Extended attention
    GLANCE = "glance"  # Brief attention


@dataclass
class GazePoint:
    """Single gaze point measurement."""
    
    x: float  # Normalized x coordinate (0-1)
    y: float  # Normalized y coordinate (0-1)
    timestamp: datetime
    confidence: float = 1.0  # Tracking confidence
    pupil_diameter: Optional[float] = None  # mm
    source: AttentionSource = AttentionSource.GAZE_TRACKER
    
    def to_pixel(self, width: int, height: int) -> Tuple[int, int]:
        """Convert to pixel coordinates."""
        return int(self.x * width), int(self.y * height)


@dataclass
class Fixation:
    """A fixation is sustained visual attention on a point."""
    
    x: float  # Center x (normalized)
    y: float  # Center y (normalized)
    start_time: datetime
    duration_ms: float
    dispersion: float  # Spatial spread of gaze points
    points: list[GazePoint] = field(default_factory=list)
    
    @property
    def end_time(self) -> datetime:
        """Get fixation end time."""
        return self.start_time + timedelta(milliseconds=self.duration_ms)
    
    @property
    def is_long(self) -> bool:
        """Check if this is a long fixation (>300ms)."""
        return self.duration_ms > 300


@dataclass
class AttentionRegion:
    """Region of interest based on attention."""
    
    x: float  # Top-left x (normalized)
    y: float  # Top-left y (normalized)
    width: float
    height: float
    attention_score: float  # 0-1 importance
    fixation_count: int
    total_dwell_time_ms: float
    first_fixation_time: Optional[datetime] = None
    last_fixation_time: Optional[datetime] = None
    
    @property
    def center(self) -> Tuple[float, float]:
        """Get region center."""
        return self.x + self.width / 2, self.y + self.height / 2
    
    @property
    def area(self) -> float:
        """Get region area."""
        return self.width * self.height
    
    def contains(self, x: float, y: float) -> bool:
        """Check if point is within region."""
        return (self.x <= x <= self.x + self.width and 
                self.y <= y <= self.y + self.height)


@dataclass
class SaliencyMap:
    """Saliency map indicating visually important regions."""
    
    data: np.ndarray  # 2D array of saliency values (0-1)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    model_name: str = "default"
    
    @property
    def shape(self) -> Tuple[int, int]:
        """Get map dimensions."""
        return self.data.shape
    
    def get_top_regions(
        self,
        n: int = 5,
        min_area: float = 0.01,
    ) -> list[AttentionRegion]:
        """Extract top N salient regions."""
        # Simple blob detection
        threshold = np.percentile(self.data, 90)
        binary = (self.data > threshold).astype(np.uint8)
        
        # Find connected components (simplified)
        regions = []
        visited = np.zeros_like(binary, dtype=bool)
        
        for i in range(binary.shape[0]):
            for j in range(binary.shape[1]):
                if binary[i, j] and not visited[i, j]:
                    # Flood fill to find region
                    region_points = []
                    stack = [(i, j)]
                    while stack:
                        y, x = stack.pop()
                        if (0 <= y < binary.shape[0] and 
                            0 <= x < binary.shape[1] and
                            binary[y, x] and not visited[y, x]):
                            visited[y, x] = True
                            region_points.append((y, x))
                            stack.extend([
                                (y-1, x), (y+1, x),
                                (y, x-1), (y, x+1)
                            ])
                    
                    if len(region_points) >= min_area * binary.size:
                        ys, xs = zip(*region_points)
                        h, w = self.data.shape
                        region = AttentionRegion(
                            x=min(xs) / w,
                            y=min(ys) / h,
                            width=(max(xs) - min(xs) + 1) / w,
                            height=(max(ys) - min(ys) + 1) / h,
                            attention_score=float(np.mean([
                                self.data[p[0], p[1]] for p in region_points
                            ])),
                            fixation_count=0,
                            total_dwell_time_ms=0,
                        )
                        regions.append(region)
        
        # Sort by attention score
        regions.sort(key=lambda r: r.attention_score, reverse=True)
        return regions[:n]
    
    def blend_with_image(
        self,
        image: np.ndarray,
        alpha: float = 0.5,
        colormap: str = "jet",
    ) -> np.ndarray:
        """Overlay saliency map on image."""
        # Resize saliency map to match image
        from PIL import Image as PILImage
        
        h, w = image.shape[:2]
        saliency_resized = np.array(
            PILImage.fromarray((self.data * 255).astype(np.uint8)).resize(
                (w, h), PILImage.Resampling.BILINEAR
            )
        ) / 255.0
        
        # Apply colormap
        colored = np.zeros((h, w, 3), dtype=np.float32)
        colored[:, :, 0] = saliency_resized  # Red channel
        colored[:, :, 2] = 1 - saliency_resized  # Blue channel
        
        # Blend
        image_float = image.astype(np.float32) / 255.0
        blended = alpha * colored + (1 - alpha) * image_float
        
        return (blended * 255).astype(np.uint8)


class FixationDetector:
    """Detect fixations from gaze data stream."""
    
    def __init__(
        self,
        dispersion_threshold: float = 0.02,  # 2% of screen
        duration_threshold_ms: float = 100,  # Minimum fixation duration
        window_size: int = 10,
    ):
        self.dispersion_threshold = dispersion_threshold
        self.duration_threshold_ms = duration_threshold_ms
        self.window_size = window_size
        self._buffer: list[GazePoint] = []
    
    def process(self, point: GazePoint) -> Optional[Fixation]:
        """Process a gaze point and detect fixations."""
        self._buffer.append(point)
        
        # Keep buffer size manageable
        if len(self._buffer) > self.window_size * 10:
            self._buffer = self._buffer[-self.window_size * 5:]
        
        # Check for fixation
        if len(self._buffer) >= self.window_size:
            return self._check_fixation()
        
        return None
    
    def _check_fixation(self) -> Optional[Fixation]:
        """Check if current buffer contains a fixation."""
        window = self._buffer[-self.window_size:]
        
        # Calculate dispersion
        xs = [p.x for p in window]
        ys = [p.y for p in window]
        dispersion = max(max(xs) - min(xs), max(ys) - min(ys))
        
        if dispersion > self.dispersion_threshold:
            return None
        
        # Calculate duration
        duration_ms = (
            window[-1].timestamp - window[0].timestamp
        ).total_seconds() * 1000
        
        if duration_ms < self.duration_threshold_ms:
            return None
        
        # Create fixation
        center_x = np.mean(xs)
        center_y = np.mean(ys)
        
        fixation = Fixation(
            x=center_x,
            y=center_y,
            start_time=window[0].timestamp,
            duration_ms=duration_ms,
            dispersion=dispersion,
            points=window.copy(),
        )
        
        # Clear processed points
        self._buffer = self._buffer[-3:]
        
        return fixation
    
    def reset(self) -> None:
        """Reset detector state."""
        self._buffer.clear()


class SaliencyModel(ABC):
    """Abstract base class for saliency models."""
    
    @abstractmethod
    async def predict(self, image: np.ndarray) -> SaliencyMap:
        """Predict saliency map for image."""
        pass


class CenterBiasSaliency(SaliencyModel):
    """Simple center bias saliency model."""
    
    def __init__(self, sigma: float = 0.3):
        self.sigma = sigma
    
    async def predict(self, image: np.ndarray) -> SaliencyMap:
        """Generate center-biased saliency."""
        h, w = image.shape[:2]
        
        # Create center bias
        y, x = np.ogrid[:h, :w]
        cy, cx = h / 2, w / 2
        
        # Gaussian centered on image
        saliency = np.exp(-(
            ((x - cx) / (w * self.sigma)) ** 2 +
            ((y - cy) / (h * self.sigma)) ** 2
        ))
        
        # Normalize
        saliency = (saliency - saliency.min()) / (saliency.max() - saliency.min() + 1e-8)
        
        return SaliencyMap(
            data=saliency.astype(np.float32),
            model_name="center_bias",
        )


class IttiKochSaliency(SaliencyModel):
    """Simplified Itti-Koch bottom-up saliency model."""
    
    def __init__(self, scales: list[int] = None):
        self.scales = scales or [2, 4, 8]
    
    async def predict(self, image: np.ndarray) -> SaliencyMap:
        """Compute bottom-up saliency."""
        # Convert to float
        img = image.astype(np.float32) / 255.0
        
        # Extract channels
        if img.ndim == 3:
            intensity = np.mean(img, axis=2)
            r, g, b = img[:, :, 0], img[:, :, 1], img[:, :, 2]
        else:
            intensity = img
            r = g = b = intensity
        
        # Color opponent channels
        rg = r - g
        by = b - (r + g) / 2
        
        # Multi-scale feature maps
        saliency = np.zeros_like(intensity)
        
        for scale in self.scales:
            # Downsample
            from PIL import Image as PILImage
            
            h, w = intensity.shape
            small_h, small_w = h // scale, w // scale
            
            intensity_small = np.array(
                PILImage.fromarray((intensity * 255).astype(np.uint8)).resize(
                    (small_w, small_h), PILImage.Resampling.BILINEAR
                )
            ) / 255.0
            
            # Center-surround (simplified)
            center = intensity_small
            surround = np.roll(intensity_small, 1, axis=0) / 4
            surround += np.roll(intensity_small, -1, axis=0) / 4
            surround += np.roll(intensity_small, 1, axis=1) / 4
            surround += np.roll(intensity_small, -1, axis=1) / 4
            
            cs = np.abs(center - surround)
            
            # Upsample and add
            cs_full = np.array(
                PILImage.fromarray((cs * 255).astype(np.uint8)).resize(
                    (w, h), PILImage.Resampling.BILINEAR
                )
            ) / 255.0
            
            saliency += cs_full
        
        # Normalize
        saliency = saliency / len(self.scales)
        saliency = (saliency - saliency.min()) / (saliency.max() - saliency.min() + 1e-8)
        
        return SaliencyMap(
            data=saliency.astype(np.float32),
            model_name="itti_koch",
        )


class DeepSaliency(SaliencyModel):
    """Deep learning-based saliency model (placeholder for actual implementation)."""
    
    def __init__(self, model_path: Optional[str] = None):
        self.model_path = model_path
        self._model = None
    
    async def load(self) -> None:
        """Load model weights."""
        # Placeholder - would load actual model
        logger.info("Loading deep saliency model...")
    
    async def predict(self, image: np.ndarray) -> SaliencyMap:
        """Predict saliency using deep model."""
        # Fallback to Itti-Koch for now
        fallback = IttiKochSaliency()
        return await fallback.predict(image)


@dataclass
class AttentionSession:
    """Tracks attention for a user session."""
    
    session_id: str
    user_id: Optional[str] = None
    start_time: datetime = field(default_factory=datetime.utcnow)
    
    # Collected data
    gaze_points: list[GazePoint] = field(default_factory=list)
    fixations: list[Fixation] = field(default_factory=list)
    attention_regions: list[AttentionRegion] = field(default_factory=list)
    
    # Detectors
    _fixation_detector: FixationDetector = field(default_factory=FixationDetector)
    
    def add_gaze_point(self, point: GazePoint) -> Optional[Fixation]:
        """Add gaze point and potentially detect fixation."""
        self.gaze_points.append(point)
        
        fixation = self._fixation_detector.process(point)
        if fixation:
            self.fixations.append(fixation)
            self._update_attention_regions(fixation)
        
        return fixation
    
    def _update_attention_regions(self, fixation: Fixation) -> None:
        """Update attention regions based on new fixation."""
        # Find existing region containing fixation
        for region in self.attention_regions:
            if region.contains(fixation.x, fixation.y):
                region.fixation_count += 1
                region.total_dwell_time_ms += fixation.duration_ms
                region.last_fixation_time = fixation.end_time
                return
        
        # Create new region
        region = AttentionRegion(
            x=max(0, fixation.x - 0.05),
            y=max(0, fixation.y - 0.05),
            width=0.1,
            height=0.1,
            attention_score=min(fixation.duration_ms / 1000, 1.0),
            fixation_count=1,
            total_dwell_time_ms=fixation.duration_ms,
            first_fixation_time=fixation.start_time,
            last_fixation_time=fixation.end_time,
        )
        self.attention_regions.append(region)
    
    def get_attention_heatmap(
        self,
        resolution: Tuple[int, int] = (100, 100),
    ) -> np.ndarray:
        """Generate attention heatmap from gaze data."""
        h, w = resolution
        heatmap = np.zeros((h, w), dtype=np.float32)
        
        for point in self.gaze_points:
            x = int(point.x * (w - 1))
            y = int(point.y * (h - 1))
            if 0 <= x < w and 0 <= y < h:
                heatmap[y, x] += point.confidence
        
        # Gaussian blur for smoothing
        from scipy.ndimage import gaussian_filter
        heatmap = gaussian_filter(heatmap, sigma=2)
        
        # Normalize
        if heatmap.max() > 0:
            heatmap /= heatmap.max()
        
        return heatmap
    
    @property
    def duration_seconds(self) -> float:
        """Get session duration."""
        if not self.gaze_points:
            return 0.0
        return (
            self.gaze_points[-1].timestamp - self.start_time
        ).total_seconds()
    
    @property
    def fixation_rate(self) -> float:
        """Get fixations per second."""
        if self.duration_seconds > 0:
            return len(self.fixations) / self.duration_seconds
        return 0.0


class AttentionService:
    """Service for managing attention tracking and analysis."""
    
    def __init__(
        self,
        saliency_model: Optional[SaliencyModel] = None,
    ):
        self.saliency_model = saliency_model or IttiKochSaliency()
        self._sessions: dict[str, AttentionSession] = {}
    
    def create_session(
        self,
        session_id: str,
        user_id: Optional[str] = None,
    ) -> AttentionSession:
        """Create new attention tracking session."""
        session = AttentionSession(
            session_id=session_id,
            user_id=user_id,
        )
        self._sessions[session_id] = session
        return session
    
    def get_session(self, session_id: str) -> Optional[AttentionSession]:
        """Get existing session."""
        return self._sessions.get(session_id)
    
    def end_session(self, session_id: str) -> Optional[AttentionSession]:
        """End and return session data."""
        return self._sessions.pop(session_id, None)
    
    async def compute_saliency(self, image: np.ndarray) -> SaliencyMap:
        """Compute saliency map for image."""
        return await self.saliency_model.predict(image)
    
    def combine_attention(
        self,
        session: AttentionSession,
        saliency: SaliencyMap,
        gaze_weight: float = 0.7,
        saliency_weight: float = 0.3,
    ) -> np.ndarray:
        """Combine gaze attention with saliency."""
        # Get heatmap at same resolution as saliency
        gaze_heatmap = session.get_attention_heatmap(saliency.shape)
        
        # Combine
        combined = (
            gaze_weight * gaze_heatmap +
            saliency_weight * saliency.data
        )
        
        # Normalize
        combined = combined / combined.max() if combined.max() > 0 else combined
        
        return combined
    
    def prioritize_objects(
        self,
        objects: list[dict[str, Any]],
        session: AttentionSession,
        saliency: Optional[SaliencyMap] = None,
    ) -> list[dict[str, Any]]:
        """
        Prioritize objects based on attention.
        
        Each object should have 'bbox' key with [x, y, width, height].
        """
        if not session.gaze_points and saliency is None:
            return objects
        
        # Get attention map
        attention_map = session.get_attention_heatmap((100, 100))
        if saliency is not None:
            attention_map = self.combine_attention(session, saliency)
        
        # Score each object
        for obj in objects:
            if "bbox" not in obj:
                obj["attention_score"] = 0.5
                continue
            
            x, y, w, h = obj["bbox"]
            
            # Sample attention in object region
            h_map, w_map = attention_map.shape
            x1 = int(x * w_map)
            y1 = int(y * h_map)
            x2 = int((x + w) * w_map)
            y2 = int((y + h) * h_map)
            
            x1, x2 = max(0, x1), min(w_map, x2)
            y1, y2 = max(0, y1), min(h_map, y2)
            
            if x2 > x1 and y2 > y1:
                region = attention_map[y1:y2, x1:x2]
                obj["attention_score"] = float(np.mean(region))
            else:
                obj["attention_score"] = 0.0
        
        # Sort by attention score
        objects.sort(key=lambda o: o.get("attention_score", 0), reverse=True)
        
        return objects
    
    def get_attention_summary(self, session: AttentionSession) -> dict[str, Any]:
        """Get summary of attention data for session."""
        return {
            "session_id": session.session_id,
            "duration_seconds": session.duration_seconds,
            "total_gaze_points": len(session.gaze_points),
            "total_fixations": len(session.fixations),
            "fixation_rate": session.fixation_rate,
            "attention_regions": len(session.attention_regions),
            "long_fixations": sum(1 for f in session.fixations if f.is_long),
            "top_regions": [
                {
                    "x": r.x,
                    "y": r.y,
                    "width": r.width,
                    "height": r.height,
                    "attention_score": r.attention_score,
                    "fixation_count": r.fixation_count,
                    "dwell_time_ms": r.total_dwell_time_ms,
                }
                for r in sorted(
                    session.attention_regions,
                    key=lambda r: r.total_dwell_time_ms,
                    reverse=True,
                )[:5]
            ],
        }


__all__ = [
    # Enums
    "AttentionSource",
    "AttentionType",
    # Data classes
    "GazePoint",
    "Fixation",
    "AttentionRegion",
    "SaliencyMap",
    "AttentionSession",
    # Detectors
    "FixationDetector",
    # Saliency models
    "SaliencyModel",
    "CenterBiasSaliency",
    "IttiKochSaliency",
    "DeepSaliency",
    # Service
    "AttentionService",
]
