"""Middleware module initialization."""
from api.middleware.auth import APIKeyMiddleware, APIKeyAuth, get_auth_handler
from api.middleware.jwt_stub import JWTAuthStub, get_jwt_handler, require_jwt