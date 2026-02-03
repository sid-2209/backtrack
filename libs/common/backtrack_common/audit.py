"""
SOC 2 Compliant Audit Logging

Comprehensive audit logging system for SOC 2 Type II compliance.
Captures all security-relevant events with immutable records.
"""

from dataclasses import dataclass, field, asdict
from typing import Optional, Any, Literal
from datetime import datetime, timezone
from enum import Enum
import hashlib
import json
import logging
import uuid

logger = logging.getLogger(__name__)


class AuditEventType(str, Enum):
    """Categories of audit events."""
    
    # Authentication
    AUTH_LOGIN = "auth.login"
    AUTH_LOGOUT = "auth.logout"
    AUTH_LOGIN_FAILED = "auth.login_failed"
    AUTH_MFA_VERIFIED = "auth.mfa_verified"
    AUTH_MFA_FAILED = "auth.mfa_failed"
    AUTH_TOKEN_ISSUED = "auth.token_issued"
    AUTH_TOKEN_REVOKED = "auth.token_revoked"
    AUTH_PASSWORD_CHANGED = "auth.password_changed"
    AUTH_PASSWORD_RESET = "auth.password_reset"
    
    # Authorization
    AUTHZ_ACCESS_GRANTED = "authz.access_granted"
    AUTHZ_ACCESS_DENIED = "authz.access_denied"
    AUTHZ_PERMISSION_CHANGED = "authz.permission_changed"
    AUTHZ_ROLE_ASSIGNED = "authz.role_assigned"
    AUTHZ_ROLE_REMOVED = "authz.role_removed"
    
    # Data Access
    DATA_CREATE = "data.create"
    DATA_READ = "data.read"
    DATA_UPDATE = "data.update"
    DATA_DELETE = "data.delete"
    DATA_EXPORT = "data.export"
    DATA_IMPORT = "data.import"
    
    # Memory Operations
    MEMORY_STORE = "memory.store"
    MEMORY_QUERY = "memory.query"
    MEMORY_DELETE = "memory.delete"
    MEMORY_EXPORT = "memory.export"
    
    # API Operations
    API_REQUEST = "api.request"
    API_RATE_LIMITED = "api.rate_limited"
    API_KEY_CREATED = "api.key_created"
    API_KEY_REVOKED = "api.key_revoked"
    
    # Administrative
    ADMIN_CONFIG_CHANGED = "admin.config_changed"
    ADMIN_USER_CREATED = "admin.user_created"
    ADMIN_USER_DELETED = "admin.user_deleted"
    ADMIN_USER_MODIFIED = "admin.user_modified"
    ADMIN_TENANT_CREATED = "admin.tenant_created"
    ADMIN_TENANT_DELETED = "admin.tenant_deleted"
    
    # Security
    SECURITY_KEY_ROTATED = "security.key_rotated"
    SECURITY_KEY_CREATED = "security.key_created"
    SECURITY_ENCRYPTION_ENABLED = "security.encryption_enabled"
    SECURITY_ALERT = "security.alert"
    SECURITY_SUSPICIOUS_ACTIVITY = "security.suspicious_activity"
    
    # Compliance
    COMPLIANCE_GDPR_REQUEST = "compliance.gdpr_request"
    COMPLIANCE_GDPR_COMPLETED = "compliance.gdpr_completed"
    COMPLIANCE_CCPA_REQUEST = "compliance.ccpa_request"
    COMPLIANCE_HIPAA_ACCESS = "compliance.hipaa_access"
    COMPLIANCE_DATA_RETENTION = "compliance.data_retention"
    
    # System
    SYSTEM_STARTUP = "system.startup"
    SYSTEM_SHUTDOWN = "system.shutdown"
    SYSTEM_ERROR = "system.error"
    SYSTEM_BACKUP = "system.backup"
    SYSTEM_RESTORE = "system.restore"


class AuditSeverity(str, Enum):
    """Severity levels for audit events."""
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class AuditContext:
    """Context information for audit events."""
    
    # Actor information
    user_id: Optional[str] = None
    tenant_id: Optional[str] = None
    session_id: Optional[str] = None
    
    # Request information
    request_id: Optional[str] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    
    # Resource information
    resource_type: Optional[str] = None
    resource_id: Optional[str] = None
    
    # Additional context
    service_name: Optional[str] = None
    environment: Optional[str] = None
    region: Optional[str] = None


