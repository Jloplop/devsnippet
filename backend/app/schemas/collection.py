"""Collection schemas."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models.collection import CollectionVisibility
from app.schemas.common import IDModel, TimestampedModel
from app.schemas.snippet import SnippetListItem


# ────────----------------------------
# Constraints
# ────────----------------------------
CollectionNameStr = Annotated[str, StringConstraints(min_length=1, max_length=100)]
CollectionSlugStr = Annotated[str, StringConstraints(min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$")]
IconStr = Annotated[str, StringConstraints(max_length=50, pattern=r"^[a-z-]+$")]
ColorStr = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]


# ────────----------------------------
# Request Schemas
# ────────----------------------------
class CollectionCreate(BaseModel):
    """Create collection request."""

    name: CollectionNameStr
    slug: CollectionSlugStr | None = None
    description: Annotated[str, StringConstraints(max_length=2000)] | None = None
    icon: IconStr | None = None
    color: ColorStr = "#6366f1"
    parent_id: UUID | None = None
    visibility: CollectionVisibility = CollectionVisibility.PRIVATE
    snippet_ids: list[UUID] = Field(default_factory=list)


class CollectionUpdate(BaseModel):
    """Update collection request."""

    name: CollectionNameStr | None = None
    slug: CollectionSlugStr | None = None
    description: Annotated[str, StringConstraints(max_length=2000)] | None = None
    icon: IconStr | None = None
    color: ColorStr | None = None
    parent_id: UUID | None = None
    visibility: CollectionVisibility | None = None
    is_pinned: bool | None = None


class CollectionReorder(BaseModel):
    """Reorder collections/snippets request."""

    items: list[dict]  # [{"id": uuid, "position": int, "parent_id": uuid?}]


# ────────----------------------------
# Response Schemas
# ────────----------------------------
class CollectionSnippetItem(BaseModel):
    """Snippet in collection with extra info."""

    snippet: SnippetListItem
    position: int
    note: str | None = None
    added_at: datetime


class CollectionResponse(IDModel, TimestampedModel):
    """Collection response."""

    name: str
    slug: str
    description: str | None = None
    icon: str | None = None
    color: str
    visibility: CollectionVisibility
    is_pinned: bool
    is_system: bool
    snippet_count: int
    owner_id: UUID
    parent_id: UUID | None = None


class CollectionTreeItem(CollectionResponse):
    """Collection tree item with children."""

    children: list["CollectionTreeItem"] = Field(default_factory=list)
    snippets: list[CollectionSnippetItem] = Field(default_factory=list)


# Resolve forward reference
CollectionTreeItem.model_rebuild()


class CollectionWithSnippets(CollectionResponse):
    """Collection with snippets."""

    snippets: list[CollectionSnippetItem] = Field(default_factory=list)