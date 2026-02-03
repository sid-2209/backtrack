"""
Real-time Visual Streaming Service

WebSocket-based service for live video/image processing and memory storage.
"""

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Optional, Callable, AsyncIterator
from datetime import datetime, timezone
from enum import Enum
import uuid
import json

logger = logging.getLogger(__name__)


class StreamState(str, Enum):
    """State of a streaming session."""
    CONNECTING = "connecting"
    ACTIVE = "active"
    PAUSED = "paused"
    STOPPED = "stopped"
    ERROR = "error"


class FrameType(str, Enum):
    """Type of frame in the stream."""
    KEYFRAME = "keyframe"
    DELTA = "delta"
    AUDIO = "audio"


@dataclass
class StreamConfig:
    """Configuration for a streaming session."""
    
    # Processing settings
    frame_rate: int = 30  # Target FPS
    keyframe_interval: int = 30  # Keyframes every N frames
    min_similarity_threshold: float = 0.85  # Skip similar frames
    
    # Quality settings
    max_resolution: tuple[int, int] = (1920, 1080)
    jpeg_quality: int = 85
    
    # Storage settings
    store_keyframes_only: bool = False
    store_embeddings: bool = True
    store_scene_graphs: bool = True
    
    # Performance settings
    batch_size: int = 8  # Process frames in batches
    max_queue_size: int = 100
    processing_timeout: float = 5.0  # seconds
    
    # Metadata
    tenant_id: Optional[str] = None
    user_id: Optional[str] = None
    session_metadata: dict = field(default_factory=dict)


@dataclass
class ProcessedFrame:
    """Result of processing a single frame."""
    
    frame_id: str
    timestamp: datetime
    frame_type: FrameType
    
    # Processing results
    embedding: Optional[list[float]] = None
    scene_graph: Optional[dict] = None
    detected_objects: Optional[list[dict]] = None
    extracted_text: Optional[str] = None
    
    # Similarity to previous
    similarity_to_previous: float = 0.0
    
    # Storage
    stored: bool = False
    memory_id: Optional[str] = None
    
    # Timing
    processing_time_ms: float = 0.0


@dataclass
class StreamSession:
    """A single streaming session."""
    
    session_id: str
    config: StreamConfig
    state: StreamState = StreamState.CONNECTING
    
    # Statistics
    frames_received: int = 0
    frames_processed: int = 0
    frames_stored: int = 0
    frames_skipped: int = 0
    total_processing_time_ms: float = 0.0
    
    # Timing
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    
    # Last frame for similarity comparison
    last_embedding: Optional[list[float]] = None
    
    def get_stats(self) -> dict:
        """Get session statistics."""
        duration = 0.0
        if self.started_at:
            end = self.ended_at or datetime.now(timezone.utc)
            duration = (end - self.started_at).total_seconds()
        
        return {
            "session_id": self.session_id,
            "state": self.state.value,
            "frames_received": self.frames_received,
            "frames_processed": self.frames_processed,
            "frames_stored": self.frames_stored,
            "frames_skipped": self.frames_skipped,
            "avg_processing_time_ms": (
                self.total_processing_time_ms / self.frames_processed
                if self.frames_processed > 0 else 0
            ),
            "duration_seconds": duration,
            "effective_fps": self.frames_processed / duration if duration > 0 else 0,
        }


