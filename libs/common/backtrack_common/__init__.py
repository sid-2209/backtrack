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
]
