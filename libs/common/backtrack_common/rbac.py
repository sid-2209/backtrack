"""
Backtrack Enterprise RBAC System

Role-Based Access Control for enterprise memory management.
Supports fine-grained permissions, tenant isolation, and audit logging.
"""

from __future__ import annotations

import hashlib
import secrets
import time
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Optional
from dataclasses import dataclass, field
from functools import wraps
import logging
import json

import jwt
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


# =============================================================================
# Permission System
# =============================================================================

class Permission(str, Enum):
    """Available permissions in the system."""
    
    # Memory permissions
    MEMORY_CREATE = "memory:create"
    MEMORY_READ = "memory:read"
    MEMORY_UPDATE = "memory:update"
    MEMORY_DELETE = "memory:delete"
    MEMORY_LIST = "memory:list"
    
    # Scene graph permissions
    SCENE_GRAPH_READ = "scene_graph:read"
    SCENE_GRAPH_CREATE = "scene_graph:create"
    SCENE_GRAPH_QUERY = "scene_graph:query"
    
    # Attention permissions
    ATTENTION_READ = "attention:read"
    ATTENTION_CREATE = "attention:create"
    ATTENTION_QUERY = "attention:query"
    
    # Video permissions
    VIDEO_CREATE = "video:create"
    VIDEO_READ = "video:read"
    VIDEO_QUERY = "video:query"
    VIDEO_DELETE = "video:delete"
    
    # Admin permissions
    ADMIN_USERS = "admin:users"
    ADMIN_ROLES = "admin:roles"
    ADMIN_TENANTS = "admin:tenants"
    ADMIN_AUDIT = "admin:audit"
    ADMIN_SETTINGS = "admin:settings"
    
    # Audit permissions
    AUDIT_READ = "audit:read"
    
    # API key management
    API_KEY_CREATE = "api_key:create"
    API_KEY_REVOKE = "api_key:revoke"
    API_KEY_LIST = "api_key:list"
    
    # Wildcard
    ALL = "*"


class Role(BaseModel):
    """A role with a set of permissions."""
    
    id: str
    name: str
    description: str
    permissions: list[Permission]
    tenant_id: Optional[str] = None  # None = global role
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    def has_permission(self, permission: Permission) -> bool:
        """Check if role has a specific permission."""
        if Permission.ALL in self.permissions:
            return True
        return permission in self.permissions


# =============================================================================
# Predefined Roles
# =============================================================================

PREDEFINED_ROLES = {
    "admin": Role(
        id="role_admin",
        name="Admin",
        description="Full administrative access",
        permissions=[Permission.ALL],
    ),
    "developer": Role(
        id="role_developer",
        name="Developer",
        description="Standard developer access",
        permissions=[
            Permission.MEMORY_CREATE,
            Permission.MEMORY_READ,
            Permission.MEMORY_UPDATE,
            Permission.MEMORY_DELETE,
            Permission.MEMORY_LIST,
            Permission.SCENE_GRAPH_READ,
            Permission.SCENE_GRAPH_CREATE,
            Permission.SCENE_GRAPH_QUERY,
            Permission.ATTENTION_CREATE,
            Permission.ATTENTION_READ,
            Permission.ATTENTION_QUERY,
            Permission.VIDEO_CREATE,
            Permission.VIDEO_READ,
            Permission.VIDEO_QUERY,
            Permission.API_KEY_CREATE,
            Permission.API_KEY_LIST,
        ],
    ),
    "analyst": Role(
        id="role_analyst",
        name="Analyst",
        description="Read-only access for analysis",
        permissions=[
            Permission.MEMORY_READ,
            Permission.MEMORY_LIST,
            Permission.SCENE_GRAPH_READ,
            Permission.SCENE_GRAPH_QUERY,
            Permission.ATTENTION_READ,
            Permission.ATTENTION_QUERY,
            Permission.VIDEO_READ,
            Permission.VIDEO_QUERY,
        ],
    ),
    "auditor": Role(
        id="role_auditor",
        name="Auditor",
        description="Access to audit logs and compliance data",
        permissions=[
            Permission.MEMORY_READ,
            Permission.AUDIT_READ,
        ],
    ),
    "service": Role(
        id="role_service",
        name="Service Account",
        description="For automated service-to-service access",
        permissions=[
            Permission.MEMORY_CREATE,
            Permission.MEMORY_READ,
            Permission.SCENE_GRAPH_CREATE,
            Permission.SCENE_GRAPH_READ,
            Permission.ATTENTION_CREATE,
            Permission.VIDEO_CREATE,
            Permission.VIDEO_READ,
        ],
    ),
}


