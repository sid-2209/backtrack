"""
Backtrack Common Library

Shared utilities for Backtrack services.
"""

from backtrack_common.auth import (
    AuthConfig,
    AuthService,
    Permission,
    Role,
    TokenPayload,
    APIKey,
    ROLE_PERMISSIONS,
)
from backtrack_common.middleware import (
    get_current_auth,
    require_permissions,
    require_role,
    require_tenant,
    rate_limit,
    RateLimiter,
)
from backtrack_common.audit import (
    AuditEvent,
    AuditEventType,
    AuditSeverity,
    AuditContext,
    AuditLogger,
    AuditLogStorage,
    InMemoryAuditStorage,
    get_audit_logger,
    set_audit_logger,
)
from backtrack_common.audit_postgres import PostgresAuditStorage
from backtrack_common.compliance import (
    ComplianceStandard,
    ComplianceReport,
    ComplianceReporter,
    ControlEvidence,
)
from backtrack_common.tenant_isolation import (
    TenantEncryptionConfig,
    TenantKey,
    EncryptedData,
    KeyDerivationService,
    TenantKeyManager,
    TenantDataEncryption,
    TenantIsolationMiddleware,
    TenantContext,
    get_current_tenant,
)

__version__ = "0.1.0"

__all__ = [
    # Auth
    "AuthConfig",
    "AuthService",
    "Permission",
    "Role",
    "TokenPayload",
    "APIKey",
    "ROLE_PERMISSIONS",
    # Middleware
    "get_current_auth",
    "require_permissions",
    "require_role",
    "require_tenant",
    "rate_limit",
    "RateLimiter",
    # Audit
    "AuditEvent",
    "AuditEventType",
    "AuditSeverity",
    "AuditContext",
    "AuditLogger",
    "AuditLogStorage",
    "InMemoryAuditStorage",
    "PostgresAuditStorage",
    "get_audit_logger",
    "set_audit_logger",
    # Compliance
    "ComplianceStandard",
    "ComplianceReport",
    "ComplianceReporter",
    "ControlEvidence",
    # Tenant Isolation
    "TenantEncryptionConfig",
    "TenantKey",
    "EncryptedData",
    "KeyDerivationService",
    "TenantKeyManager",
    "TenantDataEncryption",
    "TenantIsolationMiddleware",
    "TenantContext",
    "get_current_tenant",
]
