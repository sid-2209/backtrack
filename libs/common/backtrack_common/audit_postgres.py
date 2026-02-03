"""
PostgreSQL Audit Log Storage

Immutable, tamper-evident storage for SOC 2 compliance.
Uses PostgreSQL with write-once semantics.
"""

from datetime import datetime, timezone
from typing import Optional
import json
import logging

import asyncpg

from .audit import (
    AuditEvent,
    AuditEventType,
    AuditLogStorage,
    AuditContext,
    AuditSeverity,
)

logger = logging.getLogger(__name__)


# SQL for creating audit tables
CREATE_AUDIT_TABLES_SQL = """
-- Audit log table with immutable design
CREATE TABLE IF NOT EXISTS audit_logs (
    id BIGSERIAL PRIMARY KEY,
    event_id UUID NOT NULL UNIQUE,
    event_type VARCHAR(100) NOT NULL,
    timestamp TIMESTAMPTZ NOT NULL,
    severity VARCHAR(20) NOT NULL,
    
    -- Context
    user_id VARCHAR(255),
    tenant_id VARCHAR(255),
    session_id VARCHAR(255),
    request_id VARCHAR(255),
    ip_address VARCHAR(45),
    user_agent TEXT,
    resource_type VARCHAR(100),
    resource_id VARCHAR(255),
    service_name VARCHAR(100),
    environment VARCHAR(50),
    region VARCHAR(50),
    
    -- Event details
    action TEXT NOT NULL,
    outcome VARCHAR(20) NOT NULL,
    details JSONB DEFAULT '{}',
    error_message TEXT,
    
    -- Integrity chain
    previous_hash VARCHAR(64),
    event_hash VARCHAR(64) NOT NULL,
    
    -- Metadata
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Indexes for common queries
CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_logs(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_audit_event_type ON audit_logs(event_type);
CREATE INDEX IF NOT EXISTS idx_audit_user_id ON audit_logs(user_id);
CREATE INDEX IF NOT EXISTS idx_audit_tenant_id ON audit_logs(tenant_id);
CREATE INDEX IF NOT EXISTS idx_audit_resource ON audit_logs(resource_type, resource_id);
CREATE INDEX IF NOT EXISTS idx_audit_outcome ON audit_logs(outcome);
CREATE INDEX IF NOT EXISTS idx_audit_hash ON audit_logs(event_hash);

-- Partitioning support for large deployments (optional)
-- Can partition by timestamp for better query performance

-- Daily aggregation materialized view for compliance reporting
CREATE MATERIALIZED VIEW IF NOT EXISTS audit_daily_summary AS
SELECT 
    DATE(timestamp) as date,
    tenant_id,
    event_type,
    outcome,
    COUNT(*) as event_count,
    COUNT(DISTINCT user_id) as unique_users,
    COUNT(DISTINCT ip_address) as unique_ips
FROM audit_logs
GROUP BY DATE(timestamp), tenant_id, event_type, outcome;

-- Unique index for refresh concurrently
CREATE UNIQUE INDEX IF NOT EXISTS idx_audit_daily_summary_pk 
ON audit_daily_summary(date, tenant_id, event_type, outcome);

-- Function to prevent updates/deletes (immutable)
CREATE OR REPLACE FUNCTION prevent_audit_modification()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'Audit logs are immutable and cannot be modified or deleted';
END;
$$ LANGUAGE plpgsql;

-- Triggers to enforce immutability
DROP TRIGGER IF EXISTS prevent_audit_update ON audit_logs;
CREATE TRIGGER prevent_audit_update
    BEFORE UPDATE ON audit_logs
    FOR EACH ROW
    EXECUTE FUNCTION prevent_audit_modification();

DROP TRIGGER IF EXISTS prevent_audit_delete ON audit_logs;
CREATE TRIGGER prevent_audit_delete
    BEFORE DELETE ON audit_logs
    FOR EACH ROW
    EXECUTE FUNCTION prevent_audit_modification();
"""