# =============================================================================
# User and Tenant Models
# =============================================================================

class User(BaseModel):
    """A user in the system."""
    
    id: str
    email: str
    name: str
    tenant_id: str
    role_ids: list[str] = Field(default_factory=list)
    custom_permissions: list[Permission] = Field(default_factory=list)
    
    # Status
    is_active: bool = True
    is_verified: bool = False
    
    # Metadata
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_login_at: Optional[datetime] = None


class Tenant(BaseModel):
    """A tenant (organization) in the system."""
    
    id: str
    name: str
    slug: str  # URL-safe identifier
    
    # Subscription/limits
    plan: str = "free"  # free, pro, enterprise
    memory_limit: Optional[int] = None  # Max memories
    storage_limit_gb: Optional[float] = None
    
    # Settings
    settings: dict[str, Any] = Field(default_factory=dict)
    
    # Compliance
    data_residency: str = "us"  # Region for data storage
    encryption_key_id: Optional[str] = None  # Custom encryption key
    
    # Status
    is_active: bool = True
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class APIKey(BaseModel):
    """An API key for authentication."""
    
    id: str
    key_prefix: str  # First 8 chars for identification
    key_hash: str  # SHA-256 hash of full key
    
    user_id: str
    tenant_id: str
    name: str
    
    # Permissions (subset of user's permissions)
    scopes: list[Permission] = Field(default_factory=list)
    
    # Limits
    rate_limit: Optional[int] = None  # Requests per minute
    expires_at: Optional[datetime] = None
    
    # Status
    is_active: bool = True
    last_used_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# =============================================================================
# Auth Context
# =============================================================================

@dataclass
class AuthContext:
    """Authentication context for a request."""
    
    user: User
    tenant: Tenant
    api_key: Optional[APIKey] = None
    roles: list[Role] = field(default_factory=list)
    
    # Request metadata
    request_id: str = ""
    ip_address: str = ""
    user_agent: str = ""
    
    def has_permission(self, permission: Permission) -> bool:
        """Check if context has a specific permission."""
        # Check custom permissions
        if permission in self.user.custom_permissions:
            return True
        
        # Check API key scopes if present
        if self.api_key and self.api_key.scopes:
            return permission in self.api_key.scopes
        
        # Check role permissions
        for role in self.roles:
            if role.has_permission(permission):
                return True
        
        return False
    
    def can_access_user(self, user_id: str) -> bool:
        """Check if context can access a specific user's data."""
        # Admin can access all
        if self.has_permission(Permission.ADMIN_USERS):
            return True
        
        # Users can access their own data
        return self.user.id == user_id
    
    def can_access_tenant(self, tenant_id: str) -> bool:
        """Check if context can access a specific tenant's data."""
        # Admin can access all tenants
        if self.has_permission(Permission.ADMIN_TENANTS):
            return True
        
        # Users can only access their own tenant
        return self.tenant.id == tenant_id


# =============================================================================
# RBAC Service
# =============================================================================

