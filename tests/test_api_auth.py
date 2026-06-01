"""Tests for API authentication middleware."""
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import sys
from pathlib import Path
_project_src = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(_project_src))


def test_api_key_auth_disabled():
    """Test that auth is disabled when no keys are configured."""
    from api.middleware.auth import APIKeyAuth

    # No keys = disabled
    auth = APIKeyAuth(None)
    assert not auth.enabled
    assert auth.verify(None) is True  # Dev mode allows all


def test_api_key_auth_enabled_no_key():
    """Test auth fails when keys are required but none provided."""
    from api.middleware.auth import APIKeyAuth

    auth = APIKeyAuth({"test-key"})
    assert auth.enabled
    assert auth.verify(None) is False
    assert auth.verify("wrong-key") is False
    assert auth.verify("test-key") is True


def test_api_key_add_remove():
    """Test adding and removing API keys."""
    from api.middleware.auth import APIKeyAuth

    auth = APIKeyAuth()
    auth.add_key("key1")
    assert "key1" in auth.api_keys
    auth.remove_key("key1")
    assert "key1" not in auth.api_keys


def test_api_key_list_keys():
    """Test listing API keys (masked)."""
    from api.middleware.auth import APIKeyAuth

    auth = APIKeyAuth({"my-secret-key-12345"})
    keys = auth.list_keys()
    assert len(keys) == 1
    assert keys[0] == "my-secre..."  # Masked


def test_jwt_auth_disabled():
    """Test JWT auth disabled when no secret configured."""
    from api.middleware.jwt_stub import JWTAuthStub

    jwt = JWTAuthStub(None)
    assert not jwt.enabled

    claims = jwt.verify_token("any-token")
    assert claims["sub"] == "dev-user"


def test_jwt_create_and_verify():
    """Test JWT token creation and verification."""
    from api.middleware.jwt_stub import JWTAuthStub

    jwt = JWTAuthStub("test-secret")
    assert jwt.enabled

    token = jwt.create_token({"sub": "user123", "role": "admin"})
    claims = jwt.verify_token(token)

    assert claims["sub"] == "user123"
    assert claims["role"] == "admin"
    assert "exp" in claims


def test_jwt_invalid_token():
    """Test JWT verification fails for invalid tokens."""
    from api.middleware.jwt_stub import JWTAuthStub

    jwt = JWTAuthStub("test-secret")

    with pytest.raises(HTTPException) as exc_info:
        jwt.verify_token("invalid.token.format")
    assert exc_info.value.status_code == 401


def test_jwt_wrong_secret():
    """Test JWT verification fails with wrong secret."""
    from api.middleware.jwt_stub import JWTAuthStub

    jwt1 = JWTAuthStub("secret1")
    jwt2 = JWTAuthStub("secret2")

    token = jwt1.create_token({"sub": "user"})
    with pytest.raises(HTTPException) as exc_info:
        jwt2.verify_token(token)
    assert exc_info.value.status_code == 401


def test_api_key_middleware_excluded_paths():
    """Test API key middleware excludes certain paths."""
    from api.middleware.auth import APIKeyMiddleware

    assert "/" in APIKeyMiddleware.EXCLUDED_PATHS
    assert "/docs" in APIKeyMiddleware.EXCLUDED_PATHS
    assert "/health" in APIKeyMiddleware.EXCLUDED_PATHS


if __name__ == "__main__":
    pytest.main([__file__, "-v"])