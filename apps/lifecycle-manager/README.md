# Backtrack Lifecycle Manager

Enterprise memory lifecycle management service for Backtrack.

## Features

### Memory Decay
- **Ebbinghaus-inspired forgetting curves** - Memories naturally decay over time
- **Access-based boosting** - Accessed memories get retention boosts
- **Importance weighting** - Important memories decay slower
- **Spaced repetition** - Optimal decay schedules based on cognitive science

### Tiered Storage
- **Hot tier** - Recently accessed, fast storage
- **Warm tier** - Moderate access, standard storage
- **Cold tier** - Rarely accessed, cost-effective storage
- **Archive tier** - Long-term compressed storage

### Compliance Controls
- **GDPR compliance** - Right to erasure, data portability
- **CCPA compliance** - Consumer data rights
- **HIPAA ready** - Healthcare data handling
- **Audit logging** - Complete access history

### Retention Policies
- **Custom policies** - Define per-user or per-memory retention
- **Automatic archival** - Move old memories to cold storage
- **Scheduled deletion** - Automatic cleanup after retention period
- **Importance overrides** - Pinned/starred memories exempt from decay

## API Reference

### Lifecycle Status

```bash
# Get lifecycle status for a memory
GET /v1/lifecycle/status/{memory_id}

# Record memory access (updates retention)
POST /v1/lifecycle/access/{memory_id}

# Archive a memory to cold storage
POST /v1/lifecycle/archive
{
  "memory_id": "mem_123",
  "target_tier": "archived",
  "preserve_embeddings": false,
  "compress": true
}

# Restore archived memory
POST /v1/lifecycle/restore/{memory_id}
```

### Compliance

```bash
# Submit deletion request (GDPR/CCPA)
POST /v1/compliance/deletion-request
{
  "user_id": "user_123",
  "regulation": "gdpr",
  "operation": "delete"
}

# Export user data (GDPR Article 20)
POST /v1/compliance/export
{
  "user_id": "user_123",
  "regulation": "gdpr",
  "operation": "export"
}

# Get audit log
GET /v1/compliance/audit-log/{user_id}
```

### Retention Policies

```bash
# Create retention policy
POST /v1/policies
{
  "policy_id": "enterprise-retention",
  "name": "Enterprise 7 Year Retention",
  "retention_days": 2555,
  "auto_archive": true,
  "archive_after_days": 90,
  "auto_delete": false
}

# Assign policy to memory
PUT /v1/memories/{memory_id}/policy?policy_id=enterprise-retention
```

### Importance

```bash
# Get importance scores
GET /v1/importance/{memory_id}

# Set user importance (0.0 - 1.0)
PUT /v1/importance/{memory_id}?importance=0.9
```

## Decay Algorithm

The decay engine implements a modified Ebbinghaus forgetting curve:

```
R = e^(-t / (S * k))
```

Where:
- **R** = retention score (0.0 - 1.0)
- **t** = time since last access (days)
- **S** = stability (increases with reviews)
- **k** = stability factor (modified by importance)

### Stability Calculation
```
S = base_stability * (1 + log(1 + access_count))
S *= (1 + importance * boost_factor)
```

### Retention Boost on Access
```
boost = access_boost * log(1 + access_count)
R = min(R + boost, max_retention)
```

## Configuration

```bash
# Database
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/backtrack

# Redis
REDIS_URL=redis://localhost:6379

# MinIO
MINIO_ENDPOINT=localhost:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin
MINIO_BUCKET=backtrack-memories
MINIO_ARCHIVE_BUCKET=backtrack-archive

# Lifecycle settings
DECAY_CHECK_INTERVAL_SECONDS=3600
ARCHIVE_THRESHOLD_DAYS=90
DELETE_THRESHOLD_DAYS=365
IMPORTANCE_BOOST_FACTOR=0.5

# Retention defaults
DEFAULT_RETENTION_DAYS=365
MIN_RETENTION_DAYS=7
MAX_RETENTION_DAYS=3650

# Compliance
GDPR_DELETION_GRACE_DAYS=30
ENABLE_AUDIT_LOG=true
```

## Database Schema

Required tables for lifecycle management:

```sql
-- Memory access log
CREATE TABLE memory_access_log (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    memory_id UUID REFERENCES memories(id),
    accessed_at TIMESTAMP DEFAULT NOW(),
    access_type VARCHAR(50) DEFAULT 'read',
    client_info JSONB
);

-- Add lifecycle columns to memories
ALTER TABLE memories ADD COLUMN IF NOT EXISTS
    lifecycle_tier VARCHAR(20) DEFAULT 'hot',
    retention_score FLOAT DEFAULT 1.0,
    archived_at TIMESTAMP,
    deletion_scheduled_at TIMESTAMP,
    retention_policy VARCHAR(50) DEFAULT 'default',
    user_importance FLOAT DEFAULT 0.5,
    compliance_request_id UUID;

-- Retention policies
CREATE TABLE retention_policies (
    id VARCHAR(50) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    retention_days INTEGER NOT NULL,
    auto_archive BOOLEAN DEFAULT true,
    archive_after_days INTEGER,
    auto_delete BOOLEAN DEFAULT false,
    delete_after_days INTEGER,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Indexes
CREATE INDEX idx_memories_lifecycle ON memories(lifecycle_tier, retention_score);
CREATE INDEX idx_access_log_memory ON memory_access_log(memory_id, accessed_at);
CREATE INDEX idx_memories_deletion ON memories(deletion_scheduled_at) WHERE deletion_scheduled_at IS NOT NULL;
```

## Running

```bash
# Development
cd apps/lifecycle-manager
uv pip install -e .
python main.py

# Docker
docker build -t backtrack-lifecycle-manager .
docker run -p 8006:8006 backtrack-lifecycle-manager

# Docker Compose (with full stack)
docker-compose up lifecycle-manager
```

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                   Lifecycle Manager                          │
├─────────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │ Decay       │  │ Archive     │  │ Compliance          │  │
│  │ Engine      │  │ Manager     │  │ Manager             │  │
│  │             │  │             │  │                     │  │
│  │ - Forgetting│  │ - Tiering   │  │ - GDPR deletion     │  │
│  │   curves    │  │ - Cold      │  │ - Data export       │  │
│  │ - Retention │  │   storage   │  │ - Audit logs        │  │
│  │   scoring   │  │ - Restore   │  │ - Grace periods     │  │
│  └─────────────┘  └─────────────┘  └─────────────────────┘  │
├─────────────────────────────────────────────────────────────┤
│  ┌─────────────────────────────────────────────────────┐    │
│  │              Background Scheduler                    │    │
│  │  - Hourly decay checks                              │    │
│  │  - Daily archive runs                               │    │
│  │  - Scheduled deletion processing                    │    │
│  └─────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────┘
         │                    │                    │
         ▼                    ▼                    ▼
    ┌─────────┐         ┌─────────┐         ┌─────────┐
    │ Postgres│         │  MinIO  │         │  Redis  │
    │ (state) │         │ (blobs) │         │ (cache) │
    └─────────┘         └─────────┘         └─────────┘
```

## Metrics

Prometheus metrics available at `/metrics`:

- `lifecycle_decay_operations_total` - Decay operations by action
- `lifecycle_archive_operations_total` - Archive operations by status
- `lifecycle_compliance_operations_total` - Compliance operations
- `lifecycle_request_latency_seconds` - API latency
