"""
Backtrack Video Service - Video processing and frame extraction.

This service handles video ingestion, frame extraction, keyframe detection,
and temporal analysis for building visual memory from video sources.
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import logging
import os
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, AsyncIterator, Callable, Optional, Tuple
from contextlib import asynccontextmanager

import numpy as np

try:
    from PIL import Image
except ImportError:
    Image = None

logger = logging.getLogger(__name__)


class VideoFormat(Enum):
    """Supported video formats."""
    MP4 = "mp4"
    AVI = "avi"
    MOV = "mov"
    MKV = "mkv"
    WEBM = "webm"
    FLV = "flv"
    WMV = "wmv"


class ExtractionStrategy(Enum):
    """Frame extraction strategies."""
    ALL = "all"  # Extract all frames
    INTERVAL = "interval"  # Extract every N frames
    KEYFRAME = "keyframe"  # Extract keyframes only
    SCENE_CHANGE = "scene_change"  # Extract on scene changes
    MOTION = "motion"  # Extract on significant motion
    COMBINED = "combined"  # Combine multiple strategies


@dataclass
class VideoMetadata:
    """Video file metadata."""
    
    file_path: str
    format: VideoFormat
    duration_seconds: float
    fps: float
    total_frames: int
    width: int
    height: int
    codec: str
    bitrate_kbps: int
    has_audio: bool
    file_size_bytes: int
    created_at: Optional[datetime] = None
    
    @property
    def aspect_ratio(self) -> float:
        """Calculate aspect ratio."""
        if self.height > 0:
            return self.width / self.height
        return 0.0
    
    @property
    def resolution(self) -> str:
        """Get resolution string."""
        return f"{self.width}x{self.height}"
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "file_path": self.file_path,
            "format": self.format.value,
            "duration_seconds": self.duration_seconds,
            "fps": self.fps,
            "total_frames": self.total_frames,
            "width": self.width,
            "height": self.height,
            "codec": self.codec,
            "bitrate_kbps": self.bitrate_kbps,
            "has_audio": self.has_audio,
            "file_size_bytes": self.file_size_bytes,
            "aspect_ratio": self.aspect_ratio,
            "resolution": self.resolution,
        }


@dataclass
class Frame:
    """Extracted video frame."""
    
    frame_number: int
    timestamp_seconds: float
    image: np.ndarray
    is_keyframe: bool = False
    scene_change_score: float = 0.0
    motion_score: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)
    
    @property
    def shape(self) -> Tuple[int, int, int]:
        """Get image shape (H, W, C)."""
        return self.image.shape
    
    @property
    def timestamp_formatted(self) -> str:
        """Get formatted timestamp."""
        td = timedelta(seconds=self.timestamp_seconds)
        hours, remainder = divmod(td.seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{td.microseconds // 1000:03d}"
    
    def to_pil(self) -> "Image.Image":
        """Convert to PIL Image."""
        if Image is None:
            raise ImportError("PIL not installed")
        return Image.fromarray(self.image)
    
    def to_bytes(self, format: str = "JPEG", quality: int = 85) -> bytes:
        """Convert to bytes."""
        if Image is None:
            raise ImportError("PIL not installed")
        pil_image = self.to_pil()
        buffer = io.BytesIO()
        pil_image.save(buffer, format=format, quality=quality)
        return buffer.getvalue()


@dataclass
class ExtractionConfig:
    """Configuration for frame extraction."""
    
    strategy: ExtractionStrategy = ExtractionStrategy.INTERVAL
    
    # Interval settings
    interval_frames: int = 30  # Extract every N frames
    interval_seconds: Optional[float] = None  # Or every N seconds
    
    # Scene change detection
    scene_threshold: float = 0.3  # Scene change threshold (0-1)
    min_scene_length: float = 1.0  # Minimum seconds between scene changes
    
    # Motion detection
    motion_threshold: float = 0.1  # Motion threshold (0-1)
    motion_window: int = 5  # Frames to compare for motion
    
    # Output settings
    max_frames: Optional[int] = None  # Maximum frames to extract
    start_time: float = 0.0  # Start time in seconds
    end_time: Optional[float] = None  # End time in seconds
    
    # Image settings
    output_width: Optional[int] = None  # Resize width (None = original)
    output_height: Optional[int] = None  # Resize height (None = original)
    maintain_aspect_ratio: bool = True
    output_format: str = "RGB"  # RGB, BGR, GRAY
    
    # Processing settings
    skip_duplicate_frames: bool = True
    duplicate_threshold: float = 0.99  # Similarity threshold for duplicates


@dataclass
class ExtractionResult:
    """Result of video frame extraction."""
    
    video_metadata: VideoMetadata
    frames: list[Frame]
    extraction_time_seconds: float
    
    # Statistics
    total_frames_processed: int = 0
    frames_extracted: int = 0
    keyframes_detected: int = 0
    scene_changes_detected: int = 0
    duplicates_skipped: int = 0
    
    @property
    def extraction_rate(self) -> float:
        """Frames extracted per second of video."""
        if self.video_metadata.duration_seconds > 0:
            return self.frames_extracted / self.video_metadata.duration_seconds
        return 0.0
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "video_metadata": self.video_metadata.to_dict(),
            "frames_extracted": self.frames_extracted,
            "total_frames_processed": self.total_frames_processed,
            "keyframes_detected": self.keyframes_detected,
            "scene_changes_detected": self.scene_changes_detected,
            "duplicates_skipped": self.duplicates_skipped,
            "extraction_time_seconds": self.extraction_time_seconds,
            "extraction_rate": self.extraction_rate,
        }


class VideoDecoder:
    """Base video decoder interface."""
    
    def __init__(self, file_path: str):
        self.file_path = file_path
        self._is_open = False
    
    async def open(self) -> VideoMetadata:
        """Open video file and return metadata."""
        raise NotImplementedError
    
    async def read_frame(self, frame_number: int) -> Optional[np.ndarray]:
        """Read a specific frame."""
        raise NotImplementedError
    
    async def read_frames(
        self,
        start: int = 0,
        end: Optional[int] = None,
        step: int = 1,
    ) -> AsyncIterator[Tuple[int, np.ndarray]]:
        """Read a range of frames."""
        raise NotImplementedError
    
    async def close(self) -> None:
        """Close video file."""
        raise NotImplementedError
    
    async def __aenter__(self):
        await self.open()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()


class OpenCVDecoder(VideoDecoder):
    """OpenCV-based video decoder."""
    
    def __init__(self, file_path: str):
        super().__init__(file_path)
        self._cap = None
        self._metadata: Optional[VideoMetadata] = None
    
    async def open(self) -> VideoMetadata:
        """Open video with OpenCV."""
        try:
            import cv2
        except ImportError:
            raise ImportError("opencv-python not installed. Run: pip install opencv-python")
        
        self._cap = cv2.VideoCapture(self.file_path)
        if not self._cap.isOpened():
            raise ValueError(f"Failed to open video: {self.file_path}")
        
        # Extract metadata
        fps = self._cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(self._cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        codec_int = int(self._cap.get(cv2.CAP_PROP_FOURCC))
        codec = "".join([chr((codec_int >> 8 * i) & 0xFF) for i in range(4)])
        
        # Determine format
        ext = Path(self.file_path).suffix.lower().lstrip(".")
        try:
            format = VideoFormat(ext)
        except ValueError:
            format = VideoFormat.MP4
        
        file_size = os.path.getsize(self.file_path)
        duration = total_frames / fps if fps > 0 else 0
        bitrate = int((file_size * 8) / duration / 1000) if duration > 0 else 0
        
        self._metadata = VideoMetadata(
            file_path=self.file_path,
            format=format,
            duration_seconds=duration,
            fps=fps,
            total_frames=total_frames,
            width=width,
            height=height,
            codec=codec,
            bitrate_kbps=bitrate,
            has_audio=False,  # OpenCV doesn't handle audio
            file_size_bytes=file_size,
        )
        
        self._is_open = True
        return self._metadata
    
    async def read_frame(self, frame_number: int) -> Optional[np.ndarray]:
        """Read a specific frame."""
        import cv2
        
        if not self._is_open or self._cap is None:
            raise RuntimeError("Video not opened")
        
        self._cap.set(cv2.CAP_PROP_POS_FRAMES, frame_number)
        ret, frame = self._cap.read()
        
        if not ret:
            return None
        
        # Convert BGR to RGB
        return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    
    async def read_frames(
        self,
        start: int = 0,
        end: Optional[int] = None,
        step: int = 1,
    ) -> AsyncIterator[Tuple[int, np.ndarray]]:
        """Read a range of frames."""
        import cv2
        
        if not self._is_open or self._cap is None:
            raise RuntimeError("Video not opened")
        
        if end is None:
            end = self._metadata.total_frames
        
        self._cap.set(cv2.CAP_PROP_POS_FRAMES, start)
        
        for frame_num in range(start, end, step):
            if step > 1:
                self._cap.set(cv2.CAP_PROP_POS_FRAMES, frame_num)
            
            ret, frame = self._cap.read()
            if not ret:
                break
            
            # Convert BGR to RGB
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            yield frame_num, frame_rgb
            
            # Allow async context switch
            await asyncio.sleep(0)
    
    async def close(self) -> None:
        """Close video file."""
        if self._cap is not None:
            self._cap.release()
            self._cap = None
        self._is_open = False


class SceneChangeDetector:
    """Detect scene changes in video."""
    
    def __init__(self, threshold: float = 0.3):
        self.threshold = threshold
        self._last_histogram: Optional[np.ndarray] = None
    
    def compute_histogram(self, frame: np.ndarray) -> np.ndarray:
        """Compute color histogram for frame."""
        # Convert to grayscale for faster processing
        if frame.ndim == 3:
            gray = np.mean(frame, axis=2).astype(np.uint8)
        else:
            gray = frame
        
        # Compute histogram
        hist, _ = np.histogram(gray.flatten(), bins=256, range=(0, 256))
        hist = hist.astype(np.float32)
        hist /= hist.sum() + 1e-8
        
        return hist
    
    def detect(self, frame: np.ndarray) -> Tuple[bool, float]:
        """Detect if frame is a scene change."""
        hist = self.compute_histogram(frame)
        
        if self._last_histogram is None:
            self._last_histogram = hist
            return False, 0.0
        
        # Compute histogram difference
        diff = np.sum(np.abs(hist - self._last_histogram))
        is_scene_change = diff > self.threshold
        
        self._last_histogram = hist
        
        return is_scene_change, float(diff)
    
    def reset(self) -> None:
        """Reset detector state."""
        self._last_histogram = None


class MotionDetector:
    """Detect motion in video frames."""
    
    def __init__(self, threshold: float = 0.1, window_size: int = 5):
        self.threshold = threshold
        self.window_size = window_size
        self._frame_buffer: list[np.ndarray] = []
    
    def compute_motion(self, frame: np.ndarray) -> float:
        """Compute motion score for frame."""
        # Convert to grayscale
        if frame.ndim == 3:
            gray = np.mean(frame, axis=2).astype(np.float32)
        else:
            gray = frame.astype(np.float32)
        
        # Downsample for speed
        gray = gray[::4, ::4]
        
        self._frame_buffer.append(gray)
        if len(self._frame_buffer) > self.window_size:
            self._frame_buffer.pop(0)
        
        if len(self._frame_buffer) < 2:
            return 0.0
        
        # Compute frame difference
        diff = np.abs(self._frame_buffer[-1] - self._frame_buffer[0])
        motion_score = np.mean(diff) / 255.0
        
        return float(motion_score)
    
    def detect(self, frame: np.ndarray) -> Tuple[bool, float]:
        """Detect if frame has significant motion."""
        score = self.compute_motion(frame)
        return score > self.threshold, score
    
    def reset(self) -> None:
        """Reset detector state."""
        self._frame_buffer.clear()


class VideoExtractor:
    """Extract frames from video files."""
    
    def __init__(self, config: ExtractionConfig = None):
        self.config = config or ExtractionConfig()
        self._scene_detector = SceneChangeDetector(self.config.scene_threshold)
        self._motion_detector = MotionDetector(
            self.config.motion_threshold,
            self.config.motion_window,
        )
    
    async def extract(
        self,
        video_path: str,
        progress_callback: Optional[Callable[[float], None]] = None,
    ) -> ExtractionResult:
        """Extract frames from video."""
        start_time = time.perf_counter()
        
        # Open video
        decoder = OpenCVDecoder(video_path)
        metadata = await decoder.open()
        
        frames: list[Frame] = []
        stats = {
            "total_processed": 0,
            "keyframes": 0,
            "scene_changes": 0,
            "duplicates_skipped": 0,
        }
        
        # Calculate frame range
        start_frame = int(self.config.start_time * metadata.fps)
        if self.config.end_time:
            end_frame = int(self.config.end_time * metadata.fps)
        else:
            end_frame = metadata.total_frames
        
        # Calculate step based on strategy
        if self.config.strategy == ExtractionStrategy.INTERVAL:
            if self.config.interval_seconds:
                step = int(self.config.interval_seconds * metadata.fps)
            else:
                step = self.config.interval_frames
        else:
            step = 1  # Process all frames for other strategies
        
        last_frame_hash: Optional[str] = None
        last_scene_change_frame = -float("inf")
        
        try:
            async for frame_num, image in decoder.read_frames(start_frame, end_frame, step=1):
                stats["total_processed"] += 1
                
                # Check if we should extract this frame
                should_extract = False
                is_keyframe = False
                scene_score = 0.0
                motion_score = 0.0
                
                if self.config.strategy == ExtractionStrategy.ALL:
                    should_extract = True
                    
                elif self.config.strategy == ExtractionStrategy.INTERVAL:
                    should_extract = (frame_num - start_frame) % step == 0
                    
                elif self.config.strategy == ExtractionStrategy.KEYFRAME:
                    # Simplified keyframe detection (every I-frame or scene change)
                    is_scene_change, scene_score = self._scene_detector.detect(image)
                    if is_scene_change:
                        should_extract = True
                        is_keyframe = True
                        stats["keyframes"] += 1
                        
                elif self.config.strategy == ExtractionStrategy.SCENE_CHANGE:
                    is_scene_change, scene_score = self._scene_detector.detect(image)
                    if is_scene_change:
                        # Check minimum scene length
                        if (frame_num - last_scene_change_frame) / metadata.fps >= self.config.min_scene_length:
                            should_extract = True
                            last_scene_change_frame = frame_num
                            stats["scene_changes"] += 1
                            
                elif self.config.strategy == ExtractionStrategy.MOTION:
                    has_motion, motion_score = self._motion_detector.detect(image)
                    if has_motion:
                        should_extract = True
                        
                elif self.config.strategy == ExtractionStrategy.COMBINED:
                    is_scene_change, scene_score = self._scene_detector.detect(image)
                    has_motion, motion_score = self._motion_detector.detect(image)
                    
                    # Extract if scene change or significant motion or interval
                    if is_scene_change:
                        should_extract = True
                        stats["scene_changes"] += 1
                    elif has_motion and (frame_num - start_frame) % (step * 2) == 0:
                        should_extract = True
                    elif (frame_num - start_frame) % step == 0:
                        should_extract = True
                
                if not should_extract:
                    continue
                
                # Skip duplicate frames
                if self.config.skip_duplicate_frames:
                    frame_hash = hashlib.md5(image.tobytes()[:1000]).hexdigest()
                    if frame_hash == last_frame_hash:
                        stats["duplicates_skipped"] += 1
                        continue
                    last_frame_hash = frame_hash
                
                # Resize if needed
                if self.config.output_width or self.config.output_height:
                    image = self._resize_frame(image, metadata)
                
                # Convert format if needed
                if self.config.output_format == "GRAY":
                    image = np.mean(image, axis=2).astype(np.uint8)
                elif self.config.output_format == "BGR":
                    image = image[:, :, ::-1]
                
                # Create frame object
                frame = Frame(
                    frame_number=frame_num,
                    timestamp_seconds=frame_num / metadata.fps,
                    image=image,
                    is_keyframe=is_keyframe,
                    scene_change_score=scene_score,
                    motion_score=motion_score,
                )
                frames.append(frame)
                
                # Check max frames limit
                if self.config.max_frames and len(frames) >= self.config.max_frames:
                    break
                
                # Report progress
                if progress_callback:
                    progress = (frame_num - start_frame) / (end_frame - start_frame)
                    progress_callback(progress)
                
        finally:
            await decoder.close()
        
        extraction_time = time.perf_counter() - start_time
        
        return ExtractionResult(
            video_metadata=metadata,
            frames=frames,
            extraction_time_seconds=extraction_time,
            total_frames_processed=stats["total_processed"],
            frames_extracted=len(frames),
            keyframes_detected=stats["keyframes"],
            scene_changes_detected=stats["scene_changes"],
            duplicates_skipped=stats["duplicates_skipped"],
        )
    
    def _resize_frame(self, image: np.ndarray, metadata: VideoMetadata) -> np.ndarray:
        """Resize frame according to config."""
        if Image is None:
            return image
        
        pil_image = Image.fromarray(image)
        
        target_width = self.config.output_width or metadata.width
        target_height = self.config.output_height or metadata.height
        
        if self.config.maintain_aspect_ratio:
            pil_image.thumbnail((target_width, target_height), Image.Resampling.BILINEAR)
        else:
            pil_image = pil_image.resize((target_width, target_height), Image.Resampling.BILINEAR)
        
        return np.array(pil_image)


class VideoService:
    """Service for video processing operations."""
    
    def __init__(
        self,
        temp_dir: Optional[str] = None,
        max_concurrent_jobs: int = 4,
    ):
        self.temp_dir = temp_dir or tempfile.gettempdir()
        self.max_concurrent_jobs = max_concurrent_jobs
        self._semaphore = asyncio.Semaphore(max_concurrent_jobs)
        self._extractor = VideoExtractor()
    
    async def get_metadata(self, video_path: str) -> VideoMetadata:
        """Get video metadata without extracting frames."""
        decoder = OpenCVDecoder(video_path)
        try:
            return await decoder.open()
        finally:
            await decoder.close()
    
    async def extract_frames(
        self,
        video_path: str,
        config: Optional[ExtractionConfig] = None,
        progress_callback: Optional[Callable[[float], None]] = None,
    ) -> ExtractionResult:
        """Extract frames from video."""
        async with self._semaphore:
            extractor = VideoExtractor(config or ExtractionConfig())
            return await extractor.extract(video_path, progress_callback)
    
    async def extract_thumbnail(
        self,
        video_path: str,
        timestamp: float = 0.0,
        width: int = 320,
        height: int = 180,
    ) -> bytes:
        """Extract a single thumbnail from video."""
        decoder = OpenCVDecoder(video_path)
        try:
            metadata = await decoder.open()
            frame_number = int(timestamp * metadata.fps)
            image = await decoder.read_frame(frame_number)
            
            if image is None:
                raise ValueError(f"Failed to read frame at timestamp {timestamp}")
            
            # Resize
            if Image is not None:
                pil_image = Image.fromarray(image)
                pil_image.thumbnail((width, height), Image.Resampling.BILINEAR)
                
                buffer = io.BytesIO()
                pil_image.save(buffer, format="JPEG", quality=85)
                return buffer.getvalue()
            else:
                raise ImportError("PIL not installed")
                
        finally:
            await decoder.close()
    
    async def generate_preview(
        self,
        video_path: str,
        num_frames: int = 9,
        grid_cols: int = 3,
        frame_width: int = 320,
    ) -> bytes:
        """Generate a preview grid from video frames."""
        config = ExtractionConfig(
            strategy=ExtractionStrategy.INTERVAL,
            max_frames=num_frames,
            output_width=frame_width,
            maintain_aspect_ratio=True,
        )
        
        result = await self.extract_frames(video_path, config)
        
        if not result.frames or Image is None:
            raise ValueError("No frames extracted or PIL not installed")
        
        # Calculate grid dimensions
        grid_rows = (len(result.frames) + grid_cols - 1) // grid_cols
        frame_height = result.frames[0].image.shape[0]
        
        # Create grid
        grid_width = frame_width * grid_cols
        grid_height = frame_height * grid_rows
        grid = Image.new("RGB", (grid_width, grid_height))
        
        for i, frame in enumerate(result.frames):
            row = i // grid_cols
            col = i % grid_cols
            pil_frame = frame.to_pil()
            grid.paste(pil_frame, (col * frame_width, row * frame_height))
        
        buffer = io.BytesIO()
        grid.save(buffer, format="JPEG", quality=85)
        return buffer.getvalue()


# Convenience function
async def extract_video_frames(
    video_path: str,
    strategy: ExtractionStrategy = ExtractionStrategy.INTERVAL,
    interval: int = 30,
    max_frames: Optional[int] = None,
) -> list[Frame]:
    """
    Convenience function to extract frames from a video.
    
    Args:
        video_path: Path to the video file
        strategy: Extraction strategy
        interval: Frame interval for INTERVAL strategy
        max_frames: Maximum frames to extract
    
    Returns:
        List of extracted frames
    """
    config = ExtractionConfig(
        strategy=strategy,
        interval_frames=interval,
        max_frames=max_frames,
    )
    
    extractor = VideoExtractor(config)
    result = await extractor.extract(video_path)
    return result.frames


__all__ = [
    # Enums
    "VideoFormat",
    "ExtractionStrategy",
    # Data classes
    "VideoMetadata",
    "Frame",
    "ExtractionConfig",
    "ExtractionResult",
    # Classes
    "VideoDecoder",
    "OpenCVDecoder",
    "SceneChangeDetector",
    "MotionDetector",
    "VideoExtractor",
    "VideoService",
    # Functions
    "extract_video_frames",
]
