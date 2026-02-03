"""
Backtrack Storage Layer

PostgreSQL + pgvector repository for VLM memories.
"""

from backtrack_storage.models import (
    Memory,
    Embedding,
    ObjectEmbedding,
    AttentionMap,
    Video,
    VideoFrame,
    # Enterprise models
    MemoryVersion,
    MemoryFeedback,
    MemorySource,
    AuditLog,
    TenantSettings,
    UserRole,
)
from backtrack_storage.repository import (
    MemoryRepository,
    EmbeddingRepository,
    VideoRepository,
)
from backtrack_storage.database import Database, DatabaseSettings, get_database

__all__ = [
    # Models
    "Memory",
    "Embedding",
    "ObjectEmbedding",
    "AttentionMap",
    "Video",
    "VideoFrame",
    
    # Enterprise models
    "MemoryVersion",
    "MemoryFeedback",
    "MemorySource",
    "AuditLog",
    "TenantSettings",
    "UserRole",
    
    # Repositories
    "MemoryRepository",
    "EmbeddingRepository",
    "VideoRepository",
    
    # Database
    "Database",
    "DatabaseSettings",
    "get_database",
]

__version__ = "0.1.0"

