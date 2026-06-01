"""UI routes module."""
from src.ui.routes.policy_edit import router as policy_edit_router
from src.ui.routes.policy_view import router as policy_view_router

__all__ = ["policy_edit_router", "policy_view_router"]