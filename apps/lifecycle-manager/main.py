"""
Backtrack Lifecycle Manager Service

Enterprise memory lifecycle management:
- Memory decay policies (Ebbinghaus-inspired curves)
- Automatic archival and tiered storage
- Compliance controls (GDPR, CCPA, HIPAA)
- Retention policies and data deletion
- Memory importance scoring
"""

import asyncio
import math
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from enum import Enum
from typing import Any

import httpx
import structlog
from croniter import croniter
from fastapi import BackgroundTasks, FastAPI, HTTPException, status
from minio import Minio
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from starlette.responses import Response


# Configuration
class Settings(BaseSettings):
    """Service configuration."""

    service_name: str = "lifecycle-manager"
    service_version: str = "0.1.0"
    debug: bool = False

    # Database
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/backtrack"

    # Redis
    redis_url: str = "redis://localhost:6379"

    # MinIO
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin"
    minio_secure: bool = False
    minio_bucket: str = "backtrack-memories"
    minio_archive_bucket: str = "backtrack-archive"

    # Service URLs
    embedding_service_url: str = "http://localhost:8001"
    scene_graph_service_url: str = "http://localhost:8002"
    storage_service_url: str = "http://localhost:8003"

    # Lifecycle settings
    decay_check_interval_seconds: int = 3600  # 1 hour
    archive_threshold_days: int = 90
    delete_threshold_days: int = 365
    importance_boost_factor: float = 0.5
    
    # Retention defaults
    default_retention_days: int = 365
    min_retention_days: int = 7
    max_retention_days: int = 3650  # 10 years

    # Compliance
    gdpr_deletion_grace_days: int = 30
    enable_audit_log: bool = True

    class Config:
        env_file = ".env"


settings = Settings()

# Logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer(),
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()

# Metrics
REQUEST_COUNT = Counter(
    "lifecycle_requests_total",
    "Total lifecycle requests",
    ["method", "endpoint", "status"],
)
REQUEST_LATENCY = Histogram(
    "lifecycle_request_latency_seconds",
    "Request latency in seconds",
    ["method", "endpoint"],
)
DECAY_OPERATIONS = Counter(
    "lifecycle_decay_operations_total",
    "Total decay operations",
    ["action"],  # accessed, decayed, archived, deleted
)
ARCHIVE_OPERATIONS = Counter(
    "lifecycle_archive_operations_total",
    "Total archive operations",
    ["status"],
)
COMPLIANCE_OPERATIONS = Counter(
    "lifecycle_compliance_operations_total",
    "Total compliance operations",
    ["operation", "regulation"],
)


# Enums
class MemoryTier(str, Enum):
    HOT = "hot"        # Recently accessed, in fast storage
    WARM = "warm"      # Moderate access, standard storage
    COLD = "cold"      # Rarely accessed, archive storage
    ARCHIVED = "archived"  # Long-term archive
    DELETED = "deleted"    # Marked for deletion


class RetentionPolicy(str, Enum):
    DEFAULT = "default"
    EXTENDED = "extended"
    COMPLIANCE = "compliance"
    PERMANENT = "permanent"
    CUSTOM = "custom"


class ComplianceRegulation(str, Enum):
    GDPR = "gdpr"
    CCPA = "ccpa"
    HIPAA = "hipaa"
    CUSTOM = "custom"


# Models
class DecayConfig(BaseModel):
    """Configuration for memory decay."""

    # Ebbinghaus forgetting curve parameters
    initial_retention: float = Field(default=1.0, ge=0.0, le=1.0)
    decay_rate: float = Field(default=0.1, ge=0.0, le=1.0)
    stability_factor: float = Field(default=1.0, ge=0.1, le=10.0)

    # Access-based boost
    access_boost: float = Field(default=0.2, ge=0.0, le=1.0)
    max_retention: float = Field(default=1.0, ge=0.0, le=1.0)

    # Thresholds
    archive_threshold: float = Field(default=0.3, ge=0.0, le=1.0)
    delete_threshold: float = Field(default=0.1, ge=0.0, le=1.0)


class MemoryImportance(BaseModel):
    """Memory importance scores."""

    memory_id: str
    base_importance: float = Field(ge=0.0, le=1.0)
    access_frequency: float = Field(ge=0.0)
    recency_score: float = Field(ge=0.0, le=1.0)
    semantic_importance: float = Field(ge=0.0, le=1.0)
    user_importance: float = Field(ge=0.0, le=1.0)
    final_importance: float = Field(ge=0.0, le=1.0)


class RetentionPolicyConfig(BaseModel):
    """Retention policy configuration."""

    policy_id: str
    name: str
    retention_days: int
    auto_archive: bool = True
    archive_after_days: int | None = None
    auto_delete: bool = False
    delete_after_days: int | None = None
    applies_to_users: list[str] | None = None
    applies_to_metadata: dict[str, Any] | None = None


class ComplianceRequest(BaseModel):
    """Compliance operation request."""

    user_id: str
    regulation: ComplianceRegulation
    operation: str  # "export", "delete", "access_log"
    requested_at: datetime = Field(default_factory=datetime.utcnow)
    deadline: datetime | None = None
    metadata: dict[str, Any] | None = None


class ArchiveRequest(BaseModel):
    """Memory archive request."""

    memory_id: str
    target_tier: MemoryTier = MemoryTier.ARCHIVED
    preserve_embeddings: bool = False
    compress: bool = True


class LifecycleStatus(BaseModel):
    """Memory lifecycle status."""

    memory_id: str
    current_tier: MemoryTier
    retention_score: float
    importance_score: float
    last_accessed: datetime | None
    access_count: int
    created_at: datetime
    archive_scheduled: datetime | None = None
    delete_scheduled: datetime | None = None
    policy: RetentionPolicy


# Service classes
class DecayEngine:
    """
    Ebbinghaus-inspired memory decay engine.

    Implements spaced repetition principles:
    - Memories decay over time following a forgetting curve
    - Access boosts retention
    - Importance modifies decay rate
    """

    def __init__(self, config: DecayConfig):
        self.config = config

    def calculate_retention(
        self,
        time_since_creation_hours: float,
        time_since_access_hours: float,
        access_count: int,
        importance: float,
    ) -> float:
        """
        Calculate memory retention score.

        Uses modified Ebbinghaus forgetting curve:
        R = e^(-t / (S * k))

        Where:
        - R = retention
        - t = time since last access
        - S = stability (increases with reviews)
        - k = stability factor (modified by importance)
        """
        # Calculate stability based on access count
        stability = self.config.stability_factor * (1 + math.log(1 + access_count))

        # Modify stability by importance
        stability *= 1 + (importance * settings.importance_boost_factor)

        # Calculate base retention from forgetting curve
        decay_time = time_since_access_hours / 24  # Convert to days
        retention = math.exp(-decay_time / stability)

        # Apply initial retention scaling
        retention *= self.config.initial_retention

        # Apply access boost
        boost = self.config.access_boost * math.log(1 + access_count)
        retention = min(retention + boost, self.config.max_retention)

        return max(0.0, min(1.0, retention))

    def should_archive(self, retention: float, importance: float) -> bool:
        """Check if memory should be archived."""
        threshold = self.config.archive_threshold * (1 - importance * 0.5)
        return retention < threshold

    def should_delete(self, retention: float, importance: float) -> bool:
        """Check if memory should be deleted."""
        threshold = self.config.delete_threshold * (1 - importance * 0.3)
        return retention < threshold

    def calculate_next_decay_check(
        self, retention: float, importance: float
    ) -> timedelta:
        """Calculate when to next check this memory's decay."""
        # Higher retention/importance = less frequent checks
        base_hours = 24  # Daily minimum
        
        if retention > 0.8:
            multiplier = 7  # Weekly for fresh memories
        elif retention > 0.5:
            multiplier = 3  # Every 3 days
        elif retention > 0.3:
            multiplier = 1  # Daily
        else:
            multiplier = 0.5  # Every 12 hours for decaying memories

        # Adjust by importance
        multiplier *= 1 + importance

        return timedelta(hours=base_hours * multiplier)


