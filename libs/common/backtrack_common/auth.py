"""
Backtrack Authentication and Authorization

JWT-based authentication with RBAC support.
"""

import hashlib
import hmac
import secrets
import time
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Optional

import jwt
from pydantic import BaseModel, Field


class Permission(str, Enum):
    """Available permissions in Backtrack."""
    # Memory operations
    MEMORY_READ = "memory:read"
    MEMORY_WRITE = "memory:write"
    MEMORY_DELETE = "memory:delete"
    
    # Visual operations
    VISUAL_READ = "visual:read"
    VISUAL_WRITE = "visual:write"
    VISUAL_DELETE = "visual:delete"
    
    # Video operations
    VIDEO_READ = "video:read"
    VIDEO_WRITE = "video:write"
    VIDEO_DELETE = "video:delete"
    
    # Attention operations
    ATTENTION_READ = "attention:read"
    ATTENTION_WRITE = "attention:write"
    
    # Admin operations
    ADMIN_READ = "admin:read"
    ADMIN_WRITE = "admin:write"
    USER_MANAGE = "user:manage"
    
    # Compliance
    COMPLIANCE_READ = "compliance:read"
    COMPLIANCE_WRITE = "compliance:write"


class Role(str, Enum):
    """Predefined roles."""
    ADMIN = "admin"
    USER = "user"
    VIEWER = "viewer"
    SERVICE = "service"


# Role to permissions mapping
ROLE_PERMISSIONS = {
    Role.ADMIN: [p for p in Permission],  # All permissions
    Role.USER: [
        Permission.MEMORY_READ,
        Permission.MEMORY_WRITE,
        Permission.VISUAL_READ,
        Permission.VISUAL_WRITE,
        Permission.VIDEO_READ,
        Permission.VIDEO_WRITE,
        Permission.ATTENTION_READ,
        Permission.ATTENTION_WRITE,
    ],
    Role.VIEWER: [
        Permission.MEMORY_READ,
        Permission.VISUAL_READ,
        Permission.VIDEO_READ,
        Permission.ATTENTION_READ,
    ],
    Role.SERVICE: [
        Permission.MEMORY_READ,
        Permission.MEMORY_WRITE,
        Permission.VISUAL_READ,
        Permission.VISUAL_WRITE,
        Permission.VIDEO_READ,
        Permission.VIDEO_WRITE,
        Permission.ATTENTION_READ,
        Permission.ATTENTION_WRITE,
    ],
}


class TokenPayload(BaseModel):
    """JWT token payload."""
    sub: str  # Subject (user_id or service_id)
    iss: str = "backtrack"  # Issuer
    aud: str = "backtrack-api"  # Audience
    exp: int  # Expiration timestamp
    iat: int  # Issued at timestamp
    
    # Backtrack-specific claims
    role: Role
    permissions: list[Permission] = Field(default_factory=list)
    tenant_id: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class APIKey(BaseModel):
    """API key model."""
    id: str
    key_hash: str
    name: str
    owner_id: str
    role: Role
    permissions: list[Permission]
    tenant_id: Optional[str] = None
    created_at: datetime
    expires_at: Optional[datetime] = None
    last_used_at: Optional[datetime] = None
    is_active: bool = True


class AuthConfig(BaseModel):
    """Authentication configuration."""
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 30
    api_key_prefix: str = "bt_"


