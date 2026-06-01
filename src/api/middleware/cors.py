"""CORS middleware configuration."""
import sys
from pathlib import Path

# Ensure project src is on path
_project_src = Path(__file__).parent.parent.parent
if str(_project_src) not in sys.path:
    sys.path.insert(0, str(_project_src))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware


def setup_cors_middleware(app: FastAPI) -> None:
    """Configure CORS middleware with hospital-internal defaults."""
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Configure appropriately for production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )