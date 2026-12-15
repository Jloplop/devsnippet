"""Tag schemas."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.common import IDModel, TimestampedModel


# ────────----------------------------
# Constraints
# ────────----------------------------
TagNameStr = Annotated[str, StringConstraints(min_length=1, max_length=50, pattern=r"^[a-zA-Z0-9_-]+$")]
TagColorStr = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]


# ────────----------------------------
# Request Schemas
# ────────----------------------------
class TagCreate(BaseModel):
    """Create tag request."""

    name: TagNameStr
    description: Annotated[str, StringConstraints(max_length=200)] | None = None
    color: TagColorStr = "#6366f1"


class TagUpdate(BaseModel):
    """Update tag request."""

    name: TagNameStr | None = None
    description: Annotated[str, StringConstraints(max_length=200)] | None = None
    color: TagColorStr | None = None


# ────────----------------------------
# Response Schemas
# ────────----------------------------
class TagResponse(IDModel, TimestampedModel):
    """Tag response."""

    name: str
    slug: str
    description: str | None = None
    color: str
    is_system: bool
    usage_count: int
    owner_id: UUID | None = None


class TagWithCount(TagResponse):
    """Tag with snippet count for current filter."""

    snippet_count: int = 0