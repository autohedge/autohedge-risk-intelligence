"""
Circuit breaker pattern untuk external API resilience.

Prevents cascading failures when external services are down.
"""

from __future__ import annotations
import asyncio
import time
from enum import Enum
from typing import Any, Callable, TypeVar

from autohedge_risk_intelligence.logging_config import get_logger

logger = get_logger(__name__)

T = TypeVar()


class CircuitState(str, Enum):
    """Circuit breaker states."""

    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Circuit is open, requests fail fast
    HALF_OPEN = "half_open"  # Testing if service has recovered


class CircuitBreakerError(Exception):
    """Raised when circuit breaker is open."""

    def __init__(self, service: str, remaining_time: float) -> None:
        self.service = service
        self.remaining_time = remaining_time
        super().__init__(f"Circuit breaker OPEN for {service}. Retry in {remaining_time:.1f}s")


class CircuitBreaker:
    """
    Circuit breaker untuk external service calls.

    State transitions:
    CLOSED → OPEN: When failure threshold reached
    OPEN → HALF_OPEN: After timeout
    HALF_OPEN → CLOSED: On success
    HALF_OPEN → OPEN: On failure
    """

    def __init__(
        self,
        service_name: str,
        failure_threshold: int = 5,
        recovery_timeout: float = 60.0,
        half_open_max_calls: int = 3,
    ) -> None:
        """
        Initialize circuit breaker.

        Args:
            service_name: Name of the service being protected
            failure_threshold: Failures before opening circuit
            recovery_timeout: Seconds to wait before trying again
            half_open_max_calls: Test calls in half-open state
        """
        self.service_name = service_name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.half_open_max_calls = half_open_max_calls

        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._last_failure_time = 0.0
        self._success_count = 0

    @property
    def state(self) -> CircuitState:
        """Get current circuit state."""
        return self._state

    @property
    def is_open(self) -> bool:
        """Check if circuit is open."""
        return self._state == CircuitState.OPEN

    def _should_attempt_reset(self) -> bool:
        """Check if enough time has passed to try half-open."""
        return time.time() - self._last_failure_time >= self.recovery_timeout

    def record_success(self) -> None:
        """Record a successful call."""
        if self._state == CircuitState.HALF_OPEN:
            self._success_count += 1

            # If enough successes, close the circuit
            if self._success_count >= self.half_open_max_calls:
                logger.info(
                    "circuit_breaker_closed",
                    service=self.service_name,
                    failures=self._failure_count,
                )
                self._state = CircuitState.CLOSED
                self._failure_count = 0
                self._success_count = 0

        elif self._state == CircuitState.CLOSED:
            # Reset failure count on success
            self._failure_count = 0

    def record_failure(self) -> None:
        """Record a failed call."""
        self._failure_count += 1
        self._last_failure_time = time.time()

        if self._failure_count >= self.failure_threshold:
            if self._state != CircuitState.OPEN:
                logger.warning(
                    "circuit_breaker_opened",
                    service=self.service_name,
                    failure_count=self._failure_count,
                    threshold=self.failure_threshold,
                )
            self._state = CircuitState.OPEN
            self._success_count = 0

    async def call(self, func: Callable[..., T], *args: Any, **kwargs: Any) -> T:
        """
        Execute function dengan circuit breaker protection.

        Args:
            func: Function to execute
            *args: Function args
            **kwargs: Function kwargs

        Returns:
            Function result

        Raises:
            CircuitBreakerError: If circuit is open
        """
        # Check if circuit is open
        if self._state == CircuitState.OPEN:
            if self._should_attempt_reset():
                logger.info(
                    "circuit_breaker_half_open",
                    service=self.service_name,
                )
                self._state = CircuitState.HALF_OPEN
                self._success_count = 0
            else:
                remaining = self.recovery_timeout - (time.time() - self._last_failure_time)
                raise CircuitBreakerError(self.service_name, remaining)

        try:
            result = await func(*args, **kwargs)
            self.record_success()
            return result
        except Exception as e:
            self.record_failure()
            raise


class CircuitBreakerRegistry:
    """Registry untuk managing multiple circuit breakers."""

    _breakers: dict[str, CircuitBreaker] = {}

    @classmethod
    def get(
        cls,
        service_name: str,
        failure_threshold: int = 5,
        recovery_timeout: float = 60.0,
    ) -> CircuitBreaker:
        """
        Get or create circuit breaker untuk service.

        Args:
            service_name: Name of the service
            failure_threshold: Failures before opening
            recovery_timeout: Seconds to wait before retry

        Returns:
            CircuitBreaker instance
        """
        if service_name not in cls._breakers:
            cls._breakers[service_name] = CircuitBreaker(
                service_name=service_name,
                failure_threshold=failure_threshold,
                recovery_timeout=recovery_timeout,
            )
        return cls._breakers[service_name]

    @classmethod
    def get_all_states(cls) -> dict[str, str]:
        """Get state of all circuit breakers."""
        return {
            name: cb.state.value for name, cb in cls._breakers.items()
        }

    @classmethod
    def reset_all(cls) -> None:
        """Reset all circuit breakers (for testing)."""
        cls._breakers.clear()
