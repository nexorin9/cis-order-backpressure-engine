"""Error handlers for FastAPI application."""
import logging

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


def setup_error_handlers(app: FastAPI) -> None:
    """Register error handlers for common HTTP error codes."""

    @app.exception_handler(status.HTTP_404_NOT_FOUND)
    async def not_found_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        """Handle 404 Not Found errors."""
        logger.warning(f"404 Not Found: {request.url.path}")
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={
                "error": "Not Found",
                "detail": f"Endpoint {request.url.path} not found",
                "status_code": 404,
            }
        )

    @app.exception_handler(status.HTTP_422_UNPROCESSABLE_ENTITY)
    async def validation_error_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        """Handle 422 Validation errors."""
        logger.warning(f"422 Validation Error: {request.url.path}")
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": "Validation Error",
                "detail": str(exc),
                "status_code": 422,
            }
        )

    @app.exception_handler(status.HTTP_500_INTERNAL_SERVER_ERROR)
    async def internal_error_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        """Handle 500 Internal Server errors."""
        logger.error(f"500 Internal Error: {request.url.path} - {exc}")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": "Internal Server Error",
                "detail": "An internal error occurred. Please check logs.",
                "status_code": 500,
            }
        )