class PostgresAuditStorage(AuditLogStorage):
    """
    PostgreSQL-based audit log storage.
    
    Features:
    - Immutable records (UPDATE/DELETE triggers raise exceptions)
    - Automatic indexing for common query patterns
    - Hash chain verification
    - Materialized views for compliance reporting
    
    Example:
        storage = PostgresAuditStorage(
            connection_string="postgresql://user:pass@localhost/backtrack"
        )
        await storage.initialize()
        
        audit = AuditLogger(storage=storage)
    """
    
    def __init__(
        self,
        connection_string: Optional[str] = None,
        pool: Optional[asyncpg.Pool] = None,
        min_pool_size: int = 5,
        max_pool_size: int = 20,
    ):
        self._connection_string = connection_string
        self._pool = pool
        self._min_pool_size = min_pool_size
        self._max_pool_size = max_pool_size
        self._initialized = False
    
    async def initialize(self) -> None:
        """Initialize the storage (create pool and tables)."""
        if self._pool is None:
            if not self._connection_string:
                raise ValueError("Either connection_string or pool must be provided")
            
            self._pool = await asyncpg.create_pool(
                self._connection_string,
                min_size=self._min_pool_size,
                max_size=self._max_pool_size,
            )
        
        # Create tables
        async with self._pool.acquire() as conn:
            await conn.execute(CREATE_AUDIT_TABLES_SQL)
        
        self._initialized = True
        logger.info("PostgreSQL audit storage initialized")
    
    async def close(self) -> None:
        """Close the connection pool."""
        if self._pool:
            await self._pool.close()
    
    async def store(self, event: AuditEvent) -> bool:
        """
        Store an audit event.
        
        Events are immutable once stored.
        """
        if not self._initialized:
            await self.initialize()
        
        try:
            async with self._pool.acquire() as conn:
                await conn.execute(
                    """
                    INSERT INTO audit_logs (
                        event_id, event_type, timestamp, severity,
                        user_id, tenant_id, session_id, request_id,
                        ip_address, user_agent, resource_type, resource_id,
                        service_name, environment, region,
                        action, outcome, details, error_message,
                        previous_hash, event_hash
                    ) VALUES (
                        $1, $2, $3, $4, $5, $6, $7, $8, $9, $10,
                        $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21
                    )
                    """,
                    event.event_id,
                    event.event_type.value,
                    event.timestamp,
                    event.severity.value,
                    event.context.user_id,
                    event.context.tenant_id,
                    event.context.session_id,
                    event.context.request_id,
                    event.context.ip_address,
                    event.context.user_agent,
                    event.context.resource_type,
                    event.context.resource_id,
                    event.context.service_name,
                    event.context.environment,
                    event.context.region,
                    event.action,
                    event.outcome,
                    json.dumps(event.details),
                    event.error_message,
                    event.previous_hash,
                    event.event_hash,
                )
            return True
        except Exception as e:
            logger.error(f"Failed to store audit event: {e}")
            return False
    
    async def query(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        event_types: Optional[list[AuditEventType]] = None,
        user_id: Optional[str] = None,
        tenant_id: Optional[str] = None,
        limit: int = 100,
    ) -> list[AuditEvent]:
        """Query audit events with filters."""
        if not self._initialized:
            await self.initialize()
        
        # Build query dynamically
        conditions = []
        params = []
        param_idx = 1
        
        if start_time:
            conditions.append(f"timestamp >= ${param_idx}")
            params.append(start_time)
            param_idx += 1
        
        if end_time:
            conditions.append(f"timestamp <= ${param_idx}")
            params.append(end_time)
            param_idx += 1
        
        if event_types:
            placeholders = [f"${param_idx + i}" for i in range(len(event_types))]
            conditions.append(f"event_type IN ({', '.join(placeholders)})")
            params.extend([et.value for et in event_types])
            param_idx += len(event_types)
        
        if user_id:
            conditions.append(f"user_id = ${param_idx}")
            params.append(user_id)
            param_idx += 1
        
        if tenant_id:
            conditions.append(f"tenant_id = ${param_idx}")
            params.append(tenant_id)
            param_idx += 1
        
        where_clause = ""
        if conditions:
            where_clause = "WHERE " + " AND ".join(conditions)
        
        query = f"""
            SELECT 
                event_id, event_type, timestamp, severity,
                user_id, tenant_id, session_id, request_id,
                ip_address, user_agent, resource_type, resource_id,
                service_name, environment, region,
                action, outcome, details, error_message,
                previous_hash, event_hash
            FROM audit_logs
            {where_clause}
            ORDER BY timestamp DESC
            LIMIT ${param_idx}
        """
        params.append(limit)
        
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(query, *params)
        
        return [self._row_to_event(row) for row in rows]
    
    async def get_by_id(self, event_id: str) -> Optional[AuditEvent]:
        """Get a specific audit event."""
        if not self._initialized:
            await self.initialize()
        
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT 
                    event_id, event_type, timestamp, severity,
                    user_id, tenant_id, session_id, request_id,
                    ip_address, user_agent, resource_type, resource_id,
                    service_name, environment, region,
                    action, outcome, details, error_message,
                    previous_hash, event_hash
                FROM audit_logs
                WHERE event_id = $1
                """,
                event_id,
            )
        
        if row:
            return self._row_to_event(row)
        return None
    
    def _row_to_event(self, row: asyncpg.Record) -> AuditEvent:
        """Convert a database row to AuditEvent."""
        context = AuditContext(
            user_id=row["user_id"],
            tenant_id=row["tenant_id"],
            session_id=row["session_id"],
            request_id=row["request_id"],
            ip_address=row["ip_address"],
            user_agent=row["user_agent"],
            resource_type=row["resource_type"],
            resource_id=row["resource_id"],
            service_name=row["service_name"],
            environment=row["environment"],
            region=row["region"],
        )
        
        details = row["details"]
        if isinstance(details, str):
            details = json.loads(details)
        
        return AuditEvent(
            event_id=str(row["event_id"]),
            event_type=AuditEventType(row["event_type"]),
            timestamp=row["timestamp"],
            severity=AuditSeverity(row["severity"]),
            context=context,
            action=row["action"],
            outcome=row["outcome"],
            details=details,
            error_message=row["error_message"],
            previous_hash=row["previous_hash"],
            event_hash=row["event_hash"],
        )
    
    async def get_compliance_summary(
        self,
        tenant_id: str,
        start_date: datetime,
        end_date: datetime,
    ) -> dict:
        """
        Get compliance summary for a tenant.
        
        Used for SOC 2 reporting.
        """
        if not self._initialized:
            await self.initialize()
        
        async with self._pool.acquire() as conn:
            # Refresh materialized view
            await conn.execute(
                "REFRESH MATERIALIZED VIEW CONCURRENTLY audit_daily_summary"
            )
            
            # Get summary
            rows = await conn.fetch(
                """
                SELECT 
                    event_type,
                    outcome,
                    SUM(event_count) as total_events,
                    SUM(unique_users) as total_unique_users
                FROM audit_daily_summary
                WHERE tenant_id = $1
                  AND date >= $2
                  AND date <= $3
                GROUP BY event_type, outcome
                ORDER BY total_events DESC
                """,
                tenant_id,
                start_date.date(),
                end_date.date(),
            )
        
        summary = {
            "tenant_id": tenant_id,
            "period_start": start_date.isoformat(),
            "period_end": end_date.isoformat(),
            "events_by_type": {},
            "success_rate": 0.0,
            "total_events": 0,
        }
        
        success_count = 0
        total_count = 0
        
        for row in rows:
            event_type = row["event_type"]
            outcome = row["outcome"]
            count = row["total_events"]
            
            if event_type not in summary["events_by_type"]:
                summary["events_by_type"][event_type] = {
                    "success": 0,
                    "failure": 0,
                    "pending": 0,
                }
            
            summary["events_by_type"][event_type][outcome] = count
            total_count += count
            
            if outcome == "success":
                success_count += count
        
        summary["total_events"] = total_count
        if total_count > 0:
            summary["success_rate"] = success_count / total_count
        
        return summary
    
    async def verify_chain(
        self,
        tenant_id: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
    ) -> dict:
        """
        Verify the integrity of the audit log chain.
        
        Returns verification results including any gaps or tampering detected.
        """
        if not self._initialized:
            await self.initialize()
        
        events = await self.query(
            tenant_id=tenant_id,
            start_time=start_time,
            end_time=end_time,
            limit=10000,  # Verify up to 10k events at a time
        )
        
        # Reverse to chronological order
        events = list(reversed(events))
        
        result = {
            "verified": True,
            "total_events": len(events),
            "hash_mismatches": [],
            "chain_breaks": [],
        }
        
        for i, event in enumerate(events):
            # Verify individual hash
            if not event.verify_integrity():
                result["verified"] = False
                result["hash_mismatches"].append({
                    "event_id": event.event_id,
                    "timestamp": event.timestamp.isoformat(),
                })
            
            # Verify chain link
            if i > 0:
                expected_prev = events[i - 1].event_hash
                if event.previous_hash != expected_prev:
                    result["verified"] = False
                    result["chain_breaks"].append({
                        "event_id": event.event_id,
                        "timestamp": event.timestamp.isoformat(),
                        "expected_previous": expected_prev,
                        "actual_previous": event.previous_hash,
                    })
        
        return result
    
    async def export_for_audit(
        self,
        tenant_id: str,
        start_time: datetime,
        end_time: datetime,
    ) -> list[dict]:
        """
        Export audit logs in a format suitable for external auditors.
        
        Returns JSON-serializable list of events.
        """
        events = await self.query(
            tenant_id=tenant_id,
            start_time=start_time,
            end_time=end_time,
            limit=100000,  # Export up to 100k events
        )
        
        return [event.to_dict() for event in reversed(events)]
