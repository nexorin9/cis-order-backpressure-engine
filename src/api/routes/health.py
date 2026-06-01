"""Health check routes."""
from fastapi import APIRouter, status
from pydantic import BaseModel


router = APIRouter(prefix="/health", tags=["health"])


class HealthResponse(BaseModel):
    """Health response."""

    status: str
    service: str
    version: str


@router.get("", response_model=HealthResponse, status_code=status.HTTP_200_OK)
def health_check() -> HealthResponse:
    """Service health check."""
    return HealthResponse(
        status="ok",
        service="cis-order-backpressure-engine",
        version="1.0.0",
    )