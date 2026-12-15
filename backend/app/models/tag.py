"""Tag model for snippet categorization."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import uuid4

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.snippet import Snippet
    from app.models.user import User


class Tag(Base):
    """Tag model for categorizing snippets."""

    __tablename__ = "tags"
    __table_args__ = (
        Index("ix_tags_name", "name", unique=True),
        Index("ix_tags_owner_id", "owner_id"),
        Index("ix_tags_is_system", "is_system"),
        UniqueConstraint("owner_id", "name", name="uq_tag_owner_name"),
    )

    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    owner_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    name: Mapped[str] = mapped_column(String(50), nullable=False)
    slug: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[str | None] = mapped_column(String(200), nullable=True)
    color: Mapped[str] = mapped_column(String(7), default="#6366f1", nullable=False)  # hex color

    is_system: Mapped[bool] = mapped_column(default=False, nullable=False)  # system tags (e.g., "bug", "todo")
    usage_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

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

    # Relationships
    snippets: Mapped[list["Snippet"]] = relationship(
        secondary="snippet_tags",
        back_populates="tags",
        lazy="selectin",
    )
    owner: Mapped["User | None"] = relationship(lazy="selectin")

    def __repr__(self) -> str:
        return f"<Tag(name={self.name}, color={self.color})>"


# Association table for many-to-many Snippet <-> Tag
snippet_tags = Table(
    "snippet_tags",
    Base.metadata,
    Column(
        "snippet_id",
        UUID(as_uuid=True),
        ForeignKey("snippets.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "tag_id",
        UUID(as_uuid=True),
        ForeignKey("tags.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Index("ix_snippet_tags_snippet_id", "snippet_id"),
    Index("ix_snippet_tags_tag_id", "tag_id"),
)


from sqlalchemy import Column, Table  # noqa: E402