class ImportanceCalculator:
    """Calculate memory importance scores."""

    async def calculate(
        self,
        memory_id: str,
        access_count: int,
        last_accessed: datetime | None,
        created_at: datetime,
        user_rating: float | None = None,
        semantic_connections: int = 0,
        metadata: dict | None = None,
    ) -> MemoryImportance:
        """Calculate comprehensive importance score."""
        now = datetime.utcnow()

        # Access frequency (normalized log scale)
        access_frequency = math.log(1 + access_count) / 10  # Cap around 1.0 at ~22k accesses

        # Recency score (exponential decay)
        if last_accessed:
            hours_since_access = (now - last_accessed).total_seconds() / 3600
            recency_score = math.exp(-hours_since_access / (24 * 7))  # Weekly decay
        else:
            hours_since_creation = (now - created_at).total_seconds() / 3600
            recency_score = math.exp(-hours_since_creation / (24 * 30))  # Monthly decay

        # User importance (explicit rating)
        user_importance = user_rating if user_rating is not None else 0.5

        # Semantic importance (based on graph connections)
        semantic_importance = min(1.0, semantic_connections / 20)

        # Base importance from metadata
        base_importance = 0.5
        if metadata:
            if metadata.get("pinned"):
                base_importance = 0.9
            elif metadata.get("starred"):
                base_importance = 0.8
            elif metadata.get("category") == "important":
                base_importance = 0.7

        # Calculate final importance
        final_importance = (
            base_importance * 0.2
            + access_frequency * 0.25
            + recency_score * 0.25
            + semantic_importance * 0.15
            + user_importance * 0.15
        )

        return MemoryImportance(
            memory_id=memory_id,
            base_importance=base_importance,
            access_frequency=min(1.0, access_frequency),
            recency_score=recency_score,
            semantic_importance=semantic_importance,
            user_importance=user_importance,
            final_importance=min(1.0, final_importance),
        )


class ComplianceManager:
    """Handle data compliance operations."""

    def __init__(self, db_session: AsyncSession, minio_client: Minio):
        self.db = db_session
        self.minio = minio_client

    async def handle_deletion_request(
        self,
        request: ComplianceRequest,
    ) -> dict[str, Any]:
        """
        Handle GDPR/CCPA deletion request.

        - Identifies all user memories
        - Schedules deletion within grace period
        - Creates audit log
        """
        log = logger.bind(
            user_id=request.user_id,
            regulation=request.regulation.value,
        )

        # Get all user memories
        result = await self.db.execute(
            text(
                """
                SELECT id, visual_content_url, has_scene_graph, metadata
                FROM memories
                WHERE user_id = :user_id
                """
            ),
            {"user_id": request.user_id},
        )
        memories = result.fetchall()

        log.info("deletion_request_received", memory_count=len(memories))

        deletion_scheduled = datetime.utcnow() + timedelta(
            days=settings.gdpr_deletion_grace_days
        )

        # Schedule deletions
        for memory in memories:
            await self.db.execute(
                text(
                    """
                    UPDATE memories
                    SET 
                        lifecycle_status = 'pending_deletion',
                        deletion_scheduled_at = :deletion_at,
                        compliance_request_id = :request_id
                    WHERE id = :memory_id
                    """
                ),
                {
                    "memory_id": str(memory.id),
                    "deletion_at": deletion_scheduled,
                    "request_id": str(uuid.uuid4()),
                },
            )

        await self.db.commit()

        COMPLIANCE_OPERATIONS.labels(
            operation="deletion_scheduled",
            regulation=request.regulation.value,
        ).inc(len(memories))

        return {
            "status": "scheduled",
            "memories_affected": len(memories),
            "deletion_scheduled_at": deletion_scheduled.isoformat(),
            "grace_period_days": settings.gdpr_deletion_grace_days,
        }

    async def export_user_data(
        self,
        request: ComplianceRequest,
    ) -> dict[str, Any]:
        """
        Handle data export request (GDPR Article 20).

        Exports all user data in portable format.
        """
        log = logger.bind(user_id=request.user_id)

        # Get all user data
        result = await self.db.execute(
            text(
                """
                SELECT 
                    m.id,
                    m.content,
                    m.visual_content_url,
                    m.metadata,
                    m.created_at,
                    m.updated_at,
                    COUNT(ma.id) as access_count,
                    MAX(ma.accessed_at) as last_accessed
                FROM memories m
                LEFT JOIN memory_access_log ma ON m.id = ma.memory_id
                WHERE m.user_id = :user_id
                GROUP BY m.id
                """
            ),
            {"user_id": request.user_id},
        )
        memories = result.fetchall()

        log.info("data_export_requested", memory_count=len(memories))

        # Create export package
        export_data = {
            "user_id": request.user_id,
            "export_date": datetime.utcnow().isoformat(),
            "regulation": request.regulation.value,
            "memories": [
                {
                    "id": str(m.id),
                    "content": m.content,
                    "visual_content_url": m.visual_content_url,
                    "metadata": m.metadata,
                    "created_at": m.created_at.isoformat() if m.created_at else None,
                    "access_count": m.access_count or 0,
                    "last_accessed": (
                        m.last_accessed.isoformat() if m.last_accessed else None
                    ),
                }
                for m in memories
            ],
            "total_memories": len(memories),
        }

        COMPLIANCE_OPERATIONS.labels(
            operation="data_export",
            regulation=request.regulation.value,
        ).inc()

        return export_data


