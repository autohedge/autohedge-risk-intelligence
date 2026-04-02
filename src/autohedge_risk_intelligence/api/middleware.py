"""
Custom middleware untuk FastAPI.

Includes:
- Request ID propagation
- Correlation ID tracking
- Request logging
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from autohedge_risk_intelligence.config import settings
from autohedge_risk_intelligence.logging_config import (
    get_correlation_id,
    get_logger,
    set_correlation_id,
)

logger = get_logger(__name__)


class RequestContextMiddleware(BaseHTTPMiddleware):
    """
    Middleware untuk request context tracking.

    Features:
    - Generate/propagate X-Request-ID header
    - Set correlation ID untuk logging
    - Log requests dengan timing
    """

    async def dispatch(
        self,
        request: Request,
        call_next: Callable,
    ) -> Response:
        """Process request dengan context tracking."""

        # Get or generate request ID
        request_id = request.headers.get("X-Request-ID")
        if not request_id:
            request_id = uuid.uuid4().hex

        # Set correlation ID
        set_correlation_id(request_id)

        # Start timing
        start_time = time.time()

        # Log request
        logger.info(
            "request_started",
            method=request.method,
            path=request.url.path,
            request_id=request_id,
            client=request.client.host if request.client else None,
        )

        # Process request
        try:
            response = await call_next(request)
            duration = time.time() - start_time

            # Add request ID ke response
            response.headers["X-Request-ID"] = request_id

            # Log response
            logger.info(
                "request_completed",
                method=request.method,
                path=request.url.path,
                request_id=request_id,
                status_code=response.status_code,
                duration_ms=round(duration * 1000, 2),
            )

            return response

        except Exception as e:
            duration = time.time() - start_time

            # Log error
            logger.error(
                "request_failed",
                method=request.method,
                path=request.url.path,
                request_id=request_id,
                duration_ms=round(duration * 1000, 2),
                error_type=type(e).__name__,
                error_message=str(e),
                exc_info=True,
            )

            raise


class ErrorHandlingMiddleware(BaseHTTPMiddleware):
    """
    Middleware untuk global error handling.

    Catches unhandled exceptions dan returns proper error response.
    """

    async def dispatch(
        self,
        request: Request,
        call_next: Callable,
    ) -> Response:
        """Process request dengan error handling."""

        try:
            return await call_next(request)

        except Exception as e:
            request_id = request.headers.get("X-Request-ID", get_correlation_id())

            logger.error(
                "unhandled_exception",
                request_id=request_id,
                path=request.url.path,
                error_type=type(e).__name__,
                error_message=str(e),
                exc_info=True,
            )

            # Return error response
            from fastapi.responses import JSONResponse

            # Only show error details in debug mode
            show_details = settings.log_level == "DEBUG"

            return JSONResponse(
                status_code=500,
                content={
                    "error": "Internal server error",
                    "request_id": request_id,
                    "detail": str(e) if show_details else None,
                },
            )
