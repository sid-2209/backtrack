"""
Video Memory API

VLM-native video memory with keyframe extraction and temporal queries.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Union
import base64

import httpx

from backtrack.config import BacktrackConfig
from backtrack.types import VideoMemoryResult, VideoFrame, QueryResult


@dataclass
class VideoContent:
    """Video content for memory storage."""
    
    video_bytes: bytes
    mime_type: str = "video/mp4"
    filename: Optional[str] = None
    
    @classmethod
    def from_file(cls, path: Union[str, Path]) -> "VideoContent":
        """Load video from file."""
        path = Path(path)
        
        suffix = path.suffix.lower()
        mime_types = {
            ".mp4": "video/mp4",
            ".webm": "video/webm",
            ".mov": "video/quicktime",
            ".avi": "video/x-msvideo",
        }
        mime_type = mime_types.get(suffix, "video/mp4")
        
        return cls(
            video_bytes=path.read_bytes(),
            mime_type=mime_type,
            filename=path.name,
        )
    
    @classmethod
    def from_bytes(cls, data: bytes, mime_type: str = "video/mp4") -> "VideoContent":
        """Create from raw bytes."""
        return cls(video_bytes=data, mime_type=mime_type)
    
    def to_base64(self) -> str:
        """Convert to base64 string."""
        return base64.b64encode(self.video_bytes).decode()


class VideoMemory:
    """
    Video memory storage and retrieval API.
    
    VLM-native features:
    - Automatic keyframe extraction
    - Scene change detection
    - Object tracking across frames
    - Temporal graph relationships
    - Frame-level queries
    """
    
    def __init__(self, http_client: httpx.Client, config: BacktrackConfig):
        self._client = http_client
        self._config = config
    
    def store(
        self,
        user_id: str,
        video_content: VideoContent,
        content: str = "",
        *,
        extract_keyframes: bool = True,
        keyframe_interval_sec: float = 2.0,
        track_objects: bool = True,
        metadata: Optional[dict] = None,
    ) -> VideoMemoryResult:
        """
        Store a video memory.
        
        Args:
            user_id: User identifier
            video_content: Video content to store
            content: Text description
            extract_keyframes: Extract keyframes automatically
            keyframe_interval_sec: Minimum interval between keyframes
            track_objects: Track objects across frames
            metadata: Optional metadata
        
        Returns:
            VideoMemoryResult with video ID and processing status
        """
        payload = {
            "user_id": user_id,
            "content": content,
            "video_content": {
                "data": video_content.to_base64(),
                "mime_type": video_content.mime_type,
            },
            "extract_keyframes": extract_keyframes,
            "keyframe_interval_sec": keyframe_interval_sec,
            "track_objects": track_objects,
            "metadata": metadata or {},
        }
        
        response = self._client.post("/video/memories", json=payload)
        response.raise_for_status()
        
        data = response.json()
        return VideoMemoryResult(
            id=data["id"],
            memory_id=data["memory_id"],
            duration_ms=data["duration_ms"],
            fps=data["fps"],
            keyframe_count=data.get("keyframe_count", 0),
            processing_status=data["processing_status"],
        )
    
    def get_keyframes(
        self,
        video_id: str,
        *,
        include_scene_graphs: bool = False,
    ) -> list[VideoFrame]:
        """
        Get keyframes for a video.
        
        Args:
            video_id: Video identifier
            include_scene_graphs: Include scene graphs for each frame
        
        Returns:
            List of VideoFrame objects
        """
        params = {"include_scene_graphs": include_scene_graphs}
        response = self._client.get(f"/video/{video_id}/keyframes", params=params)
        response.raise_for_status()
        
        frames = []
        for f in response.json().get("frames", []):
            frames.append(VideoFrame(
                id=f["id"],
                video_id=video_id,
                frame_number=f["frame_number"],
                timestamp_ms=f["timestamp_ms"],
                is_keyframe=f["is_keyframe"],
                frame_url=f["frame_url"],
                thumbnail_url=f.get("thumbnail_url"),
            ))
        
        return frames
    
    def find_moments(
        self,
        video_id: str,
        query: str,
        *,
        top_k: int = 5,
    ) -> list[VideoFrame]:
        """
        Find specific moments in a video matching a query.
        
        Example:
            moments = client.video.find_moments(
                video_id="vid_123",
                query="When did the error message appear?"
            )
        
        Args:
            video_id: Video identifier
            query: Natural language query
            top_k: Number of moments to return
        
        Returns:
            List of matching VideoFrames
        """
        payload = {
            "video_id": video_id,
            "query": query,
            "top_k": top_k,
        }
        
        response = self._client.post("/video/find-moments", json=payload)
        response.raise_for_status()
        
        frames = []
        for f in response.json().get("moments", []):
            frames.append(VideoFrame(
                id=f["id"],
                video_id=video_id,
                frame_number=f["frame_number"],
                timestamp_ms=f["timestamp_ms"],
                is_keyframe=f["is_keyframe"],
                frame_url=f["frame_url"],
                thumbnail_url=f.get("thumbnail_url"),
            ))
        
        return frames
    
    def track_object(
        self,
        video_id: str,
        object_label: str,
    ) -> list[dict]:
        """
        Track an object across video frames.
        
        Args:
            video_id: Video identifier
            object_label: Label of object to track
        
        Returns:
            List of tracking entries with frame info and bounding boxes
        """
        payload = {
            "video_id": video_id,
            "object_label": object_label,
        }
        
        response = self._client.post("/video/track-object", json=payload)
        response.raise_for_status()
        
        return response.json().get("tracks", [])
    
    def get_processing_status(self, video_id: str) -> dict:
        """
        Get processing status for a video.
        
        Args:
            video_id: Video identifier
        
        Returns:
            Status dict with progress information
        """
        response = self._client.get(f"/video/{video_id}/status")
        response.raise_for_status()
        return response.json()
