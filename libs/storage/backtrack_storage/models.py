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


# ============================================================================
# ENTERPRISE MODELS - Version, Feedback, Source, Audit
# ============================================================================

class MemoryVersion(Base):
    """Track memory changes over time (changelog)."""
    
    __tablename__ = "memory_versions"
    
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    memory_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("memories.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Version info
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    content_snapshot: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_snapshot: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    
    # Change tracking
    change_type: Mapped[str] = mapped_column(String(50), nullable=False)  # created, updated, merged, accessed
    change_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    diff_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    changed_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    
    __table_args__ = (
        Index("ix_memory_versions_memory_version", "memory_id", "version", unique=True),
    )


class MemoryFeedback(Base):
    """User feedback on memories."""
    
    __tablename__ = "memory_feedback"
    
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    memory_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("memories.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    tenant_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    
    # Rating (-1: negative, 0: neutral, 1: positive)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    
    # Feedback type
    feedback_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    # Types: no_strong_match, couldnt_save, conflicting_memories, wrong_extraction, missing_context
    
    # Comment
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    # Resolution
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)


class MemorySource(Base):
    """Track memory provenance (where it came from)."""
    
    __tablename__ = "memory_sources"
    
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    memory_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("memories.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Source info
    source_type: Mapped[str] = mapped_column(String(50), nullable=False)  # sdk, api, import, agent, playground
    source_app: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)  # python-sdk, js-sdk, curl
    source_version: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    
    # Session tracking
    session_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    request_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    
    # Original data
    original_content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ingestion_details: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)


class AuditLog(Base):
    """SOC 2 compliant audit logging."""
    
    __tablename__ = "audit_logs"
    
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    
    # Action
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    # Actions: memory.create, memory.read, memory.update, memory.delete, memory.search,
    #          embedding.create, attention.capture, feedback.submit, export.request
    
    # Resource
    resource_type: Mapped[str] = mapped_column(String(50), nullable=False)  # memory, embedding, attention, video
    resource_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    
    # Request context
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    request_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    
    # Result
    status: Mapped[str] = mapped_column(String(20), nullable=False)  # success, error, denied
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    # Extra
    metadata_: Mapped[Optional[dict]] = mapped_column("metadata", JSONB, nullable=True)
    
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, index=True)
    
    __table_args__ = (
        Index("ix_audit_logs_tenant_timestamp", "tenant_id", "timestamp"),
        Index("ix_audit_logs_resource", "resource_type", "resource_id"),
    )


class TenantSettings(Base):
    """Multi-tenant configuration."""
    
    __tablename__ = "tenant_settings"
    
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    
    # Organization
    org_name: Mapped[str] = mapped_column(String(255), nullable=False)
    tier: Mapped[str] = mapped_column(String(50), default="free")  # free, pro, enterprise
    
    # Data settings
    data_region: Mapped[str] = mapped_column(String(50), default="us-east")
    retention_days: Mapped[int] = mapped_column(Integer, default=365)
    max_memories: Mapped[int] = mapped_column(Integer, default=10000)
    
    # Features
    features_enabled: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)


class UserRole(Base):
    """RBAC user roles and permissions."""
    
    __tablename__ = "user_roles"
    
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    tenant_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    
    # Role definition
    role: Mapped[str] = mapped_column(String(50), nullable=False)  # viewer, editor, admin, owner
    
    # Granular permissions (JSONB array)
    permissions: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    # Permissions: ["read", "write", "delete", "admin", "audit.view", "compliance.manage"]
    
    # Scope restrictions
    allowed_memory_types: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)  # ["image", "video"]
    ip_restrictions: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)  # CIDR ranges
    
    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    
    # Audit
    invited_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    last_active_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    
    __table_args__ = (
        Index("ix_user_roles_tenant_user", "tenant_id", "user_id", unique=True),
    )
