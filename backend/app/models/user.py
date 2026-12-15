"""User model and related types."""

import enum
from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.snippet import Snippet
    from app.models.collection import Collection
    from app.models.collaboration import Collaboration, CollaborationInvite


class UserRole(str, enum.Enum):
    """User roles."""

    USER = "user"
    ADMIN = "admin"
    MODERATOR = "moderator"


class UserStatus(str, enum.Enum):
    """User account status."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"
    PENDING_VERIFICATION = "pending_verification"


class User(Base):
    """User model."""

    __tablename__ = "users"
    __table_args__ = (
        Index("ix_users_email", "email", unique=True),
        Index("ix_users_username", "username", unique=True),
        Index("ix_users_status", "status"),
        Index("ix_users_created_at", "created_at"),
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
    # Authentication Fields
    # ──────────────────────────────────────────────
    email: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,
        index=True,
    )
    username: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        unique=True,
        index=True,
    )
    hashed_password: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    # ──────────────────────────────────────────────
    # Profile Fields
    # ──────────────────────────────────────────────
    full_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    website: Mapped[str | None] = mapped_column(String(255), nullable=True)
    location: Mapped[str | None] = mapped_column(String(100), nullable=True)
    github_username: Mapped[str | None] = mapped_column(String(50), nullable=True)
    twitter_username: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # ──────────────────────────────────────────────
    # Account Status
    # ──────────────────────────────────────────────
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, native_enum=False),
        default=UserRole.USER,
        nullable=False,
    )
    status: Mapped[UserStatus] = mapped_column(
        Enum(UserStatus, native_enum=False),
        default=UserStatus.PENDING_VERIFICATION,
        nullable=False,
    )
    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    is_superuser: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    # ──────────────────────────────────────────────
    # Security Fields
    # ──────────────────────────────────────────────
    failed_login_attempts: Mapped[int] = mapped_column(default=0, nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    password_changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    email_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # ──────────────────────────────────────────────
    # Preferences (JSON)
    # ──────────────────────────────────────────────
    preferences: Mapped[dict] = mapped_column(
        default=dict,
        nullable=False,
    )  # theme, editor_settings, notifications, etc.

    # ──────────────────────────────────────────────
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

    # ──────────────────────────────────────────────
    # Relationships
    # ──────────────────────────────────────────────
    snippets: Mapped[list["Snippet"]] = relationship(
        back_populates="owner",
        lazy="selectin",
    )
    collections: Mapped[list["Collection"]] = relationship(
        back_populates="owner",
        lazy="selectin",
    )
    collaborations: Mapped[list["Collaboration"]] = relationship(
        back_populates="user",
        lazy="selectin",
    )
    sent_invites: Mapped[list["CollaborationInvite"]] = relationship(
        back_populates="inviter",
        foreign_keys="CollaborationInvite.inviter_id",
        lazy="selectin",
    )
    received_invites: Mapped[list["CollaborationInvite"]] = relationship(
        back_populates="invitee",
        foreign_keys="CollaborationInvite.invitee_id",
        lazy="selectin",
    )

    # ──────────────────────────────────────────────
    # Methods
    # ──────────────────────────────────────────────
    def __repr__(self) -> str:
        return f"<User(id={self.id}, username={self.username}, email={self.email})>"

    @property
    def display_name(self) -> str:
        """Get display name for UI."""
        return self.full_name or self.username

    def can_login(self) -> bool:
        """Check if user can log in."""
        if self.status != UserStatus.ACTIVE:
            return False
        if self.locked_until and self.locked_until > datetime.now(UTC):
            return False
        return self.is_active and not self.deleted_at