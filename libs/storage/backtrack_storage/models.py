"""
SQLAlchemy Models for Backtrack Storage

Maps to PostgreSQL schema with pgvector support.
"""

from datetime import datetime
from typing import Optional, Any
from uuid import UUID, uuid4

from sqlalchemy import (
    String,
    Text,
    Boolean,
    Integer,
    Float,
    DateTime,
    ForeignKey,
    Index,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB
from pgvector.sqlalchemy import Vector


class Base(DeclarativeBase):
    """SQLAlchemy declarative base."""
    pass


class Memory(Base):
    """Visual memory entity."""
    
    __tablename__ = "memories"
    
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    tenant_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    
    # Content
    content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    visual_content_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    # VLM-native fields
    has_scene_graph: Mapped[bool] = mapped_column(Boolean, default=False)
    has_attention_map: Mapped[bool] = mapped_column(Boolean, default=False)
    resolution_levels: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    
    # Metadata
    metadata_: Mapped[Optional[dict]] = mapped_column("metadata", JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    
    # Audit
    created_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    access_count: Mapped[int] = mapped_column(Integer, default=0)
    last_accessed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    
    # Relationships
    embeddings: Mapped[list["Embedding"]] = relationship("Embedding", back_populates="memory", cascade="all, delete-orphan")
    object_embeddings: Mapped[list["ObjectEmbedding"]] = relationship("ObjectEmbedding", back_populates="memory", cascade="all, delete-orphan")
    attention_maps: Mapped[list["AttentionMap"]] = relationship("AttentionMap", back_populates="memory", cascade="all, delete-orphan")
    videos: Mapped[list["Video"]] = relationship("Video", back_populates="memory", cascade="all, delete-orphan")


class Embedding(Base):
    """Multimodal embedding for a memory."""
    
    __tablename__ = "embeddings"
    
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    memory_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("memories.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    tenant_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    
    # Embeddings (pgvector)
    scene_embedding = mapped_column(Vector(1152), nullable=True)
    composition_embedding = mapped_column(Vector(512), nullable=True)
    text_embedding = mapped_column(Vector(1152), nullable=True)
    
    # Metadata
    embedding_model: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    
    # Relationship
    memory: Mapped["Memory"] = relationship("Memory", back_populates="embeddings")


class ObjectEmbedding(Base):
    """Per-object embedding within a scene."""
    
    __tablename__ = "object_embeddings"
    
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    memory_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("memories.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Object info
    label: Mapped[str] = mapped_column(String(255), nullable=False)
    bbox: Mapped[dict] = mapped_column(JSONB, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    
    # Embedding
    embedding = mapped_column(Vector(1152), nullable=True)
    
    # Attributes
    attributes: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    
    # Relationship
    memory: Mapped["Memory"] = relationship("Memory", back_populates="object_embeddings")


class AttentionMap(Base):
    """VLM attention capture."""
    
    __tablename__ = "attention_maps"
    
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    memory_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("memories.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # VLM info
    vlm_model: Mapped[str] = mapped_column(String(100), nullable=False)
    
    # Attention data
    heatmap_url: Mapped[str] = mapped_column(Text, nullable=False)
    attention_embedding = mapped_column(Vector(256), nullable=True)
    saliency_regions: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    
    # Context
    task_context: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    
    # Relationship
    memory: Mapped["Memory"] = relationship("Memory", back_populates="attention_maps")


class Video(Base):
    """Video memory."""
    
    __tablename__ = "videos"
    
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    memory_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("memories.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[str] = mapped_column(String(255), nullable=False)
    tenant_id: Mapped[str] = mapped_column(String(255), nullable=False)
    
    # Video metadata
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    fps: Mapped[float] = mapped_column(Float, nullable=False)
    width: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    height: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    
    # Storage
    video_url: Mapped[str] = mapped_column(Text, nullable=False)
    
    # Processing
    processing_status: Mapped[str] = mapped_column(String(50), default="pending")
    keyframe_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    
    # Relationships
    memory: Mapped["Memory"] = relationship("Memory", back_populates="videos")
    frames: Mapped[list["VideoFrame"]] = relationship("VideoFrame", back_populates="video", cascade="all, delete-orphan")


class VideoFrame(Base):
    """Video frame with embedding."""
    
    __tablename__ = "video_frames"
    
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    video_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("videos.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Frame info
    frame_number: Mapped[int] = mapped_column(Integer, nullable=False)
    timestamp_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    is_keyframe: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # Embedding
    frame_embedding = mapped_column(Vector(1152), nullable=True)
    
    # Scene change
    scene_change_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    
    # URLs
    frame_url: Mapped[str] = mapped_column(Text, nullable=False)
    thumbnail_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    
    # Relationship
    video: Mapped["Video"] = relationship("Video", back_populates="frames")
