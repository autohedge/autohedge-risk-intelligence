"""
FastAPI application untuk Risk Intelligence Engine.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, status, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import Counter, Histogram, generate_latest
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from autohedge_risk_intelligence.api.auth import AnyAuth, is_public_route
from autohedge_risk_intelligence.api.schemas import PaginatedResponse, PaginationParams
from autohedge_risk_intelligence.config import settings
from autohedge_risk_intelligence.logging_config import configure_logging, get_logger
from autohedge_risk_intelligence.models import (
    EventClassification,
    Position,
    RiskScore,
)
from autohedge_risk_intelligence.services.risk_scoring import RiskScoringService

# Configure structured logging
configure_logging(level=settings.log_level, environment=settings.environment)
logger = get_logger(__name__)

# Rate limiter
limiter = Limiter(key_func=get_remote_address)

# Prometheus metrics
request_counter = Counter(
    "autohedge_risk_requests_total",
    "Total requests",
    ["method", "endpoint", "status"],
)
request_duration = Histogram(
    "autohedge_risk_request_duration_seconds",
    "Request duration",
    ["method", "endpoint"],
)

# Shared service instance (module level for singleton)
risk_service = RiskScoringService()


# WebSocket connections manager with thread-safety
class ConnectionManager:
    """Thread-safe manager untuk WebSocket connections dengan ping/pong."""

    PING_INTERVAL = 20  # seconds
    PING_TIMEOUT = 10  # seconds

    def __init__(self) -> None:
        self.active_connections: dict[WebSocket, str] = {}  # websocket -> client_id
        self._lock = asyncio.Lock()
        self._ping_task: asyncio.Task | None = None

    async def connect(self, websocket: WebSocket, client_id: str | None = None) -> None:
        await websocket.accept()
        async with self._lock:
            self.active_connections[websocket] = client_id or websocket.client.host
        logger.info(
            "websocket_connected",
            client_id=client_id,
            total_connections=len(self.active_connections),
        )

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            if websocket in self.active_connections:
                client_id = self.active_connections.pop(websocket)
                logger.info(
                    "websocket_disconnected",
                    client_id=client_id,
                    total_connections=len(self.active_connections),
                )

    async def broadcast(self, message: dict[str, Any]) -> None:
        async with self._lock:
            connections = list(self.active_connections.keys())

        for connection in connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                logger.warning(
                    "websocket_send_failed",
                    error=str(e),
                    error_type=type(e).__name__,
                )
                await self.disconnect(connection)

    async def start_ping_task(self) -> None:
        """Start background ping task untuk keep-alive."""

        async def ping_loop():
            while self.active_connections:
                await asyncio.sleep(self.PING_INTERVAL)

                async with self._lock:
                    dead_connections = []
                    for ws, client_id in list(self.active_connections.items()):
                        try:
                            await ws.send_json({"type": "ping", "timestamp": asyncio.get_event_loop().time()})
                        except Exception:
                            dead_connections.append(ws)

                    for ws in dead_connections:
                        await self.disconnect(ws)

                if not self.active_connections:
                    break

        self._ping_task = asyncio.create_task(ping_loop())

    async def stop_ping_task(self) -> None:
        """Stop background ping task."""
        if self._ping_task:
            self._ping_task.cancel()
            try:
                await self._ping_task
            except asyncio.CancelledError:
                pass
            self._ping_task = None


manager = ConnectionManager()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager dengan database lifecycle."""

    @asynccontextmanager
    async def with_database():
        """Database lifecycle wrapper."""
        if settings.environment == "production":
            try:
                from autohedge_risk_intelligence.db import init_db, close_db

                logger.info("initializing_database")
                await init_db()
                yield
            finally:
                logger.info("closing_database")
                await close_db()
        else:
            # Skip database in development if not configured
            yield

    async with with_database():
        # Startup
        logger.info("starting_risk_intelligence_engine", version="0.1.0")

        # Start WebSocket ping task
        if manager._ping_task is None:
            await manager.start_ping_task()

        yield

        # Shutdown
        logger.info("shutting_down_risk_intelligence_engine")

        # Stop WebSocket ping task
        await manager.stop_ping_task()


