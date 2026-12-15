"""Collection model for grouping snippets."""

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
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.snippet import Snippet


class CollectionVisibility(str, enum.Enum):
    """Collection visibility levels."""

    PRIVATE = "private"
    UNLISTED = "unlisted"
    PUBLIC = "public"


class Collection(Base):
    """Collection (folder) for organizing snippets."""

    __tablename__ = "collections"
    __table_args__ = (
        Index("ix_collections_owner_id", "owner_id"),
        Index("ix_collections_visibility", "visibility"),
        Index("ix_collections_parent_id", "parent_id"),
        Index("ix_collections_created_at", "created_at"),
        UniqueConstraint("owner_id", "slug", name="uq_collection_owner_slug"),
    )

    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    owner_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    parent_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("collections.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    icon: Mapped[str | None] = mapped_column(String(50), nullable=True)  # lucide icon name
    color: Mapped[str] = mapped_column(String(7), default="#6366f1", nullable=False)

    visibility: Mapped[CollectionVisibility] = mapped_column(
        Enum(CollectionVisibility, native_enum=False),
        default=CollectionVisibility.PRIVATE,
        nullable=False,
    )
    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_system: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)  # "Favorites", "Recent", etc.

    snippet_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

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

    # Relationships
    owner: Mapped["User"] = relationship(back_populates="collections", lazy="selectin")
    parent: Mapped["Collection | None"] = relationship(
        back_populates="children",
        remote_side="Collection.id",
        lazy="selectin",
    )
    children: Mapped[list["Collection"]] = relationship(
        back_populates="parent",
        lazy="selectin",
    )
    snippets: Mapped[list["CollectionSnippet"]] = relationship(
        back_populates="collection",
        lazy="selectin",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Collection(name={self.name}, owner_id={self.owner_id})>"

    @property
    def full_path(self) -> str:
        """Get full path from root."""
        if self.parent:
            return f"{self.parent.full_path}/{self.slug}"
        return self.slug


class CollectionSnippet(Base):
    """Association between Collection and Snippet with ordering."""

    __tablename__ = "collection_snippets"
    __table_args__ = (
        Index("ix_collection_snippets_collection_id", "collection_id"),
        Index("ix_collection_snippets_snippet_id", "snippet_id"),
        Index("ix_collection_snippets_position", "position"),
        UniqueConstraint("collection_id", "snippet_id", name="uq_collection_snippet"),
    )

    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    collection_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("collections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    snippet_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("snippets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)  # personal note for this snippet in this collection

    added_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    collection: Mapped["Collection"] = relationship(back_populates="snippets", lazy="selectin")
    snippet: Mapped["Snippet"] = relationship(back_populates="collections", lazy="selectin")

    def __repr__(self) -> str:
        return f"<CollectionSnippet(collection_id={self.collection_id}, snippet_id={self.snippet_id})>"