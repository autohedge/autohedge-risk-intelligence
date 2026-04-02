"""
Common schemas untuk API responses.
"""

from __future__ import annotations
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    """Paginated response schema."""

    items: list[T] = Field(description="List of items")
    total: int = Field(description="Total number of items")
    page: int = Field(default=1, description="Current page number")
    page_size: int = Field(default=50, description="Items per page")
    total_pages: int = Field(description="Total number of pages")

    model_config = {"arbitrary_types_allowed": True}


class PaginationParams(BaseModel):
    """Pagination query parameters."""

    page: int = Field(default=1, ge=1, description="Page number")
    page_size: int = Field(default=50, ge=1, le=1000, description="Items per page")

    @property
    def offset(self) -> int:
        """Calculate offset from page and page_size."""
        return (self.page - 1) * self.page_size

    @property
    def limit(self) -> int:
        """Get limit."""
        return self.page_size


class ErrorDetail(BaseModel):
    """Error detail schema."""

    field: str | None = Field(None, description="Field with error")
    message: str = Field(description="Error message")


class ErrorResponse(BaseModel):
    """Standard error response."""

    error: str = Field(description="Error type")
    message: str = Field(description="Error message")
    detail: list[ErrorDetail] | None = Field(None, description="Detailed errors")
    request_id: str | None = Field(None, description="Request ID for tracing")
