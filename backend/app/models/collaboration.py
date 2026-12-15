"""Collaboration models for real-time snippet editing."""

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
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.snippet import Snippet


class CollaborationRole(str, enum.Enum):
    """Roles in a collaboration session."""

    OWNER = "owner"
    EDITOR = "editor"
    VIEWER = "viewer"


class CollaborationStatus(str, enum.Enum):
    """Collaboration session status."""

    ACTIVE = "active"
    PAUSED = "paused"
    ENDED = "ended"


class Collaboration(Base):
    """Real-time collaboration session on a snippet."""

    __tablename__ = "collaborations"
    __table_args__ = (
        Index("ix_collaborations_snippet_id", "snippet_id"),
        Index("ix_collaborations_user_id", "user_id"),
        Index("ix_collaborations_status", "status"),
        UniqueConstraint("snippet_id", "user_id", name="uq_collaboration_snippet_user"),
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

    user_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    role: Mapped[CollaborationRole] = mapped_column(
        Enum(CollaborationRole, native_enum=False),
        default=CollaborationRole.VIEWER,
        nullable=False,
    )
    status: Mapped[CollaborationStatus] = mapped_column(
        Enum(CollaborationStatus, native_enum=False),
        default=CollaborationStatus.ACTIVE,
        nullable=False,
    )

    # Presence data
    cursor_position: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    selection: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    color: Mapped[str] = mapped_column(String(7), nullable=False)  # assigned cursor color

    # Settings
    can_edit: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    can_comment: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    can_invite: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    last_active_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    left_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Relationships
    snippet: Mapped["Snippet"] = relationship(lazy="selectin")
    user: Mapped["User"] = relationship(back_populates="collaborations", lazy="selectin")

    def __repr__(self) -> str:
        return f"<Collaboration(snippet_id={self.snippet_id}, user_id={self.user_id}, role={self.role})>"


class CollaborationInvite(Base):
    """Invitation to collaborate on a snippet."""

    __tablename__ = "collaboration_invites"
    __table_args__ = (
        Index("ix_collab_invites_snippet_id", "snippet_id"),
        Index("ix_collab_invites_invitee_id", "invitee_id"),
        Index("ix_collab_invites_token", "token", unique=True),
        Index("ix_collab_invites_status", "status"),
    )

    class InviteStatus(str, enum.Enum):
        PENDING = "pending"
        ACCEPTED = "accepted"
        DECLINED = "declined"
        EXPIRED = "expired"
        REVOKED = "revoked"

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

    inviter_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    invitee_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    invitee_email: Mapped[str | None] = mapped_column(String(255), nullable=True)

    role: Mapped[CollaborationRole] = mapped_column(
        Enum(CollaborationRole, native_enum=False),
        default=CollaborationRole.EDITOR,
        nullable=False,
    )

    token: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    status: Mapped[InviteStatus] = mapped_column(
        Enum(InviteStatus, native_enum=False),
        default=InviteStatus.PENDING,
        nullable=False,
    )

    message: Mapped[str | None] = mapped_column(Text, nullable=True)

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationships
    snippet: Mapped["Snippet"] = relationship(lazy="selectin")
    inviter: Mapped["User"] = relationship(
        back_populates="sent_invites",
        foreign_keys=[inviter_id],
        lazy="selectin",
    )
    invitee: Mapped["User | None"] = relationship(
        back_populates="received_invites",
        foreign_keys=[invitee_id],
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<CollaborationInvite(snippet_id={self.snippet_id}, status={self.status})>"


class Comment(Base):
    """Comments on snippets (for code review)."""

    __tablename__ = "comments"
    __table_args__ = (
        Index("ix_comments_snippet_id", "snippet_id"),
        Index("ix_comments_user_id", "user_id"),
        Index("ix_comments_parent_id", "parent_id"),
        Index("ix_comments_created_at", "created_at"),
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

    user_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    parent_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("comments.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    content: Mapped[str] = mapped_column(Text, nullable=False)

    # Code location (for inline comments)
    line_start: Mapped[int | None] = mapped_column(nullable=True)
    line_end: Mapped[int | None] = mapped_column(nullable=True)

    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    resolved_by_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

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
    user: Mapped["User"] = relationship(lazy="selectin")
    replies: Mapped[list["Comment"]] = relationship(
        back_populates="parent",
        lazy="selectin",
    )
    parent: Mapped["Comment | None"] = relationship(
        back_populates="replies",
        remote_side="Comment.id",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<Comment(id={self.id}, snippet_id={self.snippet_id}, user_id={self.user_id})>"