class AuthService:
    """
    Authentication and authorization service.
    
    Example:
        ```python
        auth = AuthService(config=AuthConfig(jwt_secret="..."))
        
        # Create token
        token = auth.create_access_token(
            user_id="user_123",
            role=Role.USER,
        )
        
        # Verify token
        payload = auth.verify_token(token)
        
        # Check permission
        if auth.has_permission(payload, Permission.VISUAL_WRITE):
            # Allow operation
            pass
        ```
    """
    
    def __init__(self, config: AuthConfig):
        self.config = config
        self._api_keys: dict[str, APIKey] = {}
    
    def create_access_token(
        self,
        user_id: str,
        role: Role,
        additional_permissions: Optional[list[Permission]] = None,
        tenant_id: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> str:
        """Create a JWT access token."""
        now = int(time.time())
        expire = now + (self.config.access_token_expire_minutes * 60)
        
        # Get permissions for role
        permissions = list(ROLE_PERMISSIONS.get(role, []))
        if additional_permissions:
            permissions.extend(additional_permissions)
        permissions = list(set(permissions))  # Dedupe
        
        payload = TokenPayload(
            sub=user_id,
            exp=expire,
            iat=now,
            role=role,
            permissions=permissions,
            tenant_id=tenant_id,
            metadata=metadata or {},
        )
        
        return jwt.encode(
            payload.model_dump(),
            self.config.jwt_secret,
            algorithm=self.config.jwt_algorithm,
        )
    
    def create_refresh_token(
        self,
        user_id: str,
        role: Role,
    ) -> str:
        """Create a refresh token."""
        now = int(time.time())
        expire = now + (self.config.refresh_token_expire_days * 24 * 60 * 60)
        
        payload = {
            "sub": user_id,
            "exp": expire,
            "iat": now,
            "type": "refresh",
            "role": role.value,
        }
        
        return jwt.encode(
            payload,
            self.config.jwt_secret,
            algorithm=self.config.jwt_algorithm,
        )
    
    def verify_token(self, token: str) -> Optional[TokenPayload]:
        """Verify and decode a JWT token."""
        try:
            payload = jwt.decode(
                token,
                self.config.jwt_secret,
                algorithms=[self.config.jwt_algorithm],
                audience="backtrack-api",
            )
            return TokenPayload(**payload)
        except jwt.ExpiredSignatureError:
            return None
        except jwt.InvalidTokenError:
            return None
    
    def refresh_access_token(self, refresh_token: str) -> Optional[str]:
        """Refresh an access token using a refresh token."""
        try:
            payload = jwt.decode(
                refresh_token,
                self.config.jwt_secret,
                algorithms=[self.config.jwt_algorithm],
            )
            
            if payload.get("type") != "refresh":
                return None
            
            return self.create_access_token(
                user_id=payload["sub"],
                role=Role(payload["role"]),
            )
        except jwt.InvalidTokenError:
            return None
    
    def create_api_key(
        self,
        name: str,
        owner_id: str,
        role: Role,
        permissions: Optional[list[Permission]] = None,
        tenant_id: Optional[str] = None,
        expires_in_days: Optional[int] = None,
    ) -> tuple[str, APIKey]:
        """Create a new API key."""
        # Generate key
        key_id = secrets.token_hex(8)
        key_secret = secrets.token_hex(24)
        full_key = f"{self.config.api_key_prefix}{key_id}_{key_secret}"
        
        # Hash the key for storage
        key_hash = hashlib.sha256(full_key.encode()).hexdigest()
        
        # Get permissions
        perms = permissions or list(ROLE_PERMISSIONS.get(role, []))
        
        # Calculate expiration
        expires_at = None
        if expires_in_days:
            expires_at = datetime.utcnow() + timedelta(days=expires_in_days)
        
        api_key = APIKey(
            id=key_id,
            key_hash=key_hash,
            name=name,
            owner_id=owner_id,
            role=role,
            permissions=perms,
            tenant_id=tenant_id,
            created_at=datetime.utcnow(),
            expires_at=expires_at,
        )
        
        # Store (in production, this would go to a database)
        self._api_keys[key_hash] = api_key
        
        return full_key, api_key
    
    def verify_api_key(self, api_key: str) -> Optional[APIKey]:
        """Verify an API key."""
        if not api_key.startswith(self.config.api_key_prefix):
            return None
        
        key_hash = hashlib.sha256(api_key.encode()).hexdigest()
        stored_key = self._api_keys.get(key_hash)
        
        if not stored_key:
            return None
        
        if not stored_key.is_active:
            return None
        
        if stored_key.expires_at and stored_key.expires_at < datetime.utcnow():
            return None
        
        # Update last used
        stored_key.last_used_at = datetime.utcnow()
        
        return stored_key
    
    def has_permission(
        self,
        auth: TokenPayload | APIKey,
        permission: Permission,
    ) -> bool:
        """Check if authenticated entity has a permission."""
        if isinstance(auth, TokenPayload):
            return permission in auth.permissions
        elif isinstance(auth, APIKey):
            return permission in auth.permissions
        return False
    
    def require_permissions(
        self,
        auth: TokenPayload | APIKey,
        *required: Permission,
    ) -> bool:
        """Check if all required permissions are present."""
        return all(self.has_permission(auth, p) for p in required)
    
    def is_tenant_authorized(
        self,
        auth: TokenPayload | APIKey,
        tenant_id: str,
    ) -> bool:
        """Check if authenticated entity can access a tenant."""
        if isinstance(auth, TokenPayload):
            # Admins can access all tenants
            if auth.role == Role.ADMIN:
                return True
            return auth.tenant_id == tenant_id
        elif isinstance(auth, APIKey):
            if auth.role == Role.ADMIN:
                return True
            return auth.tenant_id == tenant_id
        return False


# FastAPI dependency for authentication
def get_auth_service() -> AuthService:
    """Get the authentication service (FastAPI dependency)."""
    from functools import lru_cache
    import os
    
    @lru_cache
    def _get_service():
        return AuthService(
            config=AuthConfig(
                jwt_secret=os.getenv("JWT_SECRET", "dev-secret-change-in-production"),
            )
        )
    
    return _get_service()
