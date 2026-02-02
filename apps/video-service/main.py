"""
Backtrack Video Service

Video memory processing with keyframe extraction, scene detection,
object tracking, and temporal graph construction.
"""

import asyncio
import base64
import hashlib
import os
import tempfile
import time
from contextlib import asynccontextmanager
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Optional
from uuid import UUID, uuid4

import cv2
import httpx
import numpy as np
import structlog
from fastapi import FastAPI, HTTPException, UploadFile, File, Form, BackgroundTasks
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from starlette.responses import Response
from PIL import Image
from minio import Minio

logger = structlog.get_logger()


# Metrics
VIDEOS_PROCESSED = Counter(
    "videos_processed_total",
    "Total videos processed",
    ["status"]
)
VIDEO_PROCESSING_LATENCY = Histogram(
    "video_processing_seconds",
    "Video processing latency",
    buckets=[1.0, 5.0, 10.0, 30.0, 60.0, 120.0, 300.0]
)
KEYFRAMES_EXTRACTED = Counter(
    "keyframes_extracted_total",
    "Total keyframes extracted",
)
SCENE_CHANGES_DETECTED = Counter(
    "scene_changes_detected_total",
    "Total scene changes detected",
)


class Settings(BaseSettings):
    """Video service settings."""
    
    # MinIO
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "backtrack"
    minio_secret_key: str = "backtrack_dev"
    minio_secure: bool = False
    minio_bucket: str = "backtrack-videos"
    
    # Service URLs
    embedding_service_url: str = "http://localhost:8001"
    scene_graph_service_url: str = "http://localhost:8002"
    
    # Database
    database_url: str = "postgresql+asyncpg://backtrack:backtrack_dev@localhost:5433/backtrack"
    
    # Processing
    min_keyframe_interval_sec: float = 1.0
    max_keyframes_per_video: int = 500
    scene_threshold: float = 30.0
    thumbnail_size: int = 384
    
    # Temp storage
    temp_dir: str = "/tmp/backtrack-video"
    
    class Config:
        env_prefix = "VIDEO_"


settings = Settings()


# Request/Response models
class VideoProcessRequest(BaseModel):
    """Request to process a video."""
    user_id: str
    tenant_id: str = "default"
    content: str = ""
    metadata: Optional[dict] = None
    extract_keyframes: bool = True
    generate_scene_graphs: bool = True
    track_objects: bool = False
    keyframe_interval_sec: float = Field(default=2.0, ge=0.5, le=30.0)


class KeyframeInfo(BaseModel):
    """Information about an extracted keyframe."""
    frame_number: int
    timestamp_ms: int
    frame_url: str
    thumbnail_url: str
    is_scene_change: bool
    scene_change_score: float


class VideoProcessResponse(BaseModel):
    """Response after video processing."""
    video_id: str
    memory_id: str
    duration_ms: int
    fps: float
    width: int
    height: int
    keyframe_count: int
    keyframes: list[KeyframeInfo]
    processing_time_ms: int
    status: str


class VideoQueryRequest(BaseModel):
    """Query for video moments."""
    user_id: str
    query: str
    video_id: Optional[str] = None
    top_k: int = Field(default=10, ge=1, le=100)


class VideoMoment(BaseModel):
    """A moment in a video."""
    video_id: str
    memory_id: str
    frame_number: int
    timestamp_ms: int
    frame_url: str
    score: float
    context: Optional[str] = None


class VideoQueryResponse(BaseModel):
    """Response for video query."""
    results: list[VideoMoment]
    query_time_ms: int


class ObjectTrack(BaseModel):
    """Object track across frames."""
    track_id: str
    label: str
    appearances: list[dict]  # {frame_number, bbox, confidence}
    first_frame: int
    last_frame: int


# Global clients
_minio_client: Optional[Minio] = None
_http_client: Optional[httpx.AsyncClient] = None
_database = None


def get_minio() -> Minio:
    """Get MinIO client."""
    global _minio_client
    if _minio_client is None:
        _minio_client = Minio(
            settings.minio_endpoint,
            access_key=settings.minio_access_key,
            secret_key=settings.minio_secret_key,
            secure=settings.minio_secure,
        )
        if not _minio_client.bucket_exists(settings.minio_bucket):
            _minio_client.make_bucket(settings.minio_bucket)
        logger.info("Connected to MinIO", endpoint=settings.minio_endpoint)
    return _minio_client