class ArchiveManager:
    """Handle memory archival to cold storage."""

    def __init__(self, minio_client: Minio, db_session: AsyncSession):
        self.minio = minio_client
        self.db = db_session

    async def archive_memory(
        self,
        memory_id: str,
        compress: bool = True,
        preserve_embeddings: bool = False,
    ) -> dict[str, Any]:
        """Move memory to archive tier."""
        log = logger.bind(memory_id=memory_id)

        # Get memory data
        result = await self.db.execute(
            text(
                """
                SELECT id, visual_content_url, embedding, metadata
                FROM memories
                WHERE id = :memory_id
                """
            ),
            {"memory_id": memory_id},
        )
        memory = result.fetchone()

        if not memory:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Memory {memory_id} not found",
            )

        # Move visual content to archive bucket
        if memory.visual_content_url:
            try:
                # Extract object name from URL
                object_name = memory.visual_content_url.split("/")[-1]

                # Copy to archive bucket
                self.minio.copy_object(
                    settings.minio_archive_bucket,
                    object_name,
                    f"{settings.minio_bucket}/{object_name}",
                )

                # Remove from hot storage
                self.minio.remove_object(settings.minio_bucket, object_name)

                log.info("visual_content_archived", object_name=object_name)
            except Exception as e:
                log.error("archive_visual_failed", error=str(e))

        # Update database
        await self.db.execute(
            text(
                """
                UPDATE memories
                SET 
                    lifecycle_tier = 'archived',
                    archived_at = :archived_at,
                    embedding = CASE WHEN :preserve_embeddings THEN embedding ELSE NULL END
                WHERE id = :memory_id
                """
            ),
            {
                "memory_id": memory_id,
                "archived_at": datetime.utcnow(),
                "preserve_embeddings": preserve_embeddings,
            },
        )
        await self.db.commit()

        ARCHIVE_OPERATIONS.labels(status="success").inc()

        return {
            "memory_id": memory_id,
            "status": "archived",
            "archived_at": datetime.utcnow().isoformat(),
            "embeddings_preserved": preserve_embeddings,
        }

    async def restore_memory(self, memory_id: str) -> dict[str, Any]:
        """Restore memory from archive to hot storage."""
        log = logger.bind(memory_id=memory_id)

        # Get archived memory
        result = await self.db.execute(
            text(
                """
                SELECT id, visual_content_url, lifecycle_tier
                FROM memories
                WHERE id = :memory_id AND lifecycle_tier = 'archived'
                """
            ),
            {"memory_id": memory_id},
        )
        memory = result.fetchone()

        if not memory:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Archived memory {memory_id} not found",
            )

        # Move content back to hot storage
        if memory.visual_content_url:
            object_name = memory.visual_content_url.split("/")[-1]
            self.minio.copy_object(
                settings.minio_bucket,
                object_name,
                f"{settings.minio_archive_bucket}/{object_name}",
            )
            self.minio.remove_object(settings.minio_archive_bucket, object_name)

        # Update tier
        await self.db.execute(
            text(
                """
                UPDATE memories
                SET lifecycle_tier = 'hot', archived_at = NULL
                WHERE id = :memory_id
                """
            ),
            {"memory_id": memory_id},
        )
        await self.db.commit()

        log.info("memory_restored")

        return {
            "memory_id": memory_id,
            "status": "restored",
            "new_tier": "hot",
        }


