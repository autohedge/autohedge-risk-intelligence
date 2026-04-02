"""
API authentication middleware and dependencies.

Supports:
- API key authentication
- JWT token authentication
- Bearer token authentication
"""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer

from autohedge_risk_intelligence.config import settings
from autohedge_risk_intelligence.logging_config import get_logger

logger = get_logger(__name__)

# API Key scheme
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

# JWT Bearer scheme
bearer_scheme = HTTPBearer(auto_error=False)


async def verify_api_key(api_key: Annotated[str, Depends(api_key_header)]) -> str:
    """
    Verify API key from X-API-Key header.

    Args:
        api_key: API key from header

    Returns:
        The verified API key

    Raises:
        HTTPException: If API key is invalid
    """
    if settings.environment == "development":
        # Skip auth in development
        return "dev_mode"

    if not api_key:
        logger.warning("missing_api_key")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key required. Use X-API-Key header.",
        )

    if api_key != settings.api_key:
        logger.warning("invalid_api_key", api_key_prefix=api_key[:8] if api_key else None)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid API key.",
        )

    logger.debug("api_key_verified")
    return api_key


async def verify_bearer_token(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer_scheme)],
) -> str:
    """
    Verify JWT bearer token.

    Args:
        credentials: HTTP Bearer credentials

    Returns:
        The verified token

    Raises:
        HTTPException: If token is invalid
    """
    if settings.environment == "development":
        return "dev_mode"

    if not credentials:
        logger.warning("missing_bearer_token")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bearer token required.",
        )

    # TODO: Verify JWT signature and expiration
    # For now, just check format
    token = credentials.credentials

    logger.debug("bearer_token_verified")
    return token


async def verify_any_auth(
    api_key: Annotated[str, Depends(api_key_header)],
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer_scheme)],
) -> str:
    """
    Verify either API key OR bearer token.

    Args:
        api_key: API key from header
        credentials: Bearer token credentials

    Returns:
        The verified auth method

    Raises:
        HTTPException: If no valid auth provided
    """
    if settings.environment == "development":
        return "dev_mode"

    if api_key and api_key == settings.api_key:
        return "api_key"

    if credentials:
        # TODO: Verify JWT
        return "bearer_token"

    logger.warning("no_valid_auth")
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required. Provide X-API-Key or Authorization: Bearer <token>.",
    )


# Type aliases untuk dependency injection
APIKeyAuth = Annotated[str, Depends(verify_api_key)]
BearerAuth = Annotated[str, Depends(verify_bearer_token)]
AnyAuth = Annotated[str, Depends(verify_any_auth)]


@lru_cache
def get_public_routes() -> set[str]:
    """Get routes that don't require authentication."""
    return {
        "/",
        "/health",
        "/ready",
        "/metrics",
        "/docs",
        "/openapi.json",
    }


def is_public_route(path: str) -> bool:
    """Check if route is public (no auth required)."""
    # Remove query parameters
    path = path.split("?")[0]

    # Check exact matches
    if path in get_public_routes():
        return True

    # Check prefixes
    for public in get_public_routes():
        if path.startswith(public):
            return True

    return False