async def get_http_client() -> httpx.AsyncClient:
    """Get HTTP client."""
    global _http_client
    if _http_client is None:
        _http_client = httpx.AsyncClient(timeout=120.0)
    return _http_client


async def get_database():
    """Get database connection."""
    global _database
    if _database is None:
        from backtrack_storage import Database, DatabaseSettings
        db_settings = DatabaseSettings(database_url=settings.database_url)
        _database = Database(db_settings)
        await _database.connect()
    return _database


class VideoProcessor:
    """
    Processes videos for VLM memory.
    
    Features:
    - Keyframe extraction using scene detection
    - Thumbnail generation
    - Object tracking across frames
    - Temporal graph construction
    """
    
    def __init__(self):
        self.min_interval = settings.min_keyframe_interval_sec
        self.max_keyframes = settings.max_keyframes_per_video
        self.scene_threshold = settings.scene_threshold
        self.thumbnail_size = settings.thumbnail_size
        
        # Ensure temp directory exists
        os.makedirs(settings.temp_dir, exist_ok=True)
    
    def extract_keyframes(
        self,
        video_path: str,
        interval_sec: float = 2.0,
    ) -> tuple[list[dict], dict]:
        """
        Extract keyframes from video.
        
        Uses adaptive extraction:
        1. Scene change detection for important moments
        2. Fixed interval sampling for coverage
        
        Returns:
            (keyframes, video_metadata)
        """
        cap = cv2.VideoCapture(video_path)
        
        if not cap.isOpened():
            raise ValueError(f"Cannot open video: {video_path}")
        
        # Get video properties
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        duration_ms = int((total_frames / fps) * 1000) if fps > 0 else 0
        
        metadata = {
            "fps": fps,
            "total_frames": total_frames,
            "width": width,
            "height": height,
            "duration_ms": duration_ms,
        }
        
        # Detect scene changes
        scene_changes = self._detect_scene_changes(video_path)
        
        # Compute keyframe positions
        keyframe_positions = self._compute_keyframe_positions(
            total_frames,
            fps,
            interval_sec,
            scene_changes,
        )
        
        # Extract frames
        keyframes = []
        for frame_num in keyframe_positions:
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_num)
            ret, frame = cap.read()
            
            if not ret:
                continue
            
            # Convert BGR to RGB
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            
            # Check if this is a scene change
            is_scene_change = frame_num in scene_changes
            scene_score = scene_changes.get(frame_num, 0.0)
            
            timestamp_ms = int((frame_num / fps) * 1000) if fps > 0 else 0
            
            keyframes.append({
                "frame_number": frame_num,
                "timestamp_ms": timestamp_ms,
                "frame": frame_rgb,
                "is_scene_change": is_scene_change,
                "scene_change_score": scene_score,
            })
        
        cap.release()
        
        return keyframes, metadata
    
    def _detect_scene_changes(self, video_path: str) -> dict[int, float]:
        """Detect scene changes using PySceneDetect."""
        try:
            from scenedetect import detect, ContentDetector
            
            scene_list = detect(
                video_path, 
                ContentDetector(threshold=self.scene_threshold)
            )
            
            scene_changes = {}
            for scene in scene_list:
                # scene is (start_time, end_time)
                start_frame = scene[0].get_frames()
                scene_changes[start_frame] = self.scene_threshold
            
            SCENE_CHANGES_DETECTED.inc(len(scene_changes))
            return scene_changes
            
        except Exception as e:
            logger.warning("Scene detection failed, using fallback", error=str(e))
            return {}
    
    def _compute_keyframe_positions(
        self,
        total_frames: int,
        fps: float,
        interval_sec: float,
        scene_changes: dict[int, float],
    ) -> list[int]:
        """Compute keyframe positions combining scene changes and interval sampling."""
        positions = set()
        
        # Add scene change frames
        positions.update(scene_changes.keys())
        
        # Add interval-based frames
        if fps > 0:
            interval_frames = int(fps * interval_sec)
            for frame in range(0, total_frames, interval_frames):
                positions.add(frame)
        
        # Always include first and last frames
        positions.add(0)
        if total_frames > 0:
            positions.add(total_frames - 1)
        
        # Sort and limit
        positions = sorted(positions)
        
        # Enforce minimum interval
        if fps > 0:
            min_interval_frames = int(fps * self.min_interval)
            filtered = [positions[0]] if positions else []
            
            for pos in positions[1:]:
                if pos - filtered[-1] >= min_interval_frames:
                    filtered.append(pos)
            
            positions = filtered
        
        # Limit total keyframes
        if len(positions) > self.max_keyframes:
            step = len(positions) / self.max_keyframes
            positions = [positions[int(i * step)] for i in range(self.max_keyframes)]
        
        return positions
    
    def create_thumbnail(self, frame: np.ndarray) -> Image.Image:
        """Create thumbnail from frame."""
        img = Image.fromarray(frame)
        
        # Maintain aspect ratio
        ratio = self.thumbnail_size / max(img.size)
        new_size = (int(img.size[0] * ratio), int(img.size[1] * ratio))
        
        return img.resize(new_size, Image.Resampling.LANCZOS)
    
    def track_objects(
        self,
        keyframes: list[dict],
        detections: list[list[dict]],
    ) -> list[ObjectTrack]:
        """
        Track objects across keyframes using simple IoU matching.
        
        Args:
            keyframes: List of keyframe data
            detections: Per-frame object detections
            
        Returns:
            List of object tracks
        """
        from collections import defaultdict
        
        tracks: dict[str, ObjectTrack] = {}
        track_counter = 0
        
        prev_detections = []
        
        for frame_idx, (kf, dets) in enumerate(zip(keyframes, detections)):
            frame_num = kf["frame_number"]
            
            # Match detections to existing tracks
            matched = set()
            
            for det in dets:
                best_track = None
                best_iou = 0.3  # Minimum IoU threshold
                
                for prev_det in prev_detections:
                    if prev_det["label"] != det["label"]:
                        continue
                    
                    iou = self._compute_iou(prev_det["bbox"], det["bbox"])
                    if iou > best_iou:
                        best_iou = iou
                        best_track = prev_det.get("track_id")
                
                if best_track and best_track not in matched:
                    # Continue existing track
                    det["track_id"] = best_track
                    matched.add(best_track)
                    
                    track = tracks[best_track]
                    track.appearances.append({
                        "frame_number": frame_num,
                        "bbox": det["bbox"],
                        "confidence": det["confidence"],
                    })
                    track.last_frame = frame_num
                else:
                    # Start new track
                    track_id = f"track_{track_counter}"
                    track_counter += 1
                    det["track_id"] = track_id
                    
                    tracks[track_id] = ObjectTrack(
                        track_id=track_id,
                        label=det["label"],
                        appearances=[{
                            "frame_number": frame_num,
                            "bbox": det["bbox"],
                            "confidence": det["confidence"],
                        }],
                        first_frame=frame_num,
                        last_frame=frame_num,
                    )
            
            prev_detections = dets
        
        return list(tracks.values())
    
    def _compute_iou(self, box1: dict, box2: dict) -> float:
        """Compute IoU between two bounding boxes."""
        x1 = max(box1["x"], box2["x"])
        y1 = max(box1["y"], box2["y"])
        x2 = min(box1["x"] + box1["width"], box2["x"] + box2["width"])
        y2 = min(box1["y"] + box1["height"], box2["y"] + box2["height"])
        
        if x2 < x1 or y2 < y1:
            return 0.0
        
        intersection = (x2 - x1) * (y2 - y1)
        area1 = box1["width"] * box1["height"]
        area2 = box2["width"] * box2["height"]
        union = area1 + area2 - intersection
        
        return intersection / union if union > 0 else 0.0