class RBACService:
    """
    Role-Based Access Control service.
    
    Handles authentication, authorization, and audit logging.
    """
    
    def __init__(
        self,
        jwt_secret: str,
        jwt_algorithm: str = "HS256",
        token_expiry_hours: int = 24,
        audit_logger: Optional[logging.Logger] = None,
    ):
        self.jwt_secret = jwt_secret
        self.jwt_algorithm = jwt_algorithm
        self.token_expiry_hours = token_expiry_hours
        self.audit_logger = audit_logger or logger
        
        # In-memory stores (replace with database in production)
        self._users: dict[str, User] = {}
        self._tenants: dict[str, Tenant] = {}
        self._api_keys: dict[str, APIKey] = {}
        self._roles: dict[str, Role] = dict(PREDEFINED_ROLES)
    
    # =========================================================================
    # API Key Management
    # =========================================================================
    
    def create_api_key(
        self,
        user: User,
        name: str,
        scopes: Optional[list[Permission]] = None,
        expires_in_days: Optional[int] = None,
    ) -> tuple[str, APIKey]:
        """
        Create a new API key for a user.
        
        Returns:
            Tuple of (raw_key, api_key_object)
        """
        # Generate key
        raw_key = f"bt_{secrets.token_urlsafe(32)}"
        key_prefix = raw_key[:10]
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
        
        # Create API key object
        api_key = APIKey(
            id=f"key_{secrets.token_hex(8)}",
            key_prefix=key_prefix,
            key_hash=key_hash,
            user_id=user.id,
            tenant_id=user.tenant_id,
            name=name,
            scopes=scopes or [],
            expires_at=(
                datetime.now(timezone.utc) + timedelta(days=expires_in_days)
                if expires_in_days
                else None
            ),
        )
        
        self._api_keys[api_key.id] = api_key
        
        self._audit_log(
            action="api_key.created",
            user_id=user.id,
            details={"key_id": api_key.id, "name": name},
        )
        
        return raw_key, api_key
    
    def validate_api_key(self, raw_key: str) -> Optional[APIKey]:
        """Validate an API key and return the key object if valid."""
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
        
        for api_key in self._api_keys.values():
            if api_key.key_hash == key_hash:
                # Check if active
                if not api_key.is_active:
                    return None
                
                # Check expiration
                if api_key.expires_at and api_key.expires_at < datetime.now(timezone.utc):
                    return None
                
                # Update last used
                api_key.last_used_at = datetime.now(timezone.utc)
                
                return api_key
        
        return None
    
    def revoke_api_key(self, key_id: str, user: User) -> bool:
        """Revoke an API key."""
        api_key = self._api_keys.get(key_id)
        if not api_key:
            return False
        
        # Check ownership
        if api_key.user_id != user.id and Permission.ADMIN_USERS not in self._get_user_permissions(user):
            return False
        
        api_key.is_active = False
        
        self._audit_log(
            action="api_key.revoked",
            user_id=user.id,
            details={"key_id": key_id},
        )
        
        return True
    
    # =========================================================================
    # Token Management
    # =========================================================================
    
    def create_access_token(self, user: User) -> str:
        """Create a JWT access token for a user."""
        payload = {
            "sub": user.id,
            "tenant_id": user.tenant_id,
            "email": user.email,
            "roles": user.role_ids,
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(hours=self.token_expiry_hours),
        }
        
        return jwt.encode(payload, self.jwt_secret, algorithm=self.jwt_algorithm)
    
    def validate_token(self, token: str) -> Optional[dict]:
        """Validate a JWT token and return the payload."""
        try:
            payload = jwt.decode(
                token,
                self.jwt_secret,
                algorithms=[self.jwt_algorithm],
            )
            return payload
        except jwt.ExpiredSignatureError:
            logger.warning("Token expired")
            return None
        except jwt.InvalidTokenError as e:
            logger.warning(f"Invalid token: {e}")
            return None
    
    # =========================================================================
    # Authorization
    # =========================================================================
    
    def get_auth_context(
        self,
        token: Optional[str] = None,
        api_key: Optional[str] = None,
        request_id: str = "",
        ip_address: str = "",
        user_agent: str = "",
    ) -> Optional[AuthContext]:
        """Build authentication context from token or API key."""
        user = None
        tenant = None
        api_key_obj = None
        
        if api_key:
            # Validate API key
            api_key_obj = self.validate_api_key(api_key)
            if not api_key_obj:
                return None
            
            user = self._users.get(api_key_obj.user_id)
            tenant = self._tenants.get(api_key_obj.tenant_id)
            
        elif token:
            # Validate JWT
            payload = self.validate_token(token)
            if not payload:
                return None
            
            user = self._users.get(payload.get("sub"))
            tenant = self._tenants.get(payload.get("tenant_id"))
        
        if not user or not tenant:
            return None
        
        # Get roles
        roles = [
            self._roles[role_id]
            for role_id in user.role_ids
            if role_id in self._roles
        ]
        
        return AuthContext(
            user=user,
            tenant=tenant,
            api_key=api_key_obj,
            roles=roles,
            request_id=request_id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
    
    def check_permission(
        self,
        context: AuthContext,
        permission: Permission,
        resource_user_id: Optional[str] = None,
        resource_tenant_id: Optional[str] = None,
    ) -> bool:
        """
        Check if context has permission to perform an action.
        
        Args:
            context: Auth context
            permission: Required permission
            resource_user_id: User ID of the resource being accessed
            resource_tenant_id: Tenant ID of the resource being accessed
        
        Returns:
            True if authorized
        """
        # Check basic permission
        if not context.has_permission(permission):
            return False
        
        # Check tenant access
        if resource_tenant_id and not context.can_access_tenant(resource_tenant_id):
            return False
        
        # Check user access (for user-specific resources)
        if resource_user_id and not context.can_access_user(resource_user_id):
            # Allow if they have admin permission or it's a list operation
            if not context.has_permission(Permission.ADMIN_USERS):
                return False
        
        return True
    
    # =========================================================================
    # Helpers
    # =========================================================================
    
    def _get_user_permissions(self, user: User) -> set[Permission]:
        """Get all permissions for a user."""
        permissions = set(user.custom_permissions)
        
        for role_id in user.role_ids:
            role = self._roles.get(role_id)
            if role:
                permissions.update(role.permissions)
        
        return permissions
    
    def _audit_log(
        self,
        action: str,
        user_id: str,
        details: Optional[dict] = None,
    ) -> None:
        """Log an audit event."""
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action": action,
            "user_id": user_id,
            "details": details or {},
        }
        self.audit_logger.info(f"AUDIT: {json.dumps(event)}")


# =============================================================================
# FastAPI Dependency
# =============================================================================

def require_permission(permission: Permission):
    """
    FastAPI dependency for permission checking.
    
    Usage:
        @app.get("/memories")
        async def list_memories(
            auth: AuthContext = Depends(require_permission(Permission.MEMORY_LIST))
        ):
            ...
    """
    def dependency(
        # These would come from request headers
        authorization: str = None,
        x_api_key: str = None,
    ):
        # This is a placeholder - actual implementation would use FastAPI's
        # dependency injection and the RBACService
        raise NotImplementedError("Use with FastAPI dependency injection")
    
    return dependency


# =============================================================================
# Decorators for service methods
# =============================================================================

def requires_permission(permission: Permission):
    """
    Decorator to check permission before method execution.
    
    Usage:
        @requires_permission(Permission.MEMORY_CREATE)
        async def create_memory(self, auth: AuthContext, ...):
            ...
    """
    def decorator(func):
        @wraps(func)
        async def wrapper(self, auth: AuthContext, *args, **kwargs):
            if not auth.has_permission(permission):
                raise PermissionError(
                    f"Missing permission: {permission.value}"
                )
            return await func(self, auth, *args, **kwargs)
        return wrapper
    return decorator
