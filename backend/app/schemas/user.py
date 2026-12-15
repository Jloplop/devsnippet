"""User schemas."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.models.user import UserRole, UserStatus
from app.schemas.common import IDModel, TimestampedModel


# ──────────────────────────────────────────────
# Constraints
# ────────----------------------------
UsernameStr = Annotated[str, StringConstraints(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_-]+$")]
NameStr = Annotated[str, StringConstraints(min_length=1, max_length=100)]
BioStr = Annotated[str, StringConstraints(max_length=500)]
UrlStr = Annotated[str, StringConstraints(max_length=255, pattern=r"^https?://")]


# ────────----------------------------
# Preferences
# ────────----------------------------
class EditorSettings(BaseModel):
    """Editor preferences."""

    model_config = ConfigDict(extra="allow")

    theme: str = "vs-dark"
    font_size: int = 14
    font_family: str = "JetBrains Mono"
    tab_size: int = 2
    word_wrap: str = "on"
    minimap: bool = True
    line_numbers: str = "on"
    format_on_save: bool = True
    bracket_pair_colorization: bool = True


class NotificationSettings(BaseModel):
    """Notification preferences."""

    model_config = ConfigDict(extra="allow")

    email_on_comment: bool = True
    email_on_invite: bool = True
    email_on_mention: bool = True
    email_weekly_digest: bool = False
    push_on_comment: bool = True
    push_on_invite: bool = True


class UserPreferences(BaseModel):
    """User preferences."""

    model_config = ConfigDict(extra="allow")

    theme: str = "system"  # light, dark, system
    language: str = "en"
    timezone: str = "UTC"
    editor: EditorSettings = Field(default_factory=EditorSettings)
    notifications: NotificationSettings = Field(default_factory=NotificationSettings)
    privacy: dict = Field(default_factory=dict)  # profile_visibility, show_email, etc.


# ────────----------------------------
# Request Schemas
# ────────----------------------------
class UserCreate(BaseModel):
    """Create user request."""

    email: EmailStr
    username: UsernameStr
    password: Annotated[str, StringConstraints(min_length=8, max_length=128)]
    full_name: NameStr | None = None


class UserUpdate(BaseModel):
    """Update user request."""

    full_name: NameStr | None = None
    bio: BioStr | None = None
    website: UrlStr | None = None
    location: Annotated[str, StringConstraints(max_length=100)] | None = None
    github_username: Annotated[str, StringConstraints(max_length=50, pattern=r"^[a-zA-Z0-9_-]+$")] | None = None
    twitter_username: Annotated[str, StringConstraints(max_length=50, pattern=r"^[a-zA-Z0-9_]+$")] | None = None
    preferences: UserPreferences | None = None
    avatar_url: UrlStr | None = None


class UserPasswordChange(BaseModel):
    """Change password request."""

    current_password: str
    new_password: Annotated[str, StringConstraints(min_length=8, max_length=128)]


# ────────----------------------------
# Response Schemas
# ────────----------------------------
class UserPublic(IDModel):
    """Public user profile."""

    username: str
    full_name: str | None = None
    avatar_url: str | None = None
    bio: str | None = None
    website: str | None = None
    location: str | None = None
    github_username: str | None = None
    twitter_username: str | None = None
    created_at: datetime
    snippet_count: int = 0
    collection_count: int = 0
    follower_count: int = 0
    following_count: int = 0


class UserResponse(UserPublic):
    """Full user response (for authenticated user)."""

    email: EmailStr
    role: UserRole
    status: UserStatus
    is_verified: bool
    is_active: bool
    is_superuser: bool
    last_login_at: datetime | None = None
    preferences: UserPreferences


class UserAdminUpdate(BaseModel):
    """Admin user update."""

    role: UserRole | None = None
    status: UserStatus | None = None
    is_verified: bool | None = None
    is_active: bool | None = None
    is_superuser: bool | None = None