# Global processor
_processor: Optional[VideoProcessor] = None


def get_processor() -> VideoProcessor:
    """Get video processor."""
    global _processor
    if _processor is None:
        _processor = VideoProcessor()
    return _processor


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan."""
    logger.info("Starting Video Service", version="0.1.0")
    get_minio()
    get_processor()
    await get_http_client()
    yield
    global _http_client
    if _http_client:
        await _http_client.aclose()
    logger.info("Shutting down Video Service")


app = FastAPI(
    title="Backtrack Video Service",
    description="Video Memory Processing with Keyframe Extraction",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health")
async def health():
    """Health check."""
    return {"status": "healthy", "service": "video-service"}


@app.get("/metrics")
async def metrics():
    """Prometheus metrics."""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/v1/videos/process", response_model=VideoProcessResponse)
async def process_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    user_id: str = Form(...),
    tenant_id: str = Form(default="default"),
    content: str = Form(default=""),
    extract_keyframes: bool = Form(default=True),
    generate_scene_graphs: bool = Form(default=True),
    keyframe_interval_sec: float = Form(default=2.0),
):
    """
    Process a video and extract keyframes.
    
    Steps:
    1. Save video to temporary storage
    2. Extract keyframes using scene detection
    3. Generate embeddings for each keyframe
    4. Optionally generate scene graphs
    5. Store in database with temporal relationships
    """
    start_time = time.time()
    video_id = str(uuid4())
    memory_id = str(uuid4())
    
    try:
        processor = get_processor()
        minio = get_minio()
        http_client = await get_http_client()
        
        # Save uploaded video to temp file
        temp_path = Path(settings.temp_dir) / f"{video_id}.mp4"
        with open(temp_path, "wb") as f:
            content_bytes = await file.read()
            f.write(content_bytes)
        
        # Upload original video to MinIO
        video_key = f"videos/{video_id}/original.mp4"
        minio.fput_object(
            settings.minio_bucket,
            video_key,
            str(temp_path),
            content_type="video/mp4",
        )
        video_url = f"s3://{settings.minio_bucket}/{video_key}"
        
        # Extract keyframes
        keyframes, metadata = processor.extract_keyframes(
            str(temp_path),
            interval_sec=keyframe_interval_sec,
        )
        
        KEYFRAMES_EXTRACTED.inc(len(keyframes))
        
        # Process and upload keyframes
        keyframe_infos = []
        
        for i, kf in enumerate(keyframes):
            frame_img = Image.fromarray(kf["frame"])
            thumbnail = processor.create_thumbnail(kf["frame"])
            
            # Upload frame
            frame_buffer = BytesIO()
            frame_img.save(frame_buffer, format="JPEG", quality=90)
            frame_buffer.seek(0)
            
            frame_key = f"videos/{video_id}/frames/{kf['frame_number']:06d}.jpg"
            minio.put_object(
                settings.minio_bucket,
                frame_key,
                frame_buffer,
                length=frame_buffer.getbuffer().nbytes,
                content_type="image/jpeg",
            )
            
            # Upload thumbnail
            thumb_buffer = BytesIO()
            thumbnail.save(thumb_buffer, format="JPEG", quality=85)
            thumb_buffer.seek(0)
            
            thumb_key = f"videos/{video_id}/thumbnails/{kf['frame_number']:06d}.jpg"
            minio.put_object(
                settings.minio_bucket,
                thumb_key,
                thumb_buffer,
                length=thumb_buffer.getbuffer().nbytes,
                content_type="image/jpeg",
            )
            
            keyframe_infos.append(KeyframeInfo(
                frame_number=kf["frame_number"],
                timestamp_ms=kf["timestamp_ms"],
                frame_url=f"s3://{settings.minio_bucket}/{frame_key}",
                thumbnail_url=f"s3://{settings.minio_bucket}/{thumb_key}",
                is_scene_change=kf["is_scene_change"],
                scene_change_score=kf["scene_change_score"],
            ))
        
        # Store in database
        db = await get_database()
        async with db.session() as session:
            from backtrack_storage.models import Memory, Video, VideoFrame
            
            # Create memory
            memory = Memory(
                id=UUID(memory_id),
                user_id=user_id,
                tenant_id=tenant_id,
                content=content,
                visual_content_url=video_url,
            )
            session.add(memory)
            
            # Create video
            video = Video(
                id=UUID(video_id),
                memory_id=UUID(memory_id),
                user_id=user_id,
                tenant_id=tenant_id,
                duration_ms=metadata["duration_ms"],
                fps=metadata["fps"],
                width=metadata["width"],
                height=metadata["height"],
                video_url=video_url,
                processing_status="completed",
                keyframe_count=len(keyframes),
            )
            session.add(video)
            
            # Create video frames
            for kf_info in keyframe_infos:
                frame = VideoFrame(
                    video_id=UUID(video_id),
                    frame_number=kf_info.frame_number,
                    timestamp_ms=kf_info.timestamp_ms,
                    is_keyframe=True,
                    frame_url=kf_info.frame_url,
                    thumbnail_url=kf_info.thumbnail_url,
                    scene_change_score=kf_info.scene_change_score if kf_info.is_scene_change else None,
                )
                session.add(frame)
            
            await session.commit()
        
        # Schedule background embedding generation
        if extract_keyframes:
            background_tasks.add_task(
                generate_frame_embeddings,
                video_id,
                keyframe_infos,
            )
        
        # Clean up temp file
        temp_path.unlink(missing_ok=True)
        
        processing_time_ms = int((time.time() - start_time) * 1000)
        
        VIDEOS_PROCESSED.labels(status="success").inc()
        VIDEO_PROCESSING_LATENCY.observe(processing_time_ms / 1000)
        
        logger.info(
            "Video processed",
            video_id=video_id,
            keyframe_count=len(keyframes),
            duration_ms=metadata["duration_ms"],
            processing_time_ms=processing_time_ms,
        )
        
        return VideoProcessResponse(
            video_id=video_id,
            memory_id=memory_id,
            duration_ms=metadata["duration_ms"],
            fps=metadata["fps"],
            width=metadata["width"],
            height=metadata["height"],
            keyframe_count=len(keyframes),
            keyframes=keyframe_infos,
            processing_time_ms=processing_time_ms,
            status="completed",
        )
        
    except Exception as e:
        VIDEOS_PROCESSED.labels(status="error").inc()
        logger.error("Video processing failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


async def generate_frame_embeddings(video_id: str, keyframes: list[KeyframeInfo]):
    """Background task to generate embeddings for keyframes."""
    try:
        http_client = await get_http_client()
        db = await get_database()
        
        for kf in keyframes:
            # Get frame data from MinIO
            minio = get_minio()
            frame_path = kf.frame_url.replace(f"s3://{settings.minio_bucket}/", "")
            
            response = minio.get_object(settings.minio_bucket, frame_path)
            frame_data = response.read()
            response.close()
            
            # Generate embedding
            embed_response = await http_client.post(
                f"{settings.embedding_service_url}/v1/embeddings",
                json={
                    "image_base64": base64.b64encode(frame_data).decode(),
                    "include_objects": False,
                    "include_scene": True,
                },
            )
            
            if embed_response.status_code == 200:
                embed_data = embed_response.json()
                
                # Update frame with embedding
                async with db.session() as session:
                    from sqlalchemy import update
                    from backtrack_storage.models import VideoFrame
                    
                    stmt = (
                        update(VideoFrame)
                        .where(
                            VideoFrame.video_id == UUID(video_id),
                            VideoFrame.frame_number == kf.frame_number,
                        )
                        .values(frame_embedding=embed_data["scene_embedding"])
                    )
                    await session.execute(stmt)
                    await session.commit()
        
        logger.info("Frame embeddings generated", video_id=video_id, count=len(keyframes))
        
    except Exception as e:
        logger.error("Frame embedding generation failed", video_id=video_id, error=str(e))


@app.post("/v1/videos/query", response_model=VideoQueryResponse)
async def query_video_moments(request: VideoQueryRequest):
    """
    Find moments in videos matching a query.
    
    Uses text→visual embedding similarity on keyframes.
    """
    start_time = time.time()
    
    try:
        http_client = await get_http_client()
        db = await get_database()
        
        # Generate query embedding
        embed_response = await http_client.post(
            f"{settings.embedding_service_url}/v1/embeddings/text",
            json={"text": request.query},
        )
        
        if embed_response.status_code != 200:
            raise HTTPException(status_code=500, detail="Failed to generate query embedding")
        
        query_embedding = embed_response.json()["embedding"]
        
        # Search frames using vector similarity
        async with db.session() as session:
            from sqlalchemy import text
            
            sql = text("""
                SELECT 
                    vf.video_id,
                    v.memory_id,
                    vf.frame_number,
                    vf.timestamp_ms,
                    vf.frame_url,
                    1 - (vf.frame_embedding <=> :embedding::vector) as similarity
                FROM video_frames vf
                JOIN videos v ON vf.video_id = v.id
                WHERE v.user_id = :user_id
                  AND vf.frame_embedding IS NOT NULL
                  AND (:video_id IS NULL OR vf.video_id = :video_id::uuid)
                ORDER BY vf.frame_embedding <=> :embedding::vector
                LIMIT :limit
            """)
            
            result = await session.execute(
                sql,
                {
                    "embedding": query_embedding,
                    "user_id": request.user_id,
                    "video_id": request.video_id,
                    "limit": request.top_k,
                }
            )
            
            rows = result.fetchall()
        
        results = [
            VideoMoment(
                video_id=str(row.video_id),
                memory_id=str(row.memory_id),
                frame_number=row.frame_number,
                timestamp_ms=row.timestamp_ms,
                frame_url=row.frame_url,
                score=float(row.similarity),
            )
            for row in rows
        ]
        
        query_time_ms = int((time.time() - start_time) * 1000)
        
        return VideoQueryResponse(
            results=results,
            query_time_ms=query_time_ms,
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Video query failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/v1/videos/{video_id}")
async def get_video(video_id: str):
    """Get video metadata and keyframes."""
    try:
        db = await get_database()
        async with db.session() as session:
            from sqlalchemy import select
            from sqlalchemy.orm import selectinload
            from backtrack_storage.models import Video
            
            stmt = (
                select(Video)
                .where(Video.id == UUID(video_id))
                .options(selectinload(Video.frames))
            )
            result = await session.execute(stmt)
            video = result.scalar_one_or_none()
            
            if not video:
                raise HTTPException(status_code=404, detail="Video not found")
            
            return {
                "video_id": str(video.id),
                "memory_id": str(video.memory_id),
                "duration_ms": video.duration_ms,
                "fps": video.fps,
                "width": video.width,
                "height": video.height,
                "video_url": video.video_url,
                "processing_status": video.processing_status,
                "keyframe_count": video.keyframe_count,
                "frames": [
                    {
                        "frame_number": f.frame_number,
                        "timestamp_ms": f.timestamp_ms,
                        "frame_url": f.frame_url,
                        "thumbnail_url": f.thumbnail_url,
                        "is_keyframe": f.is_keyframe,
                        "scene_change_score": f.scene_change_score,
                    }
                    for f in sorted(video.frames, key=lambda x: x.frame_number)
                ],
            }
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Get video failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/v1/videos/{video_id}/timeline")
async def get_video_timeline(video_id: str):
    """Get video timeline with scene changes."""
    try:
        db = await get_database()
        async with db.session() as session:
            from sqlalchemy import select
            from backtrack_storage.models import Video, VideoFrame
            
            # Get video
            video_stmt = select(Video).where(Video.id == UUID(video_id))
            video_result = await session.execute(video_stmt)
            video = video_result.scalar_one_or_none()
            
            if not video:
                raise HTTPException(status_code=404, detail="Video not found")
            
            # Get frames with scene changes
            frames_stmt = (
                select(VideoFrame)
                .where(
                    VideoFrame.video_id == UUID(video_id),
                    VideoFrame.scene_change_score.isnot(None),
                )
                .order_by(VideoFrame.frame_number)
            )
            frames_result = await session.execute(frames_stmt)
            scene_frames = frames_result.scalars().all()
            
            scenes = []
            for i, frame in enumerate(scene_frames):
                end_time = scene_frames[i + 1].timestamp_ms if i + 1 < len(scene_frames) else video.duration_ms
                scenes.append({
                    "scene_index": i,
                    "start_ms": frame.timestamp_ms,
                    "end_ms": end_time,
                    "duration_ms": end_time - frame.timestamp_ms,
                    "thumbnail_url": frame.thumbnail_url,
                })
            
            return {
                "video_id": video_id,
                "duration_ms": video.duration_ms,
                "scene_count": len(scenes),
                "scenes": scenes,
            }
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Get timeline failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8006)
