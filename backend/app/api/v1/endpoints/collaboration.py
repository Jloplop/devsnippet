"""Collaboration endpoints (REST + WebSocket)."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.database import get_db
from app.core.logging import get_logger, log_audit
from app.core.security import decode_token, get_current_user_id
from app.models.collaboration import (
    Collaboration,
    CollaborationInvite,
    CollaborationRole,
    CollaborationStatus,
    Comment,
)
from app.models.snippet import Snippet, SnippetVisibility
from app.models.user import User
from app.schemas.collaboration import (
    CollaborationInviteCreate,
    CollaborationInviteResponse,
    CommentCreate,
    CommentResponse,
    CommentUpdate,
)
from app.schemas.common import PaginatedResponse

router = APIRouter()
logger = get_logger(__name__)

# ────────----------------------------
# Connection Manager for WebSockets
# ────────----------------------------
class ConnectionManager:
    """Manage WebSocket connections for collaboration."""

    def __init__(self):
        self.active_connections: dict[UUID, dict[UUID, WebSocket]] = {}  # snippet_id -> {user_id: ws}
        self.user_info: dict[UUID, dict] = {}  # user_id -> info

    async def connect(self, websocket: WebSocket, snippet_id: UUID, user_id: UUID, user_data: dict):
        await websocket.accept()
        if snippet_id not in self.active_connections:
            self.active_connections[snippet_id] = {}
        self.active_connections[snippet_id][user_id] = websocket
        self.user_info[user_id] = user_data
        logger.info("ws_connected", snippet_id=str(snippet_id), user_id=str(user_id))

    def disconnect(self, snippet_id: UUID, user_id: UUID):
        if snippet_id in self.active_connections:
            self.active_connections[snippet_id].pop(user_id, None)
            if not self.active_connections[snippet_id]:
                del self.active_connections[snippet_id]
        self.user_info.pop(user_id, None)
        logger.info("ws_disconnected", snippet_id=str(snippet_id), user_id=str(user_id))

    async def send_personal_message(self, message: dict, websocket: WebSocket):
        await websocket.send_json(message)

    async def broadcast(self, snippet_id: UUID, message: dict, exclude_user: UUID | None = None):
        if snippet_id in self.active_connections:
            for user_id, ws in self.active_connections[snippet_id].items():
                if user_id != exclude_user:
                    try:
                        await ws.send_json(message)
                    except Exception:
                        pass  # Connection might be closed

    async def broadcast_to_others(self, snippet_id: UUID, user_id: UUID, message: dict):
        await self.broadcast(snippet_id, message, exclude_user=user_id)


manager = ConnectionManager()


# ────────----------------------------
# REST Endpoints - Invites
# ────────----------------------------
@router.post(
    "/invites",
    response_model=CollaborationInviteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create collaboration invite",
)
async def create_invite(
    data: CollaborationInviteCreate,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> CollaborationInviteResponse:
    """Invite a user to collaborate on a snippet."""
    # Verify snippet access
    result = await session.execute(
        select(Snippet).options(selectinload(Snippet.owner)).where(Snippet.id == data.snippet_id)
    )
    snippet = result.scalar_one_or_none()

    if not snippet:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Snippet not found",
        )

    if snippet.owner_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only snippet owner can invite collaborators",
        )

    # Determine invitee
    invitee_id = data.invitee_id
    invitee_email = data.invitee_email

    if not invitee_id and not invitee_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either invitee_id or invitee_email required",
        )

    if invitee_email and not invitee_id:
        result = await session.execute(select(User).where(User.email == invitee_email))
        invitee = result.scalar_one_or_none()
        if invitee:
            invitee_id = invitee.id

    # Create invite
    invite = CollaborationInvite(
        snippet_id=data.snippet_id,
        inviter_id=user_id,
        invitee_id=invitee_id,
        invitee_email=invitee_email,
        role=data.role,
        token=uuid4().hex,
        message=data.message,
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )

    session.add(invite)
    await session.commit()
    await session.refresh(invite)

    # TODO: Send email notification if invitee_email provided

    log_audit(
        action="collab_invite_created",
        resource_type="collaboration_invite",
        resource_id=str(invite.id),
        user_id=str(user_id),
        success=True,
        details={"snippet_id": str(data.snippet_id), "invitee_id": str(invitee_id) if invitee_id else None},
    )

    return CollaborationInviteResponse.model_validate(invite)


@router.get(
    "/invites",
    response_model=PaginatedResponse[CollaborationInviteResponse],
    summary="List collaboration invites",
)
async def list_invites(
    status_filter: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[CollaborationInviteResponse]:
    """List invites sent or received by current user."""
    from sqlalchemy import or_, func

    query = select(CollaborationInvite).options(
        selectinload(CollaborationInvite.inviter),
        selectinload(CollaborationInvite.invitee),
        selectinload(CollaborationInvite.snippet),
    ).where(
        or_(
            CollaborationInvite.inviter_id == user_id,
            CollaborationInvite.invitee_id == user_id,
        )
    )

    if status_filter:
        query = query.where(CollaborationInvite.status == status_filter)

    query = query.order_by(CollaborationInvite.created_at.desc())

    total = await session.scalar(select(func.count()).select_from(query.subquery()))

    offset = (page - 1) * page_size
    result = await session.execute(query.offset(offset).limit(page_size))
    invites = result.scalars().all()

    return PaginatedResponse(
        items=[CollaborationInviteResponse.model_validate(i) for i in invites],
        total=total or 0,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size if total else 0,
        has_next=page * page_size < (total or 0),
        has_prev=page > 1,
    )


@router.post(
    "/invites/{invite_id}/accept",
    response_model=CollaborationInviteResponse,
    summary="Accept collaboration invite",
)
async def accept_invite(
    invite_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> CollaborationInviteResponse:
    """Accept a collaboration invite."""
    result = await session.execute(
        select(CollaborationInvite)
        .options(selectinload(CollaborationInvite.snippet))
        .where(CollaborationInvite.id == invite_id)
    )
    invite = result.scalar_one_or_none()

    if not invite:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invite not found",
        )

    if invite.invitee_id != user_id and invite.invitee_email:
        # Check if email matches current user
        user_result = await session.execute(select(User).where(User.id == user_id))
        user = user_result.scalar_one()
        if user.email != invite.invitee_email:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This invite is not for you",
            )

    if invite.status != CollaborationInvite.InviteStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invite already processed",
        )

    if invite.expires_at < datetime.now(UTC):
        invite.status = CollaborationInvite.InviteStatus.EXPIRED
        await session.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invite has expired",
        )

    # Accept invite
    invite.status = CollaborationInvite.InviteStatus.ACCEPTED
    invite.accepted_at = datetime.now(UTC)
    invite.invitee_id = user_id

    # Create collaboration session
    collab = Collaboration(
        snippet_id=invite.snippet_id,
        user_id=user_id,
        role=invite.role,
        color=_get_random_color(),
    )
    session.add(collab)

    await session.commit()
    await session.refresh(invite)

    return CollaborationInviteResponse.model_validate(invite)


@router.post(
    "/invites/{invite_id}/decline",
    response_model=CollaborationInviteResponse,
    summary="Decline collaboration invite",
)
async def decline_invite(
    invite_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> CollaborationInviteResponse:
    """Decline a collaboration invite."""
    result = await session.execute(
        select(CollaborationInvite).where(CollaborationInvite.id == invite_id)
    )
    invite = result.scalar_one_or_none()

    if not invite:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invite not found",
        )

    if invite.invitee_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized",
        )

    invite.status = CollaborationInvite.InviteStatus.DECLINED
    await session.commit()
    await session.refresh(invite)

    return CollaborationInviteResponse.model_validate(invite)


# ────────----------------------------
# REST Endpoints - Comments
# ────────----------------------------
@router.post(
    "/snippets/{snippet_id}/comments",
    response_model=CommentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add comment to snippet",
)
async def add_comment(
    snippet_id: UUID,
    data: CommentCreate,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> CommentResponse:
    """Add a comment to a snippet."""
    result = await session.execute(
        select(Snippet).where(Snippet.id == snippet_id)
    )
    snippet = result.scalar_one_or_none()

    if not snippet:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Snippet not found",
        )

    # Check visibility
    if snippet.visibility == SnippetVisibility.PRIVATE and snippet.owner_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Snippet not found",
        )

    # Verify parent comment if provided
    if data.parent_id:
        parent_result = await session.execute(
            select(Comment).where(Comment.id == data.parent_id, Comment.snippet_id == snippet_id)
        )
        parent = parent_result.scalar_one_or_none()
        if not parent:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Parent comment not found",
            )

    comment = Comment(
        snippet_id=snippet_id,
        user_id=user_id,
        parent_id=data.parent_id,
        content=data.content,
        line_start=data.line_start,
        line_end=data.line_end,
    )

    session.add(comment)
    await session.commit()
    await session.refresh(comment)

    # Load user for response
    await session.refresh(comment, ["user"])

    return CommentResponse.model_validate(comment)


@router.get(
    "/snippets/{snippet_id}/comments",
    response_model=PaginatedResponse[CommentResponse],
    summary="Get snippet comments",
)
async def get_comments(
    snippet_id: UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    user_id: UUID | None = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[CommentResponse]:
    """Get comments for a snippet."""
    result = await session.execute(
        select(Snippet).where(Snippet.id == snippet_id)
    )
    snippet = result.scalar_one_or_none()

    if not snippet:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Snippet not found",
        )

    if snippet.visibility == SnippetVisibility.PRIVATE and snippet.owner_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Snippet not found",
        )

    from sqlalchemy import func

    query = select(Comment).options(
        selectinload(Comment.user),
        selectinload(Comment.replies),
    ).where(
        Comment.snippet_id == snippet_id,
        Comment.deleted_at.is_(None),
        Comment.parent_id.is_(None),  # Only top-level comments
    ).order_by(Comment.created_at.desc())

    total = await session.scalar(select(func.count()).select_from(query.subquery()))

    offset = (page - 1) * page_size
    result = await session.execute(query.offset(offset).limit(page_size))
    comments = result.scalars().all()

    return PaginatedResponse(
        items=[CommentResponse.model_validate(c) for c in comments],
        total=total or 0,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size if total else 0,
        has_next=page * page_size < (total or 0),
        has_prev=page > 1,
    )


@router.patch(
    "/comments/{comment_id}",
    response_model=CommentResponse,
    summary="Update comment",
)
async def update_comment(
    comment_id: UUID,
    data: CommentUpdate,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> CommentResponse:
    """Update a comment."""
    result = await session.execute(
        select(Comment).where(Comment.id == comment_id)
    )
    comment = result.scalar_one_or_none()

    if not comment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Comment not found",
        )

    if comment.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not the author of this comment",
        )

    comment.content = data.content
    comment.updated_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(comment, ["user"])

    return CommentResponse.model_validate(comment)


@router.delete(
    "/comments/{comment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete comment",
)
async def delete_comment(
    comment_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> None:
    """Soft delete a comment."""
    result = await session.execute(
        select(Comment).where(Comment.id == comment_id)
    )
    comment = result.scalar_one_or_none()

    if not comment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Comment not found",
        )

    if comment.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not the author of this comment",
        )

    comment.deleted_at = datetime.now(UTC)
    await session.commit()


# ────────----------------------------
# WebSocket Endpoint
# ────────----------------------------
@router.websocket("/ws/{snippet_id}")
async def collaboration_websocket(
    websocket: WebSocket,
    snippet_id: UUID,
    token: str = Query(...),
    session: AsyncSession = Depends(get_db),
):
    """WebSocket endpoint for real-time collaboration."""
    settings = get_settings()

    # Authenticate user via token
    try:
        payload = decode_token(token)
        user_id = UUID(payload.sub)
    except Exception:
        await websocket.close(code=4001, reason="Invalid token")
        return

    # Verify user exists
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        await websocket.close(code=4002, reason="User not found")
        return

    # Verify snippet access
    result = await session.execute(
        select(Snippet).where(Snippet.id == snippet_id)
    )
    snippet = result.scalar_one_or_none()
    if not snippet:
        await websocket.close(code=4003, reason="Snippet not found")
        return

    # Check visibility
    if snippet.visibility == SnippetVisibility.PRIVATE and snippet.owner_id != user_id:
        await websocket.close(code=4003, reason="Snippet not found")
        return

    # Get or create collaboration session
    result = await session.execute(
        select(Collaboration).where(
            Collaboration.snippet_id == snippet_id,
            Collaboration.user_id == user_id,
        )
    )
    collab = result.scalar_one_or_none()

    if not collab:
        collab = Collaboration(
            snippet_id=snippet_id,
            user_id=user_id,
            role=CollaborationRole.EDITOR if snippet.owner_id == user_id else CollaborationRole.VIEWER,
            color=_get_random_color(),
        )
        session.add(collab)
    else:
        collab.status = CollaborationStatus.ACTIVE
        collab.last_active_at = datetime.now(UTC)

    await session.commit()

    # Prepare user data
    user_data = {
        "user_id": str(user.id),
        "username": user.username,
        "full_name": user.full_name,
        "avatar_url": user.avatar_url,
        "color": collab.color,
        "role": collab.role.value,
    }

    # Connect
    await manager.connect(websocket, snippet_id, user_id, user_data)

    # Send current state
    await _send_collab_state(websocket, snippet_id, user_id, session)

    # Notify others
    await manager.broadcast_to_others(snippet_id, user_id, {
        "type": "user_joined",
        "payload": user_data,
    })

    try:
        while True:
            data = await websocket.receive_json()
            await _handle_ws_message(snippet_id, user_id, data, session)
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.error("ws_error", error=str(e), snippet_id=str(snippet_id), user_id=str(user_id))
    finally:
        manager.disconnect(snippet_id, user_id)

        # Update collaboration status
        result = await session.execute(
            select(Collaboration).where(
                Collaboration.snippet_id == snippet_id,
                Collaboration.user_id == user_id,
            )
        )
        collab = result.scalar_one_or_none()
        if collab:
            collab.status = CollaborationStatus.PAUSED
            collab.left_at = datetime.now(UTC)
            await session.commit()

        # Notify others
        await manager.broadcast_to_others(snippet_id, user_id, {
            "type": "user_left",
            "payload": {"user_id": str(user_id)},
        })


async def _send_collab_state(
    websocket: WebSocket,
    snippet_id: UUID,
    user_id: UUID,
    session: AsyncSession,
):
    """Send current collaboration state to newly connected user."""
    result = await session.execute(
        select(Collaboration).options(selectinload(Collaboration.user))
        .where(Collaboration.snippet_id == snippet_id)
    )
    collaborations = result.scalars().all()

    users = []
    current_user_role = CollaborationRole.VIEWER
    for c in collaborations:
        users.append({
            "user_id": str(c.user_id),
            "username": c.user.username if c.user else "Unknown",
            "full_name": c.user.full_name if c.user else None,
            "avatar_url": c.user.avatar_url if c.user else None,
            "color": c.color,
            "role": c.role.value,
            "cursor_position": c.cursor_position,
            "selection": c.selection,
            "last_active_at": c.last_active_at.isoformat() if c.last_active_at else None,
        })
        if c.user_id == user_id:
            current_user_role = c.role

    await websocket.send_json({
        "type": "state",
        "payload": {
            "snippet_id": str(snippet_id),
            "users": users,
            "current_user_role": current_user_role.value,
            "can_edit": current_user_role in [CollaborationRole.OWNER, CollaborationRole.EDITOR],
            "can_comment": True,
            "can_invite": current_user_role == CollaborationRole.OWNER,
        },
    })


async def _handle_ws_message(
    snippet_id: UUID,
    user_id: UUID,
    data: dict,
    session: AsyncSession,
):
    """Handle incoming WebSocket message."""
    msg_type = data.get("type")
    payload = data.get("payload", {})

    if msg_type == "cursor":
        # Update cursor position
        result = await session.execute(
            select(Collaboration).where(
                Collaboration.snippet_id == snippet_id,
                Collaboration.user_id == user_id,
            )
        )
        collab = result.scalar_one_or_none()
        if collab:
            collab.cursor_position = payload.get("position")
            collab.selection = payload.get("selection")
            collab.last_active_at = datetime.now(UTC)
            await session.commit()

        # Broadcast to others
        await manager.broadcast_to_others(snippet_id, user_id, {
            "type": "cursor_update",
            "payload": {
                "user_id": str(user_id),
                "position": payload.get("position"),
                "selection": payload.get("selection"),
            },
        })

    elif msg_type == "content_change":
        # Broadcast content change (OT/CRDT operations)
        await manager.broadcast_to_others(snippet_id, user_id, {
            "type": "content_change",
            "payload": payload,
        })

    elif msg_type == "presence":
        # Update presence status
        result = await session.execute(
            select(Collaboration).where(
                Collaboration.snippet_id == snippet_id,
                Collaboration.user_id == user_id,
            )
        )
        collab = result.scalar_one_or_none()
        if collab:
            collab.last_active_at = datetime.now(UTC)
            await session.commit()

        await manager.broadcast_to_others(snippet_id, user_id, {
            "type": "presence_update",
            "payload": {
                "user_id": str(user_id),
                "status": payload.get("status", "active"),
            },
        })


def _get_random_color() -> str:
    """Get a random color for user cursor."""
    import random
    colors = [
        "#ef4444", "#f97316", "#f59e0b", "#eab308",
        "#84cc16", "#22c55e", "#10b981", "#14b8a6",
        "#06b6d4", "#0ea5e9", "#3b82f6", "#6366f1",
        "#8b5cf6", "#a855f7", "#d946ef", "#ec4899",
    ]
    return random.choice(colors)