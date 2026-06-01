"""JWT authentication middleware stub.

This module provides a stub JWT implementation for development/testing.
For production, replace with your hospital's SSO/LDAP integration.

Production integration options:
1. Hospital SSO: Validate against hospital identity provider (OIDC)
2. LDAP: Bind to hospital directory service
3. Session-based: Use hospital session management
"""
import base64
import hashlib
import hmac
import json
from datetime import datetime, timedelta
from typing import Optional, Any

from fastapi import Request, HTTPException, status


class JWTAuthStub:
    """JWT authentication stub for development.

    This implements a simplified JWT-like flow suitable for testing.
    For production, integrate with hospital SSO/LDAP.

    Production deployment:
    1. Replace SECRET_KEY with hospital HSM/KMS managed key
    2. Use hospital's OIDC provider for token validation
    3. Add LDAP bind for user authentication
    4. Map hospital roles to application permissions
    """

    def __init__(self, secret_key: Optional[str] = None):
        """Initialize JWT auth with secret key.

        Args:
            secret_key: Secret for signing tokens. If None, JWT is disabled (dev mode).
        """
        self.secret_key = secret_key or "dev-secret-key-replace-in-production"
        self.algorithm = "HS256"
        self.enabled = secret_key is not None

    def create_token(self, payload: dict, expires_delta: Optional[timedelta] = None) -> str:
        """Create a JWT-like token.

        Args:
            payload: Claims to encode in the token.
            expires_delta: Optional expiration time delta.

        Returns:
            Encoded token string.
        """
        now = datetime.utcnow()
        claims = payload.copy()
        claims["iat"] = now.isoformat()
        if expires_delta:
            claims["exp"] = (now + expires_delta).isoformat()
        else:
            claims["exp"] = (now + timedelta(hours=24)).isoformat()

        header = {"alg": self.algorithm, "typ": "JWT"}
        header_b64 = base64.urlsafe_b64encode(json.dumps(header).encode()).decode()
        claims_b64 = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode()

        signature = hmac.new(
            self.secret_key.encode(),
            f"{header_b64}.{claims_b64}".encode(),
            hashlib.sha256,
        ).hexdigest()

        return f"{header_b64}.{claims_b64}.{signature}"

    def verify_token(self, token: str) -> dict:
        """Verify and decode a JWT token.

        Args:
            token: The token to verify.

        Returns:
            Decoded claims.

        Raises:
            HTTPException: If token is invalid or expired.
        """
        if not self.enabled:
            return {"sub": "dev-user", "role": "dev"}

        try:
            parts = token.split(".")
            if len(parts) != 3:
                raise HTTPException(status_code=401, detail="Invalid token format")

            header_b64, claims_b64, signature = parts
            expected_sig = hmac.new(
                self.secret_key.encode(),
                f"{header_b64}.{claims_b64}".encode(),
                hashlib.sha256,
            ).hexdigest()

            if not hmac.compare_digest(signature, expected_sig):
                raise HTTPException(status_code=401, detail="Invalid signature")

            claims = json.loads(base64.urlsafe_b64decode(claims_b64))

            # Check expiration
            if "exp" in claims:
                exp = datetime.fromisoformat(claims["exp"])
                if datetime.utcnow() > exp:
                    raise HTTPException(status_code=401, detail="Token expired")

            return claims

        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=401, detail=f"Token verification failed: {str(e)}")

    def get_user_from_request(self, request: Request) -> Optional[dict]:
        """Extract and verify JWT from request Authorization header.

        Args:
            request: The incoming request.

        Returns:
            User claims if valid, None otherwise.
        """
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return None

        token = auth_header[7:]  # Remove "Bearer " prefix
        try:
            return self.verify_token(token)
        except HTTPException:
            return None


# Global JWT handler
_jwt_handler: Optional[JWTAuthStub] = None


def get_jwt_handler() -> JWTAuthStub:
    """Get or create the global JWT handler."""
    global _jwt_handler
    if _jwt_handler is None:
        import os
        secret = os.environ.get("JWT_SECRET_KEY")
        _jwt_handler = JWTAuthStub(secret)
    return _jwt_handler


def require_jwt(request: Request) -> dict:
    """Dependency to require valid JWT in route handlers.

    Args:
        request: The incoming request.

    Returns:
        User claims from the validated token.

    Raises:
        HTTPException: If JWT is missing, invalid, or expired.
    """
    handler = get_jwt_handler()
    if not handler.enabled:
        return {"sub": "dev-user", "role": "dev"}

    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization header. Use: Bearer <token>",
        )

    token = auth_header[7:]
    return handler.verify_token(token)


def create_test_token(user_id: str, role: str = "user") -> str:
    """Create a test token for development.

    Args:
        user_id: User identifier to embed in token.
        role: User role (default: user).

    Returns:
        JWT token string for testing.
    """
    handler = get_jwt_handler()
    payload = {"sub": user_id, "role": role}
    return handler.create_token(payload)