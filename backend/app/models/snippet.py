"""Snippet models with versioning and semantic search support."""

import enum
from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.tag import Tag
    from app.models.collection import CollectionSnippet


class SnippetVisibility(str, enum.Enum):
    """Snippet visibility levels."""

    PRIVATE = "private"
    UNLISTED = "unlisted"  # accessible via link
    PUBLIC = "public"


class SnippetLanguage(str, enum.Enum):
    """Programming languages (subset, extensible)."""

    PYTHON = "python"
    JAVASCRIPT = "javascript"
    TYPESCRIPT = "typescript"
    HTML = "html"
    CSS = "css"
    SCSS = "scss"
    JSON = "json"
    YAML = "yaml"
    MARKDOWN = "markdown"
    SQL = "sql"
    SHELL = "shell"
    BASH = "bash"
    POWERSHELL = "powershell"
    DOCKERFILE = "dockerfile"
    RUST = "rust"
    GO = "go"
    JAVA = "java"
    KOTLIN = "kotlin"
    CSHARP = "csharp"
    CPP = "cpp"
    C = "c"
    PHP = "php"
    RUBY = "ruby"
    SWIFT = "swift"
    LUA = "lua"
    VUE = "vue"
    SVELTE = "svelte"
    ASTRO = "astro"
    R = "r"
    JULIA = "julia"
    OTHER = "other"


class Snippet(Base):
    """Code snippet model."""

    __tablename__ = "snippets"
    __table_args__ = (
        Index("ix_snippets_owner_id", "owner_id"),
        Index("ix_snippets_visibility", "visibility"),
        Index("ix_snippets_language", "language"),
        Index("ix_snippets_created_at", "created_at"),
        Index("ix_snippets_updated_at", "updated_at"),
        Index("ix_snippets_is_deleted", "is_deleted"),
        Index("ix_snippets_search_vector", "search_vector", postgresql_using="gin"),
        UniqueConstraint("owner_id", "slug", name="uq_snippet_owner_slug"),
    )

    # ──────────────────────────────────────────────
    # Primary Key
    # ──────────────────────────────────────────────
    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    # ──────────────────────────────────────────────
    # Ownership
    # ──────────────────────────────────────────────
    owner_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # ──────────────────────────────────────────────
    # Content
    # ──────────────────────────────────────────────
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    code: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[SnippetLanguage] = mapped_column(
        Enum(SnippetLanguage, native_enum=False),
        default=SnippetLanguage.OTHER,
        nullable=False,
    )

    # ──────────────────────────────────────────────
    # Visibility & Sharing
    # ──────────────────────────────────────────────
    visibility: Mapped[SnippetVisibility] = mapped_column(
        Enum(SnippetVisibility, native_enum=False),
        default=SnippetVisibility.PRIVATE,
        nullable=False,
    )
    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # ──────────────────────────────────────────────
    # Semantic Search
    # ──────────────────────────────────────────────
    embedding: Mapped[list[float] | None] = mapped_column(nullable=True)  # pgvector
    search_vector: Mapped[str | None] = mapped_column(Text, nullable=True)  # tsvector

    # ──────────────────────────────────────────────
    # Stats
    # ──────────────────────────────────────────────
    view_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    copy_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    fork_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    like_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # ──────────────────────────────────────────────
    # Versioning
    # ──────────────────────────────────────────────
    current_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    # ────────----------------------------
    # Timestamps
    # ──────────────────────────────────────────────
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    last_accessed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # ──────────────────────────────────────────────
    # Relationships
    # ──────────────────────────────────────────────
    owner: Mapped["User"] = relationship(back_populates="snippets", lazy="selectin")
    versions: Mapped[list["SnippetVersion"]] = relationship(
        back_populates="snippet",
        lazy="selectin",
        order_by="SnippetVersion.version_number.desc()",
    )
    tags: Mapped[list["Tag"]] = relationship(
        secondary="snippet_tags",
        back_populates="snippets",
        lazy="selectin",
    )
    collections: Mapped[list["CollectionSnippet"]] = relationship(
        back_populates="snippet",
        lazy="selectin",
    )

    # ──────────────────────────────────────────────
    # Methods
    # ──────────────────────────────────────────────
    def __repr__(self) -> str:
        return f"<Snippet(id={self.id}, title={self.title}, language={self.language})>"


class SnippetVersion(Base):
    """Snippet version history."""

    __tablename__ = "snippet_versions"
    __table_args__ = (
        Index("ix_snippet_versions_snippet_id", "snippet_id"),
        Index("ix_snippet_versions_version_number", "version_number"),
        UniqueConstraint("snippet_id", "version_number", name="uq_snippet_version_number"),
    )

    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    snippet_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("snippets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    version_number: Mapped[int] = mapped_column(Integer, nullable=False)

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    code: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[SnippetLanguage] = mapped_column(
        Enum(SnippetLanguage, native_enum=False),
        nullable=False,
    )

    change_summary: Mapped[str | None] = mapped_column(String(500), nullable=True)
    changed_by_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    snippet: Mapped["Snippet"] = relationship(back_populates="versions", lazy="selectin")

    def __repr__(self) -> str:
        return f"<SnippetVersion(snippet_id={self.snippet_id}, v={self.version_number})>"