def create_app() -> FastAPI:
    """Create dan configure FastAPI application."""

    app = FastAPI(
        title="AutoHedge Risk Intelligence API",
        description="AI/ML engine untuk analisa macro events, on-chain forensics, dan sentiment analysis",
        version="0.1.0",
        lifespan=lifespan,
    )

    # Custom middleware (add first untuk innermost execution)
    from autohedge_risk_intelligence.api.middleware import (
        ErrorHandlingMiddleware,
        RequestContextMiddleware,
    )

    app.add_middleware(ErrorHandlingMiddleware)
    app.add_middleware(RequestContextMiddleware)

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=settings.cors_allow_credentials,
        allow_methods=settings.cors_allow_methods,
        allow_headers=settings.cors_allow_headers,
    )

    # Rate limiter
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    # Middleware untuk metrics
    @app.middleware("http")
    async def metrics_middleware(request, call_next):
        import time

        start_time = time.time()
        response = await call_next(request)
        duration = time.time() - start_time

        # Record metrics
        request_counter.labels(
            method=request.method,
            endpoint=request.url.path,
            status=response.status_code,
        ).inc()
        request_duration.labels(
            method=request.method,
            endpoint=request.url.path,
        ).observe(duration)

        return response

    # Health check
    @app.get("/health")
    async def health_check():
        """Health check endpoint."""
        return {"status": "healthy", "service": "risk-intelligence"}

    @app.get("/ready")
    async def readiness_check():
        """
        Readiness check endpoint — checks dependencies.

        Returns 200 if all dependencies are healthy, 503 otherwise.
        """
        checks = {"redis": False, "database": False}

        # Check Redis
        try:
            import redis.asyncio as redis_cli

            redis_client = redis_cli.from_url(settings.redis_url)
            await redis_client.ping()
            await redis_client.close()
            checks["redis"] = True
        except Exception as e:
            logger.warning("redis_health_check_failed", error=str(e))

        # Check Database
        try:
            from sqlalchemy import text

            from autohedge_risk_intelligence.db.base import engine

            async with engine.begin() as conn:
                await conn.execute(text("SELECT 1"))
            checks["database"] = True
        except Exception as e:
            logger.warning("database_health_check_failed", error=str(e))

        all_healthy = all(checks.values())

        if not all_healthy:
            from fastapi.responses import JSONResponse

            return JSONResponse(
                status_code=503,
                content={
                    "status": "not_ready",
                    "checks": checks,
                },
            )

        return {"status": "ready", "checks": checks}

    # Metrics endpoint untuk Prometheus
    @app.get("/metrics")
    async def metrics():
        """Prometheus metrics endpoint."""
        return generate_latest()

    # API Routes
    @app.post("/risk/score", response_model=RiskScore)
    @limiter.limit(f"{settings.rate_limit_per_minute}/minute")
    async def calculate_risk_score(
        auth: AnyAuth,
        position: Position,
        events: list[EventClassification],
        hedge_budget_pct: float = 0.02,
    ):
        """
        Calculate risk score untuk position.

        Args:
            auth: Authentication credentials
            position: Position data dari Perp DEX
            events: List of relevant events
            hedge_budget_pct: Max percentage untuk hedge (default 2%)

        Returns:
            RiskScore dengan hedge coefficient dan recommendation
        """
        # Filter relevant events
        relevant_events = risk_service.filter_relevant_events(events)

        # Calculate risk score
        score = risk_service.score_position(
            position, relevant_events, hedge_budget_pct
        )

        # Broadcast high-risk alerts
        if score.risk_score >= 75:
            await manager.broadcast({
                "type": "high_risk_alert",
                "data": {
                    "position": position.model_dump(),
                    "risk_score": score.risk_score,
                    "hedge_coefficient": score.hedge_coefficient,
                },
            })

        return score

    @app.get("/risk/events")
    @limiter.limit(f"{settings.rate_limit_per_minute}/minute")
    async def get_active_events(
        auth: AnyAuth,
        pagination: PaginationParams = Depends(),
        min_risk_level: str = "medium",
    ):
        """
        Get list active high-risk events with pagination.

        Args:
            auth: Authentication credentials
            pagination: Pagination parameters
            min_risk_level: Minimum risk level (low, medium, high, critical)

        Returns:
            Paginated list of active events
        """
        try:
            from autohedge_risk_intelligence.db import EventRepository

            repo = EventRepository()
            events = await repo.list_active(
                min_risk_level=min_risk_level,
                limit=pagination.limit,
            )

            # Apply pagination offset
            start_idx = pagination.offset
            end_idx = start_idx + pagination.limit
            paginated_events = events[start_idx:end_idx]

            event_data = [
                {
                    "id": e.id,
                    "category": e.category,
                    "title": e.title,
                    "description": e.description,
                    "risk_level": e.risk_level,
                    "probability": e.probability,
                    "confidence": e.confidence,
                    "volatility_factor": e.volatility_factor,
                    "timestamp": e.timestamp.isoformat(),
                    "expiry": e.expiry.isoformat() if e.expiry else None,
                    "metadata": e.metadata,
                }
                for e in paginated_events
            ]

            total_pages = (len(events) + pagination.limit - 1) // pagination.limit

            return PaginatedResponse(
                items=event_data,
                total=len(events),
                page=pagination.page,
                page_size=pagination.limit,
                total_pages=total_pages,
            )

        except Exception as e:
            logger.error("fetch_events_failed", error=str(e))
            # Return empty paginated response on error
            return PaginatedResponse(
                items=[],
                total=0,
                page=pagination.page,
                page_size=pagination.limit,
                total_pages=0,
            )

    @app.post("/risk/events")
    @limiter.limit(f"{settings.rate_limit_per_minute}/minute")
    async def create_event(
        auth: AnyAuth,
        event: EventClassification,
    ):
        """
        Create new event classification.

        Args:
            event: Event data

        Returns:
            Created event
        """
        try:
            from autohedge_risk_intelligence.db import EventRepository

            repo = EventRepository()
            created_event = await repo.create(
                event_id=event.event_id,
                category=event.category.value,
                title=event.title,
                description=event.description,
                risk_level=event.risk_level.value,
                probability=event.probability,
                confidence=event.confidence,
                volatility_factor=event.volatility_factor,
                metadata=event.metadata,
                source="api",
            )

            return {
                "event": {
                    "id": created_event.id,
                    "title": created_event.title,
                    "risk_level": created_event.risk_level,
                },
                "created": True,
            }
        except Exception as e:
            logger.error("create_event_failed", error=str(e))
            return {
                "event": event,
                "created": False,
                "error": str(e),
            }

    @app.get("/")
    async def root():
        """Root endpoint."""
        return {
            "service": "AutoHedge Risk Intelligence Engine",
            "version": "0.1.0",
            "status": "running",
        }

    # WebSocket endpoint untuk real-time alerts
    @app.websocket("/ws/risk-alerts")
    async def risk_alerts_websocket(websocket: WebSocket):
        """
        WebSocket endpoint untuk real-time risk alerts.

        Connect dan receive real-time alerts untuk:
        - High-risk events detected
        - Significant risk score changes
        - Hedge recommendations

        Ping/pong:
        - Server sends ping every 20 seconds
        - Client should respond with pong
        - Connection closed if no response within timeout
        """
        client_id = websocket.query_params.get("client_id", websocket.client.host if websocket.client else "unknown")
        await manager.connect(websocket, client_id)

        # Start ping task if not running
        if manager._ping_task is None:
            await manager.start_ping_task()

        logger.info("websocket_client_connected", client_id=client_id)

        try:
            while True:
                # Receive message dari client
                data = await websocket.receive_json()

                # Handle pong response
                if data.get("type") == "pong":
                    logger.debug("websocket_pong_received", client_id=client_id)

        except WebSocketDisconnect:
            logger.info("websocket_client_disconnected", client_id=client_id)
        except Exception as e:
            logger.error(
                "websocket_error",
                client_id=client_id,
                error=str(e),
                error_type=type(e).__name__,
            )
        finally:
            await manager.disconnect(websocket)

    # Exception handlers
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request, exc):
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.detail, "status_code": exc.status_code},
        )

    @app.exception_handler(Exception)
    async def general_exception_handler(request, exc):
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "Internal server error", "status_code": 500},
        )

    return app


# Create app instance
app = create_app()
