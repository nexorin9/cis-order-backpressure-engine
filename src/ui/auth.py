"""UI role-based access control.

Roles:
- info_tech: Information科 - full access to edit policies
- medical_affairs: 医务部 - read-only access to policies
- pharmacist: 临床药师 - no access to UI
"""
from functools import wraps
from typing import Callable

from fastapi import Request, HTTPException
from starlette.responses import RedirectResponse


# Role definitions
ROLE_INFO_TECH = "info_tech"
ROLE_MEDICAL_AFFAIRS = "medical_affairs"
ROLE_PHARMACIST = "pharmacist"

# Allowed roles for each UI page
UI_ROLE_PERMISSIONS = {
    "/ui/policies/edit": {ROLE_INFO_TECH},
    "/ui/policies/view": {ROLE_INFO_TECH, ROLE_MEDICAL_AFFAIRS},
    "/ui/policies": {ROLE_INFO_TECH, ROLE_MEDICAL_AFFAIRS},
    "/ui": {ROLE_INFO_TECH, ROLE_MEDICAL_AFFAIRS, ROLE_PHARMACIST},
}


def get_user_role(request: Request) -> str | None:
    """Extract user role from session/JWT in request.

    Args:
        request: The incoming request.

    Returns:
        User role string or None if not authenticated.
    """
    # Priority 1: Check for dev mode role in header first (for testing)
    dev_role = request.headers.get("X-User-Role")
    if dev_role:
        return dev_role

    # Priority 2: Try to get role from JWT token
    from src.api.middleware.jwt_stub import get_jwt_handler

    handler = get_jwt_handler()
    claims = handler.get_user_from_request(request)

    if claims:
        return claims.get("role")

    return None


def check_role(allowed_roles: set[str]) -> Callable:
    """Decorator to check if user has one of the allowed roles.

    Args:
        allowed_roles: Set of role names that are allowed access.

    Returns:
        Decorator function.
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(request: Request, *args, **kwargs):
            role = get_user_role(request)

            if role is None:
                # Redirect to role error page
                return RedirectResponse(url="/role-error", status_code=303)

            if role not in allowed_roles:
                return RedirectResponse(url="/role-error", status_code=303)

            # Store role in request state for later use
            request.state.user_role = role
            return await func(request, *args, **kwargs)

        return wrapper
    return decorator


def require_role(allowed_roles: set[str]) -> Callable:
    """Dependency version of check_role for use with FastAPI Depends.

    Args:
        allowed_roles: Set of role names that are allowed access.

    Returns:
        Dependency function that returns the role or raises HTTPException.
    """
    async def dependency(request: Request) -> str:
        role = get_user_role(request)

        if role is None:
            raise HTTPException(status_code=401, detail="Not authenticated")

        if role not in allowed_roles:
            raise HTTPException(status_code=403, detail="Insufficient permissions")

        request.state.user_role = role
        return role

    return dependency


def can_edit_policies(request: Request) -> bool:
    """Check if current user can edit policies.

    Args:
        request: The incoming request.

    Returns:
        True if user has info_tech role.
    """
    role = get_user_role(request)
    return role == ROLE_INFO_TECH


def can_view_policies(request: Request) -> bool:
    """Check if current user can view policies.

    Args:
        request: The incoming request.

    Returns:
        True if user has info_tech or medical_affairs role.
    """
    role = get_user_role(request)
    return role in {ROLE_INFO_TECH, ROLE_MEDICAL_AFFAIRS}