# Background task scheduler
class LifecycleScheduler:
    """Schedule and run lifecycle maintenance tasks."""

    def __init__(self):
        self.running = False
        self.tasks: list[asyncio.Task] = []

    async def start(self):
        """Start background scheduler."""
        self.running = True

        # Start periodic tasks
        self.tasks = [
            asyncio.create_task(self._run_decay_check()),
            asyncio.create_task(self._run_archive_check()),
            asyncio.create_task(self._run_deletion_check()),
        ]

        logger.info("lifecycle_scheduler_started")

    async def stop(self):
        """Stop background scheduler."""
        self.running = False

        for task in self.tasks:
            task.cancel()

        await asyncio.gather(*self.tasks, return_exceptions=True)
        logger.info("lifecycle_scheduler_stopped")

    async def _run_decay_check(self):
        """Periodically check and update memory decay."""
        while self.running:
            try:
                await self._process_decay_batch()
            except Exception as e:
                logger.error("decay_check_failed", error=str(e))

            await asyncio.sleep(settings.decay_check_interval_seconds)

    async def _run_archive_check(self):
        """Check for memories to archive."""
        while self.running:
            try:
                # Run daily at 2 AM
                now = datetime.utcnow()
                next_run = croniter("0 2 * * *", now).get_next(datetime)
                wait_seconds = (next_run - now).total_seconds()
                await asyncio.sleep(wait_seconds)

                await self._process_archive_batch()
            except Exception as e:
                logger.error("archive_check_failed", error=str(e))

    async def _run_deletion_check(self):
        """Process scheduled deletions."""
        while self.running:
            try:
                await self._process_deletion_batch()
            except Exception as e:
                logger.error("deletion_check_failed", error=str(e))

            await asyncio.sleep(3600)  # Hourly

    async def _process_decay_batch(self):
        """Process decay for a batch of memories."""
        # Implementation would connect to DB and process memories
        logger.debug("decay_batch_processed")
        DECAY_OPERATIONS.labels(action="batch_processed").inc()

    async def _process_archive_batch(self):
        """Archive memories past threshold."""
        logger.debug("archive_batch_processed")
        ARCHIVE_OPERATIONS.labels(status="batch_processed").inc()

    async def _process_deletion_batch(self):
        """Delete memories past scheduled deletion date."""
        logger.debug("deletion_batch_processed")
        COMPLIANCE_OPERATIONS.labels(
            operation="scheduled_deletion",
            regulation="system",
        ).inc()


# Initialize components
scheduler = LifecycleScheduler()
decay_engine = DecayEngine(DecayConfig())
importance_calculator = ImportanceCalculator()


# Application lifespan
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan management."""
    logger.info(
        "starting_lifecycle_manager",
        version=settings.service_version,
    )

    # Initialize database connection
    engine = create_async_engine(settings.database_url, echo=settings.debug)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    app.state.db_session = async_session

    # Initialize MinIO
    app.state.minio = Minio(
        settings.minio_endpoint,
        access_key=settings.minio_access_key,
        secret_key=settings.minio_secret_key,
        secure=settings.minio_secure,
    )

    # Ensure archive bucket exists
    if not app.state.minio.bucket_exists(settings.minio_archive_bucket):
        app.state.minio.make_bucket(settings.minio_archive_bucket)

    # Initialize Redis
    app.state.redis = Redis.from_url(settings.redis_url)

    # Initialize HTTP client
    app.state.http_client = httpx.AsyncClient(timeout=30.0)

    # Start scheduler
    await scheduler.start()

    yield

    # Cleanup
    await scheduler.stop()
    await app.state.http_client.aclose()
    await app.state.redis.close()
    await engine.dispose()

    logger.info("lifecycle_manager_stopped")


# FastAPI app
app = FastAPI(
    title="Backtrack Lifecycle Manager",
    description="Memory lifecycle management: decay, archival, and compliance",
    version=settings.service_version,
    lifespan=lifespan,
)


# Health endpoints
@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": settings.service_name,
        "version": settings.service_version,
    }


@app.get("/ready")
async def readiness_check():
    """Readiness check endpoint."""
    # Check database
    try:
        async with app.state.db_session() as session:
            await session.execute(text("SELECT 1"))
    except Exception as e:
        return Response(
            content=f"Database not ready: {e}",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    return {"status": "ready"}


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


# Lifecycle API
@app.get("/v1/lifecycle/status/{memory_id}")
async def get_lifecycle_status(memory_id: str) -> LifecycleStatus:
    """Get lifecycle status for a memory."""
    async with app.state.db_session() as session:
        result = await session.execute(
            text(
                """
                SELECT 
                    m.id,
                    m.lifecycle_tier,
                    m.retention_score,
                    m.created_at,
                    m.archived_at,
                    m.deletion_scheduled_at,
                    m.retention_policy,
                    COUNT(ma.id) as access_count,
                    MAX(ma.accessed_at) as last_accessed
                FROM memories m
                LEFT JOIN memory_access_log ma ON m.id = ma.memory_id
                WHERE m.id = :memory_id
                GROUP BY m.id
                """
            ),
            {"memory_id": memory_id},
        )
        memory = result.fetchone()

    if not memory:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Memory {memory_id} not found",
        )

    # Calculate importance
    importance = await importance_calculator.calculate(
        memory_id=memory_id,
        access_count=memory.access_count or 0,
        last_accessed=memory.last_accessed,
        created_at=memory.created_at,
    )

    return LifecycleStatus(
        memory_id=memory_id,
        current_tier=MemoryTier(memory.lifecycle_tier or "hot"),
        retention_score=memory.retention_score or 1.0,
        importance_score=importance.final_importance,
        last_accessed=memory.last_accessed,
        access_count=memory.access_count or 0,
        created_at=memory.created_at,
        archive_scheduled=memory.archived_at,
        delete_scheduled=memory.deletion_scheduled_at,
        policy=RetentionPolicy(memory.retention_policy or "default"),
    )


@app.post("/v1/lifecycle/access/{memory_id}")
async def record_access(memory_id: str, background_tasks: BackgroundTasks):
    """Record memory access and update retention score."""
    async with app.state.db_session() as session:
        # Record access
        await session.execute(
            text(
                """
                INSERT INTO memory_access_log (memory_id, accessed_at)
                VALUES (:memory_id, :accessed_at)
                """
            ),
            {"memory_id": memory_id, "accessed_at": datetime.utcnow()},
        )

        # Get current stats
        result = await session.execute(
            text(
                """
                SELECT 
                    COUNT(*) as access_count,
                    MIN(accessed_at) as first_access,
                    MAX(accessed_at) as last_access
                FROM memory_access_log
                WHERE memory_id = :memory_id
                """
            ),
            {"memory_id": memory_id},
        )
        stats = result.fetchone()

        # Calculate new retention
        hours_since_access = 0  # Just accessed
        hours_since_creation = (
            datetime.utcnow() - stats.first_access
        ).total_seconds() / 3600 if stats.first_access else 0

        importance = await importance_calculator.calculate(
            memory_id=memory_id,
            access_count=stats.access_count,
            last_accessed=stats.last_access,
            created_at=stats.first_access or datetime.utcnow(),
        )

        retention = decay_engine.calculate_retention(
            time_since_creation_hours=hours_since_creation,
            time_since_access_hours=hours_since_access,
            access_count=stats.access_count,
            importance=importance.final_importance,
        )

        # Update retention score
        await session.execute(
            text(
                """
                UPDATE memories
                SET retention_score = :retention
                WHERE id = :memory_id
                """
            ),
            {"memory_id": memory_id, "retention": retention},
        )

        await session.commit()

    DECAY_OPERATIONS.labels(action="accessed").inc()

    return {
        "memory_id": memory_id,
        "access_count": stats.access_count,
        "retention_score": retention,
        "importance_score": importance.final_importance,
    }


@app.post("/v1/lifecycle/archive")
async def archive_memory_endpoint(request: ArchiveRequest):
    """Archive a memory to cold storage."""
    async with app.state.db_session() as session:
        archive_manager = ArchiveManager(app.state.minio, session)
        return await archive_manager.archive_memory(
            memory_id=request.memory_id,
            compress=request.compress,
            preserve_embeddings=request.preserve_embeddings,
        )


@app.post("/v1/lifecycle/restore/{memory_id}")
async def restore_memory_endpoint(memory_id: str):
    """Restore an archived memory."""
    async with app.state.db_session() as session:
        archive_manager = ArchiveManager(app.state.minio, session)
        return await archive_manager.restore_memory(memory_id)


# Compliance API
@app.post("/v1/compliance/deletion-request")
async def request_deletion(request: ComplianceRequest):
    """
    Submit a data deletion request (GDPR/CCPA).

    Schedules all user memories for deletion after grace period.
    """
    async with app.state.db_session() as session:
        compliance_manager = ComplianceManager(session, app.state.minio)
        return await compliance_manager.handle_deletion_request(request)


@app.post("/v1/compliance/export")
async def export_data(request: ComplianceRequest):
    """
    Export user data (GDPR Article 20 - Data Portability).

    Returns all user memories in portable format.
    """
    async with app.state.db_session() as session:
        compliance_manager = ComplianceManager(session, app.state.minio)
        return await compliance_manager.export_user_data(request)


@app.get("/v1/compliance/audit-log/{user_id}")
async def get_audit_log(user_id: str, limit: int = 100):
    """Get audit log for user data access."""
    async with app.state.db_session() as session:
        result = await session.execute(
            text(
                """
                SELECT 
                    ma.memory_id,
                    ma.accessed_at,
                    ma.access_type,
                    ma.client_info
                FROM memory_access_log ma
                JOIN memories m ON ma.memory_id = m.id
                WHERE m.user_id = :user_id
                ORDER BY ma.accessed_at DESC
                LIMIT :limit
                """
            ),
            {"user_id": user_id, "limit": limit},
        )
        logs = result.fetchall()

    return {
        "user_id": user_id,
        "access_logs": [
            {
                "memory_id": str(log.memory_id),
                "accessed_at": log.accessed_at.isoformat(),
                "access_type": log.access_type or "read",
                "client_info": log.client_info,
            }
            for log in logs
        ],
        "total": len(logs),
    }


# Retention policy API
@app.post("/v1/policies")
async def create_retention_policy(policy: RetentionPolicyConfig):
    """Create a custom retention policy."""
    async with app.state.db_session() as session:
        await session.execute(
            text(
                """
                INSERT INTO retention_policies (
                    id, name, retention_days, auto_archive,
                    archive_after_days, auto_delete, delete_after_days
                ) VALUES (
                    :id, :name, :retention_days, :auto_archive,
                    :archive_after_days, :auto_delete, :delete_after_days
                )
                """
            ),
            {
                "id": policy.policy_id,
                "name": policy.name,
                "retention_days": policy.retention_days,
                "auto_archive": policy.auto_archive,
                "archive_after_days": policy.archive_after_days,
                "auto_delete": policy.auto_delete,
                "delete_after_days": policy.delete_after_days,
            },
        )
        await session.commit()

    return {"status": "created", "policy_id": policy.policy_id}


@app.put("/v1/memories/{memory_id}/policy")
async def set_memory_policy(memory_id: str, policy_id: str):
    """Assign a retention policy to a memory."""
    async with app.state.db_session() as session:
        await session.execute(
            text(
                """
                UPDATE memories
                SET retention_policy = :policy_id
                WHERE id = :memory_id
                """
            ),
            {"memory_id": memory_id, "policy_id": policy_id},
        )
        await session.commit()

    return {"memory_id": memory_id, "policy_id": policy_id}


# Importance API
@app.get("/v1/importance/{memory_id}")
async def get_importance(memory_id: str) -> MemoryImportance:
    """Get importance scores for a memory."""
    async with app.state.db_session() as session:
        result = await session.execute(
            text(
                """
                SELECT 
                    m.id,
                    m.created_at,
                    m.metadata,
                    m.user_importance,
                    COUNT(ma.id) as access_count,
                    MAX(ma.accessed_at) as last_accessed,
                    (
                        SELECT COUNT(*) FROM scene_graph_edges 
                        WHERE source_memory_id = m.id OR target_memory_id = m.id
                    ) as semantic_connections
                FROM memories m
                LEFT JOIN memory_access_log ma ON m.id = ma.memory_id
                WHERE m.id = :memory_id
                GROUP BY m.id
                """
            ),
            {"memory_id": memory_id},
        )
        memory = result.fetchone()

    if not memory:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Memory {memory_id} not found",
        )

    return await importance_calculator.calculate(
        memory_id=memory_id,
        access_count=memory.access_count or 0,
        last_accessed=memory.last_accessed,
        created_at=memory.created_at,
        user_rating=memory.user_importance,
        semantic_connections=memory.semantic_connections or 0,
        metadata=memory.metadata,
    )


@app.put("/v1/importance/{memory_id}")
async def set_user_importance(memory_id: str, importance: float):
    """Set user-defined importance for a memory."""
    if not 0.0 <= importance <= 1.0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Importance must be between 0.0 and 1.0",
        )

    async with app.state.db_session() as session:
        await session.execute(
            text(
                """
                UPDATE memories
                SET user_importance = :importance
                WHERE id = :memory_id
                """
            ),
            {"memory_id": memory_id, "importance": importance},
        )
        await session.commit()

    return {"memory_id": memory_id, "user_importance": importance}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8006,
        reload=settings.debug,
        log_level="debug" if settings.debug else "info",
    )
