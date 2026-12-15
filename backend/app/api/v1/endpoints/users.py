"""User endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.logging import get_logger
from app.core.security import get_current_user_id
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.user import UserAdminUpdate, UserResponse, UserUpdate, UserPublic

router = APIRouter()
logger = get_logger(__name__)


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current user profile",
)
async def get_me(
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Get current authenticated user's full profile."""
    result = await session.execute(
        select(User)
        .options(selectinload(User.snippets), selectinload(User.collections))
        .where(User.id == user_id)
    )
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    return UserResponse.model_validate(user)


@router.patch(
    "/me",
    response_model=UserResponse,
    summary="Update current user profile",
)
async def update_me(
    data: UserUpdate,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Update current user's profile."""
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    # Update fields
    update_data = data.model_dump(exclude_unset=True)
    if "preferences" in update_data:
        user.preferences = {**user.preferences, **update_data.pop("preferences")}

    for field, value in update_data.items():
        setattr(user, field, value)

    await session.commit()
    await session.refresh(user)

    logger.info("user_profile_updated", user_id=str(user.id))

    return UserResponse.model_validate(user)


@router.get(
    "/{username}",
    response_model=UserPublic,
    summary="Get public user profile",
)
async def get_user_public(
    username: str,
    session: AsyncSession = Depends(get_db),
) -> UserPublic:
    """Get public user profile by username."""
    result = await session.execute(
        select(User).where(User.username == username)
    )
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    if user.status.value != "active":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    # Get counts
    from app.models.snippet import Snippet
    from app.models.collection import Collection
    from sqlalchemy import func

    snippet_count = await session.scalar(
        select(func.count(Snippet.id)).where(
            Snippet.owner_id == user.id,
            Snippet.is_deleted == False,
        )
    )
    collection_count = await session.scalar(
        select(func.count(Collection.id)).where(
            Collection.owner_id == user.id,
            Collection.deleted_at.is_(None),
        )
    )

    return UserPublic(
        id=user.id,
        username=user.username,
        full_name=user.full_name,
        avatar_url=user.avatar_url,
        bio=user.bio,
        website=user.website,
        location=user.location,
        github_username=user.github_username,
        twitter_username=user.twitter_username,
        created_at=user.created_at,
        snippet_count=snippet_count or 0,
        collection_count=collection_count or 0,
        follower_count=0,  # TODO: implement follows
        following_count=0,
    )


@router.get(
    "/{username}/snippets",
    response_model=PaginatedResponse[dict],
    summary="Get user's public snippets",
)
async def get_user_snippets(
    username: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[dict]:
    """Get paginated list of user's public snippets."""
    from app.models.snippet import Snippet, SnippetVisibility
    from sqlalchemy import func

    # Get user
    result = await session.execute(select(User).where(User.username == username))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    # Build query
    query = select(Snippet).where(
        Snippet.owner_id == user.id,
        Snippet.is_deleted == False,
        Snippet.visibility == SnippetVisibility.PUBLIC,
    ).order_by(Snippet.updated_at.desc())

    # Count total
    total = await session.scalar(
        select(func.count()).select_from(query.subquery())
    )

    # Paginate
    offset = (page - 1) * page_size
    result = await session.execute(query.offset(offset).limit(page_size))
    snippets = result.scalars().all()

    items = [
        {
            "id": str(s.id),
            "title": s.title,
            "slug": s.slug,
            "description": s.description,
            "language": s.language.value,
            "visibility": s.visibility.value,
            "view_count": s.view_count,
            "copy_count": s.copy_count,
            "fork_count": s.fork_count,
            "like_count": s.like_count,
            "updated_at": s.updated_at.isoformat(),
        }
        for s in snippets
    ]

    return PaginatedResponse(
        items=items,
        total=total or 0,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size if total else 0,
        has_next=page * page_size < (total or 0),
        has_prev=page > 1,
    )


# ────────----------------------------
# Admin Endpoints
# ────────----------------------------
@router.get(
    "/",
    response_model=PaginatedResponse[UserPublic],
    summary="List users (admin)",
    dependencies=[Depends(get_current_user_id)],  # TODO: add admin check
)
async def list_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: str | None = Query(None),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[UserPublic]:
    """List all users (admin only)."""
    from sqlalchemy import func, or_

    query = select(User)

    if q:
        query = query.where(
            or_(
                User.username.ilike(f"%{q}%"),
                User.email.ilike(f"%{q}%"),
                User.full_name.ilike(f"%{q}%"),
            )
        )

    query = query.order_by(User.created_at.desc())

    total = await session.scalar(select(func.count()).select_from(query.subquery()))

    offset = (page - 1) * page_size
    result = await session.execute(query.offset(offset).limit(page_size))
    users = result.scalars().all()

    return PaginatedResponse(
        items=[UserPublic.model_validate(u) for u in users],
        total=total or 0,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size if total else 0,
        has_next=page * page_size < (total or 0),
        has_prev=page > 1,
    )


@router.patch(
    "/{user_id}",
    response_model=UserResponse,
    summary="Update user (admin)",
)
async def admin_update_user(
    user_id: UUID,
    data: UserAdminUpdate,
    session: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Update user as admin."""
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(user, field, value)

    await session.commit()
    await session.refresh(user)

    return UserResponse.model_validate(user)