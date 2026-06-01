"""FastAPI application entry point."""
import sys
from pathlib import Path

# Ensure project src is on path, not site-packages src
_project_src = Path(__file__).parent.parent
if str(_project_src) not in sys.path:
    sys.path.insert(0, str(_project_src))

from fastapi import FastAPI

# Use relative imports within the project
from api.middleware.cors import setup_cors_middleware
from api.middleware.logging import LoggingMiddleware
from api.error_handlers import setup_error_handlers
from api.routes import policies, policy_validate, policy_versions, timeout_status, escalation_records, order_detail
from api.routes import health, ready, metrics, api_keys
# UI module (optional - only mount if dependencies available)
try:
    from ui.main import app as ui_app
    _ui_available = True
except ImportError:
    _ui_available = False


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="CIS Order Backpressure Engine",
        description="面向CIS医嘱闭环的临床反压策略引擎",
        version="1.0.0",
    )

    # Setup CORS
    setup_cors_middleware(app)

    # Add logging middleware
    app.add_middleware(LoggingMiddleware)

    # Setup error handlers
    setup_error_handlers(app)

    # Register routers
    app.include_router(policies.router, prefix="/api/v1")
    app.include_router(policy_validate.router, prefix="/api/v1")
    app.include_router(policy_versions.router, prefix="/api/v1")
    app.include_router(timeout_status.router, prefix="/api/v1")
    app.include_router(escalation_records.router, prefix="/api/v1")
    app.include_router(order_detail.router, prefix="/api/v1")
    app.include_router(health.router)
    app.include_router(ready.router)
    app.include_router(metrics.router)
    app.include_router(api_keys.router)

    # Mount UI if available (at /dashboard prefix to avoid conflict)
    if _ui_available:
        app.mount("/dashboard", ui_app)

    return app


app = create_app()


@app.get("/")
async def root():
    """Root endpoint."""
    return {"status": "ok", "service": "cis-order-backpressure-engine"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)