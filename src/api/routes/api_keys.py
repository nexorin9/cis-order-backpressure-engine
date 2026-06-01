"""API Key management endpoints."""
import secrets
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Query, HTTPException, status

from api.middleware.auth import get_auth_handler

router = APIRouter(prefix="/api/v1/api-keys", tags=["API Keys"])


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_api_key(
    name: str = Query(..., description="Human-readable name for this API key"),
    role: str = Query("readonly", description="Role: readonly, editor, or admin"),
):
    """Generate a new API key.

    The generated key is only shown once - store it securely.

    Args:
        name: Identifier name for the API key.
        role: Permission level for this key.

    Returns:
        The generated API key (shown only once).
    """
    if role not in ("readonly", "editor", "admin"):
        raise HTTPException(
            status_code=422,
            detail="role must be one of: readonly, editor, admin"
        )

    # Generate a secure random key
    key = f"sk_{secrets.token_urlsafe(32)}"
    key_prefix = key[:12]  # Store prefix for identification

    handler = get_auth_handler()
    handler.add_key(key)

    # In production, store key hash + metadata in database
    # This stub stores in memory only
    return {
        "id": key_prefix,
        "name": name,
        "key": key,  # Show only once!
        "role": role,
        "created_at": datetime.utcnow().isoformat(),
        "message": "Store this key securely. It will not be shown again."
    }


@router.get("/")
def list_api_keys():
    """List all API keys (masked).

    Returns:
        List of API keys with masked values.
    """
    handler = get_auth_handler()
    return {
        "keys": handler.list_keys(),
        "count": len(handler.api_keys),
        "note": "Full keys are not stored for security."
    }


@router.delete("/{key_id}")
def revoke_api_key(key_id: str):
    """Revoke an API key.

    Args:
        key_id: The key ID (first 12 characters).

    Returns:
        Confirmation of revocation.
    """
    handler = get_auth_handler()

    # Find and remove the key
    key_to_remove = None
    for k in handler.api_keys:
        if k.startswith(key_id):
            key_to_remove = k
            break

    if key_to_remove:
        handler.remove_key(key_to_remove)
        return {"revoked": True, "key_id": key_id}
    else:
        raise HTTPException(status_code=404, detail="Key not found")


@router.get("/logs")
def get_api_key_logs(
    key_id: Optional[str] = Query(None, description="Filter by key ID"),
    limit: int = Query(100, ge=1, le=1000, description="Max records to return"),
):
    """Get API key usage logs.

    This is a stub - in production, query actual API access logs.

    Args:
        key_id: Optional key ID to filter by.
        limit: Maximum number of log entries.

    Returns:
        Mock usage logs.
    """
    # In production, query your access logs/database
    # Filter by key_id if provided
    return {
        "logs": [
            {
                "timestamp": datetime.utcnow().isoformat(),
                "key_id": key_id or "all",
                "endpoint": "/api/v1/policies",
                "method": "GET",
                "status": 200,
            }
        ],
        "total": 0,
        "note": "This is a stub. Implement log storage for real usage tracking."
    }