"""Policy version management API."""
from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel

from config import version as version_mgr

router = APIRouter(prefix="/policy-versions", tags=["policy-versions"])


class SwitchRequest(BaseModel):
    """Version switch request."""

    version: str
    patch: int
    actor: str | None = None


class RollbackRequest(BaseModel):
    """Rollback request."""

    actor: str | None = None


class SwitchResponse(BaseModel):
    """Switch response."""

    success: bool
    version: str | None
    patch: int | None
    config: dict | None
    message: str


@router.get("")
def get_versions() -> list[dict]:
    """List all policy versions."""
    return version_mgr.list_versions()


@router.post("/switch", response_model=SwitchResponse)
def switch_version(
    request: SwitchRequest,
) -> SwitchResponse:
    """Switch to a specific policy version."""
    config = version_mgr.switch_version(
        request.version, request.patch, actor=request.actor
    )
    if config is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Version {request.version}.{request.patch} not found",
        )
    return SwitchResponse(
        success=True,
        version=request.version,
        patch=request.patch,
        config=config,
        message=f"Switched to {request.version}.{request.patch}",
    )


@router.post("/rollback", response_model=SwitchResponse)
def rollback_version(request: RollbackRequest) -> SwitchResponse:
    """Rollback to previous version."""
    config = version_mgr.rollback(actor=request.actor)
    if config is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No previous version to rollback to",
        )
    # Get the version info
    versions = version_mgr.list_versions()
    latest = versions[0] if versions else {"version": None, "patch": None}
    return SwitchResponse(
        success=True,
        version=latest.get("version"),
        patch=latest.get("patch"),
        config=config,
        message="Rolled back to previous version",
    )