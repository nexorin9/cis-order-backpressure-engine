"""API Key authentication middleware stub."""
from typing import Optional

from fastapi import Request, HTTPException, status
from starlette.middleware.base import BaseHTTPMiddleware


class APIKeyAuth:
    """API Key authentication handler."""

    def __init__(self, api_keys: Optional[set[str]] = None):
        """Initialize with a set of valid API keys.

        Args:
            api_keys: Set of valid API keys. If None, authentication is disabled (dev mode).
        """
        self.api_keys = api_keys or set()
        self.enabled = len(self.api_keys) > 0

    def verify(self, key: Optional[str]) -> bool:
        """Verify an API key.

        Args:
            key: The API key to verify.

        Returns:
            True if valid, False otherwise.
        """
        if not self.enabled:
            return True  # Auth disabled in dev mode
        if key is None:
            return False
        return key in self.api_keys

    def add_key(self, key: str) -> None:
        """Add a valid API key."""
        self.api_keys.add(key)

    def remove_key(self, key: str) -> None:
        """Remove an API key."""
        self.api_keys.discard(key)

    def list_keys(self) -> list[str]:
        """List all API keys (masked)."""
        return [f"{k[:8]}..." for k in self.api_keys]


# Global auth handler instance
_auth_handler: Optional[APIKeyAuth] = None


def get_auth_handler() -> APIKeyAuth:
    """Get or create the global auth handler."""
    global _auth_handler
    if _auth_handler is None:
        # Initialize from environment or empty for dev
        import os
        keys_str = os.environ.get("API_KEYS", "")
        keys = set(k.strip() for k in keys_str.split(",") if k.strip())
        _auth_handler = APIKeyAuth(keys if keys else None)
    return _auth_handler


class APIKeyMiddleware(BaseHTTPMiddleware):
    """Middleware that checks API key in X-API-Key header."""

    EXCLUDED_PATHS = {
        "/",
        "/docs",
        "/openapi.json",
        "/redoc",
        "/health",
        "/ready",
    }

    async def dispatch(self, request: Request, call_next):
        """Check API key before processing request."""
        # Skip auth for excluded paths
        if request.url.path in self.EXCLUDED_PATHS or request.url.path.startswith("/docs"):
            return await call_next(request)

        handler = get_auth_handler()
        if not handler.enabled:
            return await call_next(request)

        api_key = request.headers.get("X-API-Key")
        if not handler.verify(api_key):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing or invalid API key. Provide X-API-Key header.",
            )

        return await call_next(request)


def require_api_key(request: Request) -> str:
    """Dependency to require API key in route handlers.

    Raises:
        HTTPException: If API key is missing or invalid.

    Returns:
        The validated API key.
    """
    handler = get_auth_handler()
    if handler.enabled:
        api_key = request.headers.get("X-API-Key")
        if not api_key or not handler.verify(api_key):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing or invalid API key.",
            )
        return api_key
    return ""