"""
Repository Layer

Async data access layer with vector search support.
"""

from datetime import datetime
from typing import Optional, Sequence
from uuid import UUID
import logging

import numpy as np
from sqlalchemy import select, delete, update, func, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from pgvector.sqlalchemy import Vector

from backtrack_storage.models import (
    Memory,
    Embedding,
    ObjectEmbedding,
    AttentionMap,
    Video,
    VideoFrame,
)

logger = logging.getLogger(__name__)


class MemoryRepository:
    """
    Memory CRUD with vector search.
    
    Usage:
        async with db.session() as session:
            repo = MemoryRepository(session)
            memory = await repo.create(user_id="user1", ...)
            results = await repo.search_similar(embedding, limit=10)
    """
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def create(
        self,
        user_id: str,
        tenant_id: str,
        content: Optional[str] = None,
        visual_content_url: Optional[str] = None,
        metadata: Optional[dict] = None,
        created_by: Optional[str] = None,
        id: Optional[UUID] = None,  # Allow specifying custom ID
    ) -> Memory:
        """Create a new memory."""
        memory = Memory(
            user_id=user_id,
            tenant_id=tenant_id,
            content=content,
            visual_content_url=visual_content_url,
            metadata_=metadata,
            created_by=created_by,
        )
        if id is not None:
            memory.id = id
        self.session.add(memory)
        await self.session.flush()
        return memory
    
    async def get_by_id(
        self,
        memory_id: UUID,
        include_embeddings: bool = False,
    ) -> Optional[Memory]:
        """Get memory by ID."""
        stmt = select(Memory).where(Memory.id == memory_id)
        
        if include_embeddings:
            stmt = stmt.options(
                selectinload(Memory.embeddings),
                selectinload(Memory.object_embeddings),
            )
        
        result = await self.session.execute(stmt)
        memory = result.scalar_one_or_none()
        
        if memory:
            # Update access stats
            memory.access_count += 1
            memory.last_accessed_at = datetime.utcnow()
        
        return memory
    
    async def get_by_user(
        self,
        user_id: str,
        tenant_id: str,
        limit: int = 100,
        offset: int = 0,
    ) -> Sequence[Memory]:
        """Get memories for a user."""
        stmt = (
            select(Memory)
            .where(Memory.user_id == user_id, Memory.tenant_id == tenant_id)
            .order_by(Memory.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()
    
    async def update(
        self,
        memory_id: UUID,
        **kwargs,
    ) -> Optional[Memory]:
        """Update memory fields."""
        memory = await self.get_by_id(memory_id)
        if memory:
            for key, value in kwargs.items():
                if hasattr(memory, key):
                    setattr(memory, key, value)
            memory.updated_at = datetime.utcnow()
        return memory
    
    async def delete(self, memory_id: UUID) -> bool:
        """Delete a memory."""
        stmt = delete(Memory).where(Memory.id == memory_id)
        result = await self.session.execute(stmt)
        return result.rowcount > 0


class EmbeddingRepository:
    """
    Embedding CRUD with vector similarity search.
    """
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def create(
        self,
        memory_id: UUID,
        user_id: str,
        tenant_id: str,
        scene_embedding: Optional[np.ndarray] = None,
        composition_embedding: Optional[np.ndarray] = None,
        text_embedding: Optional[np.ndarray] = None,
        embedding_model: str = "siglip-so400m",
    ) -> Embedding:
        """Store embeddings for a memory."""
        embedding = Embedding(
            memory_id=memory_id,
            user_id=user_id,
            tenant_id=tenant_id,
            scene_embedding=scene_embedding.tolist() if scene_embedding is not None else None,
            composition_embedding=composition_embedding.tolist() if composition_embedding is not None else None,
            text_embedding=text_embedding.tolist() if text_embedding is not None else None,
            embedding_model=embedding_model,
        )
        self.session.add(embedding)
        await self.session.flush()
        return embedding
    
    async def search_similar(
        self,
        query_embedding: np.ndarray,
        user_id: str,
        tenant_id: str,
        limit: int = 10,
        score_threshold: float = 0.0,
        embedding_type: str = "scene",
    ) -> list[dict]:
        """
        Search for similar memories using vector similarity.
        
        Args:
            query_embedding: Query vector
            user_id: User filter
            tenant_id: Tenant filter
            limit: Max results
            score_threshold: Minimum similarity score
            embedding_type: "scene", "composition", or "text"
        
        Returns:
            List of {memory_id, score, ...}
        """
        # Select the appropriate embedding column
        if embedding_type == "scene":
            embed_col = Embedding.scene_embedding
        elif embedding_type == "composition":
            embed_col = Embedding.composition_embedding
        else:
            embed_col = Embedding.text_embedding
        
        # Use cosine distance (1 - cosine similarity)
        query_vec = query_embedding.tolist()
        
        stmt = (
            select(
                Embedding.memory_id,
                (1 - embed_col.cosine_distance(query_vec)).label("score"),
            )
            .where(
                Embedding.user_id == user_id,
                Embedding.tenant_id == tenant_id,
                embed_col.isnot(None),
            )
            .order_by(embed_col.cosine_distance(query_vec))
            .limit(limit)
        )
        
        result = await self.session.execute(stmt)
        rows = result.all()
        
        return [
            {"memory_id": row.memory_id, "score": float(row.score)}
            for row in rows
            if row.score >= score_threshold
        ]
    
    async def add_object_embedding(
        self,
        memory_id: UUID,
        label: str,
        bbox: dict,
        confidence: float,
        embedding: Optional[np.ndarray] = None,
        attributes: Optional[dict] = None,
    ) -> ObjectEmbedding:
        """Add an object embedding."""
        obj = ObjectEmbedding(
            memory_id=memory_id,
            label=label,
            bbox=bbox,
            confidence=confidence,
            embedding=embedding.tolist() if embedding is not None else None,
            attributes=attributes,
        )
        self.session.add(obj)
        await self.session.flush()
        return obj
    
    async def search_objects(
        self,
        query_embedding: np.ndarray,
        user_id: str,
        tenant_id: str,
        label_filter: Optional[str] = None,
        limit: int = 20,
    ) -> list[dict]:
        """Search for similar objects across memories."""
        query_vec = query_embedding.tolist()
        
        # Join with Memory to filter by user/tenant
        stmt = (
            select(
                ObjectEmbedding.memory_id,
                ObjectEmbedding.id,
                ObjectEmbedding.label,
                ObjectEmbedding.bbox,
                ObjectEmbedding.confidence,
                (1 - ObjectEmbedding.embedding.cosine_distance(query_vec)).label("score"),
            )
            .join(Memory, ObjectEmbedding.memory_id == Memory.id)
            .where(
                Memory.user_id == user_id,
                Memory.tenant_id == tenant_id,
                ObjectEmbedding.embedding.isnot(None),
            )
            .order_by(ObjectEmbedding.embedding.cosine_distance(query_vec))
            .limit(limit)
        )
        
        if label_filter:
            stmt = stmt.where(ObjectEmbedding.label.ilike(f"%{label_filter}%"))
        
        result = await self.session.execute(stmt)
        rows = result.all()
        
        return [
            {
                "memory_id": row.memory_id,
                "object_id": row.id,
                "label": row.label,
                "bbox": row.bbox,
                "confidence": row.confidence,
                "score": float(row.score),
            }
            for row in rows
        ]


class VideoRepository:
    """
    Video memory CRUD with frame search.
    """
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def create(
        self,
        memory_id: UUID,
        user_id: str,
        tenant_id: str,
        duration_ms: int,
        fps: float,
        video_url: str,
        width: Optional[int] = None,
        height: Optional[int] = None,
    ) -> Video:
        """Create a video record."""
        video = Video(
            memory_id=memory_id,
            user_id=user_id,
            tenant_id=tenant_id,
            duration_ms=duration_ms,
            fps=fps,
            video_url=video_url,
            width=width,
            height=height,
        )
        self.session.add(video)
        await self.session.flush()
        return video
    
    async def get_by_id(self, video_id: UUID) -> Optional[Video]:
        """Get video by ID."""
        stmt = select(Video).where(Video.id == video_id).options(
            selectinload(Video.frames)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
    
    async def add_frame(
        self,
        video_id: UUID,
        frame_number: int,
        timestamp_ms: int,
        frame_url: str,
        frame_embedding: Optional[np.ndarray] = None,
        is_keyframe: bool = False,
        scene_change_score: Optional[float] = None,
        thumbnail_url: Optional[str] = None,
    ) -> VideoFrame:
        """Add a video frame."""
        frame = VideoFrame(
            video_id=video_id,
            frame_number=frame_number,
            timestamp_ms=timestamp_ms,
            frame_url=frame_url,
            frame_embedding=frame_embedding.tolist() if frame_embedding is not None else None,
            is_keyframe=is_keyframe,
            scene_change_score=scene_change_score,
            thumbnail_url=thumbnail_url,
        )
        self.session.add(frame)
        await self.session.flush()
        return frame
    
    async def search_frames(
        self,
        query_embedding: np.ndarray,
        user_id: str,
        tenant_id: str,
        keyframes_only: bool = False,
        limit: int = 20,
    ) -> list[dict]:
        """Search video frames by embedding similarity."""
        query_vec = query_embedding.tolist()
        
        stmt = (
            select(
                VideoFrame.id,
                VideoFrame.video_id,
                VideoFrame.frame_number,
                VideoFrame.timestamp_ms,
                VideoFrame.frame_url,
                Video.memory_id,
                (1 - VideoFrame.frame_embedding.cosine_distance(query_vec)).label("score"),
            )
            .join(Video, VideoFrame.video_id == Video.id)
            .where(
                Video.user_id == user_id,
                Video.tenant_id == tenant_id,
                VideoFrame.frame_embedding.isnot(None),
            )
            .order_by(VideoFrame.frame_embedding.cosine_distance(query_vec))
            .limit(limit)
        )
        
        if keyframes_only:
            stmt = stmt.where(VideoFrame.is_keyframe == True)
        
        result = await self.session.execute(stmt)
        rows = result.all()
        
        return [
            {
                "frame_id": row.id,
                "video_id": row.video_id,
                "memory_id": row.memory_id,
                "frame_number": row.frame_number,
                "timestamp_ms": row.timestamp_ms,
                "frame_url": row.frame_url,
                "score": float(row.score),
            }
            for row in rows
        ]
    
    async def update_status(
        self,
        video_id: UUID,
        status: str,
        keyframe_count: Optional[int] = None,
    ) -> None:
        """Update video processing status."""
        stmt = (
            update(Video)
            .where(Video.id == video_id)
            .values(
                processing_status=status,
                keyframe_count=keyframe_count,
                updated_at=datetime.utcnow(),
            )
        )
        await self.session.execute(stmt)
