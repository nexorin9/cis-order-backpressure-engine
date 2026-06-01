"""Web UI routes and application."""
import sys
from pathlib import Path

# Ensure project src is on path
_project_src = Path(__file__).parent.parent
if str(_project_src) not in sys.path:
    sys.path.insert(0, str(_project_src))

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
import os

# Import UI route modules
from src.ui.routes import policy_edit_router, policy_view_router

# Determine base directory
_base_dir = Path(__file__).parent
_static_dir = _base_dir / "static"
_templates_dir = _base_dir / "templates"

# Ensure directories exist
_static_dir.mkdir(exist_ok=True)
_templates_dir.mkdir(exist_ok=True)

# Create app
app = FastAPI(title="CIS Order Backpressure Engine - UI")

# Include UI routers
app.include_router(policy_edit_router)
app.include_router(policy_view_router)


def _read_html(filename: str) -> str:
    """Helper to read HTML template file."""
    filepath = _templates_dir / filename
    if filepath.exists():
        return filepath.read_text(encoding='utf-8')
    return f"<html><body><h1>Template not found: {filename}</h1></body></html>"


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    """Dashboard - main entry point for UI."""
    return HTMLResponse(_read_html("dashboard.html"))


@app.get("/policies", response_class=HTMLResponse)
async def policy_edit_page(request: Request):
    """Policy configuration page."""
    return HTMLResponse(_read_html("policy_edit.html"))


@app.get("/audit", response_class=HTMLResponse)
async def audit_query_page(request: Request):
    """Audit log query page."""
    return HTMLResponse(_read_html("audit_query.html"))


@app.get("/policies/view", response_class=HTMLResponse)
async def policy_view_page(request: Request):
    """Policy view page (read-only for authorized roles)."""
    return HTMLResponse(_read_html("policy_view.html"))


@app.get("/policies/edit", response_class=HTMLResponse)
async def policy_edit_form_page(request: Request):
    """Policy edit page (info tech role only)."""
    return HTMLResponse(_read_html("policy_edit_form.html"))


@app.get("/role-error", response_class=HTMLResponse)
async def role_error_page(request: Request):
    """Role authorization error page."""
    return HTMLResponse(_read_html("role_error.html"))


@app.get("/health-ui")
async def health_ui():
    """Health check for UI module."""
    return {"status": "ok", "module": "ui"}


# Mount static files if directory exists
if _static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(_static_dir)), name="ui_static")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8001)