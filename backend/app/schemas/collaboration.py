"""Collaboration schemas."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.models.collaboration import CollaborationRole, CollaborationInvite
from app.schemas.common import IDModel, TimestampedModel
from app.schemas.user import UserPublic


# ────────----------------------------
# Constraints
# ────────----------------------------
CommentContentStr = Annotated[str, StringConstraints(min_length=1, max_length=5000)]
InviteMessageStr = Annotated[str, StringConstraints(max_length=500)]


# ────────----------------------------
# Collaboration Invite Schemas
# ────────----------------------------
class CollaborationInviteCreate(BaseModel):
    """Create collaboration invite request."""

    invitee_email: EmailStr | None = None
    invitee_id: UUID | None = None
    role: CollaborationRole = CollaborationRole.EDITOR
    message: InviteMessageStr | None = None


class CollaborationInviteResponse(IDModel, TimestampedModel):
    """Collaboration invite response."""

    snippet_id: UUID
    inviter_id: UUID
    invitee_id: UUID | None = None
    invitee_email: str | None = None
    role: CollaborationRole
    status: CollaborationInvite.InviteStatus
    message: str | None = None
    expires_at: datetime
    accepted_at: datetime | None = None
    inviter: UserPublic


# ────────----------------------------
# Comment Schemas
# ────────----------------------------
class CommentCreate(BaseModel):
    """Create comment request."""

    content: CommentContentStr
    parent_id: UUID | None = None
    line_start: int | None = None
    line_end: int | None = None


class CommentUpdate(BaseModel):
    """Update comment request."""

    content: CommentContentStr


class CommentResponse(IDModel, TimestampedModel):
    """Comment response."""

    snippet_id: UUID
    user_id: UUID
    parent_id: UUID | None = None
    content: str
    line_start: int | None = None
    line_end: int | None = None
    is_resolved: bool
    resolved_by_id: UUID | None = None
    resolved_at: datetime | None = None
    user: UserPublic
    replies_count: int = 0


# ────────----------------------------
# Real-time Collaboration Schemas (WebSocket)
# ────────----------------------------
class CollaborationUser(BaseModel):
    """User in collaboration session."""

    user_id: UUID
    username: str
    full_name: str | None = None
    avatar_url: str | None = None
    color: str
    role: CollaborationRole
    cursor_position: dict | None = None
    selection: dict | None = None
    last_active_at: datetime


class CollaborationState(BaseModel):
    """Full collaboration state."""

    snippet_id: UUID
    users: list[CollaborationUser]
    current_user_role: CollaborationRole
    can_edit: bool
    can_comment: bool
    can_invite: bool


class WSMessage(BaseModel):
    """WebSocket message base."""

    type: str
    payload: dict
    timestamp: datetime = Field(default_factory=lambda: datetime.now(__import__("datetime").UTC))
    user_id: UUID | None = None


# Message types
class WSCursorUpdate(BaseModel):
    """Cursor position update."""

    position: dict  # {line: int, column: int}
    selection: dict | None = None  # {start: {line, column}, end: {line, column}}


class WSContentChange(BaseModel):
    """Content change (operational transform / CRDT)."""

    ops: list[dict]  # Operations for OT/CRDT
    version: int


class WSPresenceUpdate(BaseModel):
    """User presence update."""

    status: str  # "active", "idle", "away"
    cursor_position: dict | None = None
    selection: dict | None = None