class StreamProcessor:
    """
    Processes frames from a video stream.
    
    Handles:
    - Frame batching
    - Embedding generation
    - Scene graph extraction
    - Deduplication via similarity
    - Memory storage
    
    Example:
        processor = StreamProcessor(
            embedder=embedder,
            scene_graph_generator=scene_graph,
            storage=storage,
        )
        
        async for result in processor.process_stream(frame_iterator):
            print(f"Processed frame {result.frame_id}")
    """
    
    def __init__(
        self,
        embedder=None,  # Type: MultimodalEmbedder
        scene_graph_generator=None,  # Type: SceneGraphGenerator
        storage=None,  # Type: MemoryRepository
        object_detector=None,  # Type: ObjectDetector
        ocr_engine=None,  # Type: UnifiedOCREngine
    ):
        self._embedder = embedder
        self._scene_graph = scene_graph_generator
        self._storage = storage
        self._object_detector = object_detector
        self._ocr = ocr_engine
        self._sessions: dict[str, StreamSession] = {}
    
    def create_session(self, config: StreamConfig) -> StreamSession:
        """Create a new streaming session."""
        session = StreamSession(
            session_id=str(uuid.uuid4()),
            config=config,
        )
        self._sessions[session.session_id] = session
        logger.info(f"Created streaming session {session.session_id}")
        return session
    
    def get_session(self, session_id: str) -> Optional[StreamSession]:
        """Get a session by ID."""
        return self._sessions.get(session_id)
    
    def end_session(self, session_id: str) -> Optional[dict]:
        """End a session and return final statistics."""
        session = self._sessions.pop(session_id, None)
        if session:
            session.state = StreamState.STOPPED
            session.ended_at = datetime.now(timezone.utc)
            logger.info(f"Ended streaming session {session_id}: {session.get_stats()}")
            return session.get_stats()
        return None
    
    async def process_stream(
        self,
        session_id: str,
        frame_iterator: AsyncIterator[bytes],
    ) -> AsyncIterator[ProcessedFrame]:
        """
        Process a stream of frames.
        
        Args:
            session_id: The session ID
            frame_iterator: Async iterator yielding frame bytes
            
        Yields:
            ProcessedFrame for each processed frame
        """
        session = self._sessions.get(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")
        
        session.state = StreamState.ACTIVE
        session.started_at = datetime.now(timezone.utc)
        
        batch = []
        frame_count = 0
        
        try:
            async for frame_bytes in frame_iterator:
                if session.state != StreamState.ACTIVE:
                    break
                
                session.frames_received += 1
                frame_count += 1
                
                # Determine frame type
                is_keyframe = frame_count % session.config.keyframe_interval == 0
                frame_type = FrameType.KEYFRAME if is_keyframe else FrameType.DELTA
                
                # Add to batch
                batch.append({
                    "frame_id": str(uuid.uuid4()),
                    "bytes": frame_bytes,
                    "frame_type": frame_type,
                    "frame_number": frame_count,
                })
                
                # Process batch when full
                if len(batch) >= session.config.batch_size:
                    async for result in self._process_batch(session, batch):
                        yield result
                    batch = []
            
            # Process remaining frames
            if batch:
                async for result in self._process_batch(session, batch):
                    yield result
                    
        except Exception as e:
            session.state = StreamState.ERROR
            logger.error(f"Stream processing error: {e}")
            raise
        finally:
            if session.state == StreamState.ACTIVE:
                session.state = StreamState.STOPPED
            session.ended_at = datetime.now(timezone.utc)
    
    async def _process_batch(
        self,
        session: StreamSession,
        batch: list[dict],
    ) -> AsyncIterator[ProcessedFrame]:
        """Process a batch of frames."""
        import time
        from PIL import Image
        import io
        
        for frame_data in batch:
            start_time = time.time()
            
            frame_id = frame_data["frame_id"]
            frame_bytes = frame_data["bytes"]
            frame_type = frame_data["frame_type"]
            
            # Skip non-keyframes if configured
            if session.config.store_keyframes_only and frame_type != FrameType.KEYFRAME:
                session.frames_skipped += 1
                continue
            
            # Load image
            try:
                image = Image.open(io.BytesIO(frame_bytes))
            except Exception as e:
                logger.warning(f"Failed to load frame {frame_id}: {e}")
                continue
            
            # Resize if needed
            max_w, max_h = session.config.max_resolution
            if image.width > max_w or image.height > max_h:
                image.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
            
            result = ProcessedFrame(
                frame_id=frame_id,
                timestamp=datetime.now(timezone.utc),
                frame_type=frame_type,
            )
            
            # Generate embedding
            embedding = None
            if session.config.store_embeddings and self._embedder:
                try:
                    embedding = await asyncio.to_thread(
                        self._embedder.embed_image, image
                    )
                    result.embedding = embedding
                except Exception as e:
                    logger.warning(f"Embedding failed for frame {frame_id}: {e}")
            
            # Check similarity to previous frame
            if embedding and session.last_embedding:
                similarity = self._cosine_similarity(embedding, session.last_embedding)
                result.similarity_to_previous = similarity
                
                if similarity >= session.config.min_similarity_threshold:
                    session.frames_skipped += 1
                    continue
            
            session.last_embedding = embedding
            
            # Detect objects
            if self._object_detector:
                try:
                    objects = await asyncio.to_thread(
                        self._object_detector.detect, image
                    )
                    result.detected_objects = [
                        {"label": o.label, "confidence": o.confidence, "bbox": o.bbox}
                        for o in objects
                    ]
                except Exception as e:
                    logger.warning(f"Object detection failed: {e}")
            
            # Extract text
            if self._ocr:
                try:
                    ocr_result = await asyncio.to_thread(
                        self._ocr.extract_text, image
                    )
                    result.extracted_text = ocr_result.full_text
                except Exception as e:
                    logger.warning(f"OCR failed: {e}")
            
            # Generate scene graph
            if session.config.store_scene_graphs and self._scene_graph:
                try:
                    sg = await asyncio.to_thread(
                        self._scene_graph.generate, image
                    )
                    result.scene_graph = sg.to_dict() if sg else None
                except Exception as e:
                    logger.warning(f"Scene graph generation failed: {e}")
            
            # Store in memory
            if self._storage:
                try:
                    memory_id = await self._store_frame(session, result, frame_bytes)
                    result.stored = True
                    result.memory_id = memory_id
                    session.frames_stored += 1
                except Exception as e:
                    logger.warning(f"Storage failed for frame {frame_id}: {e}")
            
            # Update statistics
            processing_time = (time.time() - start_time) * 1000
            result.processing_time_ms = processing_time
            session.frames_processed += 1
            session.total_processing_time_ms += processing_time
            
            yield result
    
    async def _store_frame(
        self,
        session: StreamSession,
        result: ProcessedFrame,
        frame_bytes: bytes,
    ) -> str:
        """Store a processed frame to memory."""
        # This would integrate with the storage layer
        memory_id = str(uuid.uuid4())
        
        # Example storage call (actual implementation depends on storage interface)
        # await self._storage.store_memory(
        #     memory_id=memory_id,
        #     data=frame_bytes,
        #     embedding=result.embedding,
        #     metadata={
        #         "session_id": session.session_id,
        #         "frame_id": result.frame_id,
        #         "frame_type": result.frame_type.value,
        #         "tenant_id": session.config.tenant_id,
        #         "user_id": session.config.user_id,
        #         "detected_objects": result.detected_objects,
        #         "extracted_text": result.extracted_text,
        #         **session.config.session_metadata,
        #     },
        #     scene_graph=result.scene_graph,
        # )
        
        return memory_id
    
    @staticmethod
    def _cosine_similarity(a: list[float], b: list[float]) -> float:
        """Calculate cosine similarity between two vectors."""
        import math
        
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(x * x for x in b))
        
        if norm_a == 0 or norm_b == 0:
            return 0.0
        
        return dot / (norm_a * norm_b)


