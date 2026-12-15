"""Common schemas for API responses."""

from datetime import UTC, datetime
from typing import Any, Generic, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    """Paginated response wrapper."""

    model_config = ConfigDict(from_attributes=True)

    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int
    has_next: bool
    has_prev: bool


class ErrorResponse(BaseModel):
    """Error response."""

    model_config = ConfigDict(from_attributes=True)

    error: str
    message: str
    details: dict[str, Any] | None = None
    request_id: str | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class SuccessResponse(BaseModel):
    """Success response."""

    model_config = ConfigDict(from_attributes=True)

    success: bool = True
    message: str
    data: dict[str, Any] | None = None


class HealthCheckResponse(BaseModel):
    """Health check response."""

    model_config = ConfigDict(from_attributes=True)

    status: str
    version: str
    environment: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    checks: dict[str, Any] = Field(default_factory=dict)


# ──────────────────────────────────────────────
# Query Parameters
# ──────────────────────────────────────────────

class PaginationParams(BaseModel):
    """Pagination query parameters."""

    page: int = Field(default=1, ge=1, description="Page number")
    page_size: int = Field(default=20, ge=1, le=100, description="Items per page")


class SortParams(BaseModel):
    """Sorting query parameters."""

    sort_by: str | None = Field(default=None, description="Field to sort by")
    sort_order: str = Field(default="desc", pattern="^(asc|desc)$", description="Sort order")


class FilterParams(BaseModel):
    """Base filter parameters."""

    q: str | None = Field(default=None, description="Search query")
    tags: list[str] | None = Field(default=None, description="Filter by tag slugs")
    language: str | None = Field(default=None, description="Filter by language")
    visibility: str | None = Field(default=None, description="Filter by visibility")


# ────────----------------------------
# ID Types
# ──────────────────────────────────────────────
class IDModel(BaseModel):
    """Base model with ID."""

    id: UUID

    model_config = ConfigDict(from_attributes=True)


class TimestampedModel(IDModel):
    """Model with timestamps."""

    created_at: datetime
    updated_at: datetime | None = None