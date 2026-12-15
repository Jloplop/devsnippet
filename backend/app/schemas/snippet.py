"""Snippet schemas."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models.snippet import SnippetLanguage, SnippetVisibility
from app.schemas.common import IDModel, TimestampedModel
from app.schemas.tag import TagResponse
from app.schemas.user import UserPublic


# ────────----------------------------
# Constraints
# ────────----------------------------
TitleStr = Annotated[str, StringConstraints(min_length=1, max_length=200)]
SlugStr = Annotated[str, StringConstraints(min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$")]
DescriptionStr = Annotated[str, StringConstraints(max_length=2000)]
CodeStr = Annotated[str, StringConstraints(min_length=1, max_length=500_000)]
ChangeSummaryStr = Annotated[str, StringConstraints(max_length=500)]


# ────────----------------------------
# Request Schemas
# ────────----------------------------
class SnippetCreate(BaseModel):
    """Create snippet request."""

    title: TitleStr
    slug: SlugStr | None = None  # auto-generated if not provided
    description: DescriptionStr | None = None
    code: CodeStr
    language: SnippetLanguage = SnippetLanguage.OTHER
    visibility: SnippetVisibility = SnippetVisibility.PRIVATE
    tag_names: list[str] = Field(default_factory=list)
    collection_ids: list[UUID] = Field(default_factory=list)
    is_pinned: bool = False


class SnippetUpdate(BaseModel):
    """Update snippet request."""

    title: TitleStr | None = None
    slug: SlugStr | None = None
    description: DescriptionStr | None = None
    code: CodeStr | None = None
    language: SnippetLanguage | None = None
    visibility: SnippetVisibility | None = None
    tag_names: list[str] | None = None
    collection_ids: list[UUID] | None = None
    is_pinned: bool | None = None
    change_summary: ChangeSummaryStr | None = None


class SnippetFork(BaseModel):
    """Fork snippet request."""

    title: TitleStr | None = None
    slug: SlugStr | None = None
    description: DescriptionStr | None = None
    visibility: SnippetVisibility = SnippetVisibility.PRIVATE


# ────────----------------------------
# Version Schemas
# ────────----------------------------
class SnippetVersionCreate(BaseModel):
    """Create version request (internal)."""

    title: TitleStr
    description: DescriptionStr | None = None
    code: CodeStr
    language: SnippetLanguage
    change_summary: ChangeSummaryStr | None = None


class SnippetVersionResponse(IDModel, TimestampedModel):
    """Snippet version response."""

    version_number: int
    title: str
    description: str | None = None
    code: str
    language: SnippetLanguage
    change_summary: str | None = None
    changed_by_id: UUID | None = None


# ────────----------------------------
# Response Schemas
# ────────----------------------------
class SnippetListItem(IDModel, TimestampedModel):
    """Snippet list item (minimal)."""

    title: str
    slug: str
    description: str | None = None
    language: SnippetLanguage
    visibility: SnippetVisibility
    is_pinned: bool
    view_count: int
    copy_count: int
    fork_count: int
    like_count: int
    current_version: int
    owner: UserPublic
    tags: list[TagResponse] = []


class SnippetResponse(SnippetListItem):
    """Full snippet response."""

    code: str
    tag_names: list[str] = []
    collection_ids: list[UUID] = []


# ────────----------------------------
# Search Schemas
# ────────----------------------------
class SnippetSearchParams(BaseModel):
    """Search parameters."""

    q: str | None = Field(default=None, description="Search query (full-text + semantic)")
    tags: list[str] | None = Field(default=None, description="Filter by tag slugs")
    language: SnippetLanguage | None = Field(default=None, description="Filter by language")
    visibility: SnippetVisibility | None = Field(default=None, description="Filter by visibility")
    owner_id: UUID | None = Field(default=None, description="Filter by owner")
    collection_id: UUID | None = Field(default=None, description="Filter by collection")
    is_pinned: bool | None = Field(default=None, description="Filter pinned")
    sort_by: str = Field(default="updated_at", description="Sort field")
    sort_order: str = Field(default="desc", pattern="^(asc|desc)$")
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
    semantic: bool = Field(default=True, description="Enable semantic search")


class SnippetSearchResult(BaseModel):
    """Search result with highlighting."""

    snippet: SnippetListItem
    score: float
    highlights: dict[str, list[str]] = Field(default_factory=dict)
    matched_tags: list[str] = Field(default_factory=list)


# ────────----------------------------
# Stats Schemas
# ────────----------------------------
class SnippetStats(BaseModel):
    """Snippet statistics."""

    total_snippets: int
    total_views: int
    total_copies: int
    total_forks: int
    total_likes: int
    by_language: dict[str, int]
    by_visibility: dict[str, int]
    recent_activity: list[dict]