class StreamingService:
    """
    High-level streaming service with WebSocket support.
    
    Example:
        service = StreamingService(processor)
        
        # In FastAPI:
        @app.websocket("/ws/stream")
        async def websocket_stream(websocket: WebSocket):
            await service.handle_websocket(websocket)
    """
    
    def __init__(self, processor: StreamProcessor):
        self._processor = processor
        self._active_connections: dict[str, object] = {}  # session_id -> websocket
    
    async def handle_websocket(
        self,
        websocket,  # Type: WebSocket from fastapi
        config: Optional[StreamConfig] = None,
    ):
        """Handle a WebSocket streaming connection."""
        # Accept connection
        await websocket.accept()
        
        # Create session
        config = config or StreamConfig()
        session = self._processor.create_session(config)
        self._active_connections[session.session_id] = websocket
        
        # Send session info
        await websocket.send_json({
            "type": "session_created",
            "session_id": session.session_id,
            "config": {
                "frame_rate": config.frame_rate,
                "keyframe_interval": config.keyframe_interval,
                "batch_size": config.batch_size,
            },
        })
        
        try:
            # Frame generator from websocket
            async def frame_generator():
                while True:
                    try:
                        message = await websocket.receive()
                        
                        if message["type"] == "websocket.disconnect":
                            break
                        
                        if "bytes" in message:
                            yield message["bytes"]
                        elif "text" in message:
                            data = json.loads(message["text"])
                            if data.get("type") == "stop":
                                break
                            elif data.get("type") == "pause":
                                session.state = StreamState.PAUSED
                            elif data.get("type") == "resume":
                                session.state = StreamState.ACTIVE
                    except Exception:
                        break
            
            # Process stream
            async for result in self._processor.process_stream(
                session.session_id, frame_generator()
            ):
                # Send result back to client
                await websocket.send_json({
                    "type": "frame_processed",
                    "frame_id": result.frame_id,
                    "stored": result.stored,
                    "memory_id": result.memory_id,
                    "processing_time_ms": result.processing_time_ms,
                    "similarity_to_previous": result.similarity_to_previous,
                    "detected_objects": len(result.detected_objects or []),
                    "has_text": bool(result.extracted_text),
                })
            
            # Send final stats
            stats = self._processor.end_session(session.session_id)
            await websocket.send_json({
                "type": "session_ended",
                "stats": stats,
            })
            
        except Exception as e:
            logger.error(f"WebSocket error: {e}")
            await websocket.send_json({
                "type": "error",
                "message": str(e),
            })
        finally:
            self._active_connections.pop(session.session_id, None)
            await websocket.close()
    
    def get_active_sessions(self) -> list[dict]:
        """Get all active streaming sessions."""
        return [
            self._processor.get_session(sid).get_stats()
            for sid in self._active_connections
            if self._processor.get_session(sid)
        ]