@dataclass
class AuditEvent:
    """An immutable audit log entry."""
    
    event_id: str
    event_type: AuditEventType
    timestamp: datetime
    severity: AuditSeverity
    
    # Context
    context: AuditContext
    
    # Event details
    action: str
    outcome: Literal["success", "failure", "pending"]
    
    # Additional data
    details: dict = field(default_factory=dict)
    error_message: Optional[str] = None
    
    # Integrity
    previous_hash: Optional[str] = None
    event_hash: Optional[str] = None
    
    def __post_init__(self):
        """Calculate event hash after initialization."""
        if not self.event_hash:
            self.event_hash = self._calculate_hash()
    
    def _calculate_hash(self) -> str:
        """Calculate SHA-256 hash of event for integrity."""
        data = {
            "event_id": self.event_id,
            "event_type": self.event_type.value,
            "timestamp": self.timestamp.isoformat(),
            "severity": self.severity.value,
            "user_id": self.context.user_id,
            "tenant_id": self.context.tenant_id,
            "action": self.action,
            "outcome": self.outcome,
            "details": self.details,
            "previous_hash": self.previous_hash,
        }
        content = json.dumps(data, sort_keys=True)
        return hashlib.sha256(content.encode()).hexdigest()
    
    def verify_integrity(self) -> bool:
        """Verify the event hash is correct."""
        expected = self._calculate_hash()
        return self.event_hash == expected
    
    def to_dict(self) -> dict:
        """Convert to dictionary for storage/serialization."""
        return {
            "event_id": self.event_id,
            "event_type": self.event_type.value,
            "timestamp": self.timestamp.isoformat(),
            "severity": self.severity.value,
            "context": asdict(self.context),
            "action": self.action,
            "outcome": self.outcome,
            "details": self.details,
            "error_message": self.error_message,
            "previous_hash": self.previous_hash,
            "event_hash": self.event_hash,
        }
    
    def to_json(self) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict())
    
    @classmethod
    def from_dict(cls, data: dict) -> "AuditEvent":
        """Create from dictionary."""
        return cls(
            event_id=data["event_id"],
            event_type=AuditEventType(data["event_type"]),
            timestamp=datetime.fromisoformat(data["timestamp"]),
            severity=AuditSeverity(data["severity"]),
            context=AuditContext(**data["context"]),
            action=data["action"],
            outcome=data["outcome"],
            details=data.get("details", {}),
            error_message=data.get("error_message"),
            previous_hash=data.get("previous_hash"),
            event_hash=data.get("event_hash"),
        )


class AuditLogStorage:
    """
    Abstract base for audit log storage.
    
    Implementations should ensure:
    - Write-once (append-only)
    - Tamper-evident
    - High availability
    """
    
    async def store(self, event: AuditEvent) -> bool:
        """Store an audit event."""
        raise NotImplementedError
    
    async def query(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        event_types: Optional[list[AuditEventType]] = None,
        user_id: Optional[str] = None,
        tenant_id: Optional[str] = None,
        limit: int = 100,
    ) -> list[AuditEvent]:
        """Query audit events."""
        raise NotImplementedError
    
    async def get_by_id(self, event_id: str) -> Optional[AuditEvent]:
        """Get a specific event by ID."""
        raise NotImplementedError


class InMemoryAuditStorage(AuditLogStorage):
    """In-memory audit storage for testing."""
    
    def __init__(self):
        self._events: list[AuditEvent] = []
        self._by_id: dict[str, AuditEvent] = {}
    
    async def store(self, event: AuditEvent) -> bool:
        self._events.append(event)
        self._by_id[event.event_id] = event
        return True
    
    async def query(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        event_types: Optional[list[AuditEventType]] = None,
        user_id: Optional[str] = None,
        tenant_id: Optional[str] = None,
        limit: int = 100,
    ) -> list[AuditEvent]:
        results = []
        
        for event in reversed(self._events):
            if start_time and event.timestamp < start_time:
                continue
            if end_time and event.timestamp > end_time:
                continue
            if event_types and event.event_type not in event_types:
                continue
            if user_id and event.context.user_id != user_id:
                continue
            if tenant_id and event.context.tenant_id != tenant_id:
                continue
            
            results.append(event)
            
            if len(results) >= limit:
                break
        
        return results
    
    async def get_by_id(self, event_id: str) -> Optional[AuditEvent]:
        return self._by_id.get(event_id)


