"""
FastAPI Authentication Middleware

Middleware for JWT and API key authentication.
"""

from typing import Callable, Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer

from .auth import (
    APIKey,
    AuthService,
    Permission,
    Role,
    TokenPayload,
    get_auth_service,
)


# Security schemes
bearer_scheme = HTTPBearer(auto_error=False)
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def get_current_auth(
    request: Request,
    bearer_token: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    api_key: Optional[str] = Depends(api_key_header),
    auth_service: AuthService = Depends(get_auth_service),
) -> TokenPayload | APIKey:
    """
    Get current authentication from request.
    
    Supports both JWT Bearer tokens and API keys.
    """
    # Try Bearer token first
    if bearer_token:
        payload = auth_service.verify_token(bearer_token.credentials)
        if payload:
            return payload
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Try API key
    if api_key:
        key = auth_service.verify_api_key(api_key)
        if key:
            return key
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired API key",
        )
    
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required",
        headers={"WWW-Authenticate": "Bearer"},
    )


def require_permissions(*permissions: Permission):
    """
    Dependency to require specific permissions.
    
    Example:
        ```python
        @app.post("/memories")
        async def create_memory(
            auth: TokenPayload = Depends(require_permissions(Permission.MEMORY_WRITE)),
        ):
            ...
        ```
    """
    async def dependency(
        auth: TokenPayload | APIKey = Depends(get_current_auth),
        auth_service: AuthService = Depends(get_auth_service),
    ) -> TokenPayload | APIKey:
        if not auth_service.require_permissions(auth, *permissions):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permissions: {[p.value for p in permissions]}",
            )
        return auth
    
    return dependency


def require_role(*roles: Role):
    """
    Dependency to require specific roles.
    
    Example:
        ```python
        @app.delete("/admin/users/{user_id}")
        async def delete_user(
            auth: TokenPayload = Depends(require_role(Role.ADMIN)),
        ):
            ...
        ```
    """
    async def dependency(
        auth: TokenPayload | APIKey = Depends(get_current_auth),
    ) -> TokenPayload | APIKey:
        auth_role = auth.role if isinstance(auth, TokenPayload) else auth.role
        if auth_role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Required role: {[r.value for r in roles]}",
            )
        return auth
    
    return dependency


def require_tenant(tenant_id_param: str = "tenant_id"):
    """
    Dependency to verify tenant access.
    
    Example:
        ```python
        @app.get("/tenants/{tenant_id}/memories")
        async def list_tenant_memories(
            tenant_id: str,
            auth: TokenPayload = Depends(require_tenant("tenant_id")),
        ):
            ...
        ```
    """
    async def dependency(
        request: Request,
        auth: TokenPayload | APIKey = Depends(get_current_auth),
        auth_service: AuthService = Depends(get_auth_service),
    ) -> TokenPayload | APIKey:
        tenant_id = request.path_params.get(tenant_id_param)
        if tenant_id and not auth_service.is_tenant_authorized(auth, tenant_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized for this tenant",
            )
        return auth
    
    return dependency


class AuthMiddleware:
    """
    Authentication middleware for FastAPI.
    
    Example:
        ```python
        from fastapi import FastAPI
        from backtrack_common.middleware import AuthMiddleware
        
        app = FastAPI()
        app.add_middleware(AuthMiddleware)
        ```
    """
    
    def __init__(
        self,
        app,
        exclude_paths: Optional[list[str]] = None,
        require_auth: bool = True,
    ):
        self.app = app
        self.exclude_paths = exclude_paths or ["/health", "/docs", "/openapi.json"]
        self.require_auth = require_auth
    
    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        
        path = scope["path"]
        
        # Skip excluded paths
        if any(path.startswith(p) for p in self.exclude_paths):
            await self.app(scope, receive, send)
            return
        
        await self.app(scope, receive, send)


# Rate limiting
class RateLimiter:
    """
    Simple in-memory rate limiter.
    
    For production, use Redis-based rate limiting.
    """
    
    def __init__(
        self,
        requests_per_minute: int = 60,
        requests_per_hour: int = 1000,
    ):
        self.requests_per_minute = requests_per_minute
        self.requests_per_hour = requests_per_hour
        self._minute_counts: dict[str, list[float]] = {}
        self._hour_counts: dict[str, list[float]] = {}
    
    def _clean_old_requests(
        self,
        requests: list[float],
        window_seconds: int,
    ) -> list[float]:
        """Remove requests outside the time window."""
        import time
        cutoff = time.time() - window_seconds
        return [r for r in requests if r > cutoff]
    
    def is_allowed(self, key: str) -> bool:
        """Check if a request is allowed."""
        import time
        now = time.time()
        
        # Check minute limit
        minute_requests = self._minute_counts.get(key, [])
        minute_requests = self._clean_old_requests(minute_requests, 60)
        
        if len(minute_requests) >= self.requests_per_minute:
            return False
        
        # Check hour limit
        hour_requests = self._hour_counts.get(key, [])
        hour_requests = self._clean_old_requests(hour_requests, 3600)
        
        if len(hour_requests) >= self.requests_per_hour:
            return False
        
        # Record request
        minute_requests.append(now)
        hour_requests.append(now)
        
        self._minute_counts[key] = minute_requests
        self._hour_counts[key] = hour_requests
        
        return True
    
    def get_reset_time(self, key: str) -> int:
        """Get seconds until rate limit resets."""
        import time
        
        minute_requests = self._minute_counts.get(key, [])
        if minute_requests:
            oldest = min(minute_requests)
            reset_in = int(60 - (time.time() - oldest))
            return max(reset_in, 0)
        
        return 0


def rate_limit(
    requests_per_minute: int = 60,
    key_func: Optional[Callable[[Request], str]] = None,
):
    """
    Rate limiting dependency.
    
    Example:
        ```python
        @app.post("/memories")
        async def create_memory(
            _: None = Depends(rate_limit(requests_per_minute=30)),
        ):
            ...
        ```
    """
    limiter = RateLimiter(requests_per_minute=requests_per_minute)
    
    async def dependency(request: Request):
        if key_func:
            key = key_func(request)
        else:
            # Default: rate limit by IP
            key = request.client.host if request.client else "unknown"
        
        if not limiter.is_allowed(key):
            reset_time = limiter.get_reset_time(key)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded",
                headers={"Retry-After": str(reset_time)},
            )
    
    return dependency