class AuditLogger:
    """
    Main audit logging interface.
    
    Provides:
    - Automatic event chaining (hash chain)
    - Context propagation
    - Async storage
    - Convenience methods for common events
    
    Example:
        audit = AuditLogger(storage=PostgresAuditStorage(...))
        
        # Log authentication
        await audit.log_auth_success(
            user_id="user_123",
            ip_address="192.168.1.1"
        )
        
        # Log data access
        await audit.log_data_access(
            user_id="user_123",
            tenant_id="tenant_456",
            resource_type="memory",
            resource_id="mem_789",
            action="read"
        )
    """
    
    def __init__(
        self,
        storage: Optional[AuditLogStorage] = None,
        service_name: str = "backtrack",
        environment: str = "production",
    ):
        self._storage = storage or InMemoryAuditStorage()
        self._service_name = service_name
        self._environment = environment
        self._last_hash: Optional[str] = None
    
    async def log(
        self,
        event_type: AuditEventType,
        action: str,
        outcome: Literal["success", "failure", "pending"] = "success",
        severity: AuditSeverity = AuditSeverity.INFO,
        context: Optional[AuditContext] = None,
        details: Optional[dict] = None,
        error_message: Optional[str] = None,
    ) -> AuditEvent:
        """
        Log an audit event.
        
        Args:
            event_type: Type of event
            action: Description of action taken
            outcome: Result of the action
            severity: Severity level
            context: Audit context (user, tenant, request info)
            details: Additional event details
            error_message: Error message if outcome is failure
        
        Returns:
            The created AuditEvent
        """
        context = context or AuditContext()
        context.service_name = self._service_name
        context.environment = self._environment
        
        event = AuditEvent(
            event_id=str(uuid.uuid4()),
            event_type=event_type,
            timestamp=datetime.now(timezone.utc),
            severity=severity,
            context=context,
            action=action,
            outcome=outcome,
            details=details or {},
            error_message=error_message,
            previous_hash=self._last_hash,
        )
        
        # Store and update chain
        await self._storage.store(event)
        self._last_hash = event.event_hash
        
        # Also log to standard logger for real-time monitoring
        log_func = getattr(logger, severity.value, logger.info)
        log_func(f"AUDIT: [{event_type.value}] {action} - {outcome}")
        
        return event
    
    # Convenience methods for common events
    
    async def log_auth_success(
        self,
        user_id: str,
        ip_address: Optional[str] = None,
        method: str = "password",
    ) -> AuditEvent:
        """Log successful authentication."""
        return await self.log(
            event_type=AuditEventType.AUTH_LOGIN,
            action=f"User authenticated via {method}",
            outcome="success",
            context=AuditContext(user_id=user_id, ip_address=ip_address),
            details={"method": method},
        )
    
    async def log_auth_failure(
        self,
        user_id: Optional[str],
        ip_address: Optional[str] = None,
        reason: str = "invalid_credentials",
    ) -> AuditEvent:
        """Log failed authentication."""
        return await self.log(
            event_type=AuditEventType.AUTH_LOGIN_FAILED,
            action=f"Authentication failed: {reason}",
            outcome="failure",
            severity=AuditSeverity.WARNING,
            context=AuditContext(user_id=user_id, ip_address=ip_address),
            details={"reason": reason},
            error_message=reason,
        )
    
    async def log_data_access(
        self,
        user_id: str,
        tenant_id: str,
        resource_type: str,
        resource_id: str,
        action: Literal["create", "read", "update", "delete"],
        success: bool = True,
    ) -> AuditEvent:
        """Log data access event."""
        event_type = {
            "create": AuditEventType.DATA_CREATE,
            "read": AuditEventType.DATA_READ,
            "update": AuditEventType.DATA_UPDATE,
            "delete": AuditEventType.DATA_DELETE,
        }[action]
        
        return await self.log(
            event_type=event_type,
            action=f"{action.capitalize()} {resource_type}/{resource_id}",
            outcome="success" if success else "failure",
            context=AuditContext(
                user_id=user_id,
                tenant_id=tenant_id,
                resource_type=resource_type,
                resource_id=resource_id,
            ),
        )
    
    async def log_memory_operation(
        self,
        user_id: str,
        tenant_id: str,
        memory_id: str,
        operation: Literal["store", "query", "delete", "export"],
        success: bool = True,
        query_text: Optional[str] = None,
        result_count: Optional[int] = None,
    ) -> AuditEvent:
        """Log memory operation."""
        event_type = {
            "store": AuditEventType.MEMORY_STORE,
            "query": AuditEventType.MEMORY_QUERY,
            "delete": AuditEventType.MEMORY_DELETE,
            "export": AuditEventType.MEMORY_EXPORT,
        }[operation]
        
        details = {}
        if query_text:
            details["query_text"] = query_text[:200]  # Truncate for privacy
        if result_count is not None:
            details["result_count"] = result_count
        
        return await self.log(
            event_type=event_type,
            action=f"Memory {operation}: {memory_id}",
            outcome="success" if success else "failure",
            context=AuditContext(
                user_id=user_id,
                tenant_id=tenant_id,
                resource_type="memory",
                resource_id=memory_id,
            ),
            details=details,
        )
    
    async def log_api_request(
        self,
        request_id: str,
        user_id: Optional[str],
        tenant_id: Optional[str],
        method: str,
        path: str,
        status_code: int,
        latency_ms: float,
        ip_address: Optional[str] = None,
    ) -> AuditEvent:
        """Log API request."""
        return await self.log(
            event_type=AuditEventType.API_REQUEST,
            action=f"{method} {path} -> {status_code}",
            outcome="success" if status_code < 400 else "failure",
            severity=AuditSeverity.INFO if status_code < 400 else AuditSeverity.WARNING,
            context=AuditContext(
                user_id=user_id,
                tenant_id=tenant_id,
                request_id=request_id,
                ip_address=ip_address,
            ),
            details={
                "method": method,
                "path": path,
                "status_code": status_code,
                "latency_ms": latency_ms,
            },
        )
    
    async def log_security_event(
        self,
        event_subtype: str,
        description: str,
        user_id: Optional[str] = None,
        tenant_id: Optional[str] = None,
        severity: AuditSeverity = AuditSeverity.WARNING,
        details: Optional[dict] = None,
    ) -> AuditEvent:
        """Log security-related event."""
        return await self.log(
            event_type=AuditEventType.SECURITY_ALERT,
            action=f"Security: {event_subtype} - {description}",
            outcome="pending",
            severity=severity,
            context=AuditContext(user_id=user_id, tenant_id=tenant_id),
            details={"subtype": event_subtype, **(details or {})},
        )
    
    async def log_compliance_request(
        self,
        regulation: Literal["gdpr", "ccpa", "hipaa"],
        request_type: str,
        user_id: str,
        tenant_id: str,
        data_subject_id: Optional[str] = None,
    ) -> AuditEvent:
        """Log compliance-related request."""
        event_type = {
            "gdpr": AuditEventType.COMPLIANCE_GDPR_REQUEST,
            "ccpa": AuditEventType.COMPLIANCE_CCPA_REQUEST,
            "hipaa": AuditEventType.COMPLIANCE_HIPAA_ACCESS,
        }[regulation]
        
        return await self.log(
            event_type=event_type,
            action=f"{regulation.upper()} {request_type} request",
            outcome="pending",
            severity=AuditSeverity.INFO,
            context=AuditContext(user_id=user_id, tenant_id=tenant_id),
            details={
                "regulation": regulation,
                "request_type": request_type,
                "data_subject_id": data_subject_id,
            },
        )
    
    async def query(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        event_types: Optional[list[AuditEventType]] = None,
        user_id: Optional[str] = None,
        tenant_id: Optional[str] = None,
        limit: int = 100,
    ) -> list[AuditEvent]:
        """Query audit logs."""
        return await self._storage.query(
            start_time=start_time,
            end_time=end_time,
            event_types=event_types,
            user_id=user_id,
            tenant_id=tenant_id,
            limit=limit,
        )
    
    def verify_chain_integrity(self, events: list[AuditEvent]) -> bool:
        """Verify the integrity of a chain of events."""
        for i, event in enumerate(events):
            # Verify event hash
            if not event.verify_integrity():
                logger.error(f"Event {event.event_id} failed hash verification")
                return False
            
            # Verify chain
            if i > 0:
                expected_prev = events[i - 1].event_hash
                if event.previous_hash != expected_prev:
                    logger.error(f"Event {event.event_id} has broken chain link")
                    return False
        
        return True


# Global audit logger instance
_audit_logger: Optional[AuditLogger] = None


def get_audit_logger() -> AuditLogger:
    """Get the global audit logger instance."""
    global _audit_logger
    if _audit_logger is None:
        _audit_logger = AuditLogger()
    return _audit_logger


def set_audit_logger(logger: AuditLogger) -> None:
    """Set the global audit logger instance."""
    global _audit_logger
    _audit_logger = logger
