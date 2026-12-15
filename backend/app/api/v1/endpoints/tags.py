"""Tag endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.logging import get_logger
from app.core.security import get_current_user_id
from app.models.tag import Tag, snippet_tags
from app.models.snippet import Snippet
from app.schemas.common import PaginatedResponse
from app.schemas.tag import TagCreate, TagResponse, TagUpdate, TagWithCount

router = APIRouter()
logger = get_logger(__name__)


@router.post(
    "",
    response_model=TagResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create tag",
)
async def create_tag(
    data: TagCreate,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> TagResponse:
    """Create a new tag."""
    # Check if tag exists for user
    result = await session.execute(
        select(Tag).where(Tag.name == data.name, Tag.owner_id == user_id)
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tag already exists",
        )

    tag = Tag(
        owner_id=user_id,
        name=data.name,
        slug=data.name.lower(),
        description=data.description,
        color=data.color,
    )

    session.add(tag)
    await session.commit()
    await session.refresh(tag)

    return TagResponse.model_validate(tag)


@router.get(
    "",
    response_model=PaginatedResponse[TagWithCount],
    summary="List tags",
)
async def list_tags(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    q: str | None = Query(None),
    include_system: bool = Query(True),
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[TagWithCount]:
    """List user's tags with snippet counts."""
    query = select(Tag).where(
        or_(
            Tag.owner_id == user_id,
            Tag.is_system == True,
        )
    )

    if not include_system:
        query = query.where(Tag.is_system == False)

    if q:
        query = query.where(Tag.name.ilike(f"%{q}%"))

    query = query.order_by(Tag.usage_count.desc(), Tag.name)

    # Get snippet counts
    total = await session.scalar(select(func.count()).select_from(query.subquery()))

    offset = (page - 1) * page_size
    result = await session.execute(query.offset(offset).limit(page_size))
    tags = result.scalars().all()

    # Get snippet counts for each tag
    tag_ids = [t.id for t in tags]
    counts = {}
    if tag_ids:
        count_result = await session.execute(
            select(snippet_tags.c.tag_id, func.count(snippet_tags.c.snippet_id))
            .where(snippet_tags.c.tag_id.in_(tag_ids))
            .group_by(snippet_tags.c.tag_id)
        )
        counts = {row[0]: row[1] for row in count_result.all()}

    items = []
    for tag in tags:
        item = TagWithCount.model_validate(tag)
        item.snippet_count = counts.get(tag.id, 0)
        items.append(item)

    return PaginatedResponse(
        items=items,
        total=total or 0,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size if total else 0,
        has_next=page * page_size < (total or 0),
        has_prev=page > 1,
    )


@router.get(
    "/popular",
    response_model=list[TagWithCount],
    summary="Get popular tags",
)
async def get_popular_tags(
    limit: int = Query(20, ge=1, le=100),
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> list[TagWithCount]:
    """Get most used tags."""
    result = await session.execute(
        select(Tag)
        .where(
            or_(
                Tag.owner_id == user_id,
                Tag.is_system == True,
            )
        )
        .order_by(Tag.usage_count.desc())
        .limit(limit)
    )
    tags = result.scalars().all()

    tag_ids = [t.id for t in tags]
    counts = {}
    if tag_ids:
        count_result = await session.execute(
            select(snippet_tags.c.tag_id, func.count(snippet_tags.c.snippet_id))
            .where(snippet_tags.c.tag_id.in_(tag_ids))
            .group_by(snippet_tags.c.tag_id)
        )
        counts = {row[0]: row[1] for row in count_result.all()}

    items = []
    for tag in tags:
        item = TagWithCount.model_validate(tag)
        item.snippet_count = counts.get(tag.id, 0)
        items.append(item)

    return items


@router.get(
    "/{tag_id}",
    response_model=TagResponse,
    summary="Get tag",
)
async def get_tag(
    tag_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> TagResponse:
    """Get a tag by ID."""
    result = await session.execute(
        select(Tag).where(
            Tag.id == tag_id,
            or_(Tag.owner_id == user_id, Tag.is_system == True),
        )
    )
    tag = result.scalar_one_or_none()

    if not tag:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tag not found",
        )

    return TagResponse.model_validate(tag)


@router.patch(
    "/{tag_id}",
    response_model=TagResponse,
    summary="Update tag",
)
async def update_tag(
    tag_id: UUID,
    data: TagUpdate,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> TagResponse:
    """Update a tag."""
    result = await session.execute(
        select(Tag).where(Tag.id == tag_id, Tag.owner_id == user_id)
    )
    tag = result.scalar_one_or_none()

    if not tag:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tag not found",
        )

    if tag.is_system:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot modify system tag",
        )

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(tag, field, value)

    await session.commit()
    await session.refresh(tag)

    return TagResponse.model_validate(tag)


@router.delete(
    "/{tag_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete tag",
)
async def delete_tag(
    tag_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> None:
    """Delete a tag."""
    result = await session.execute(
        select(Tag).where(Tag.id == tag_id, Tag.owner_id == user_id)
    )
    tag = result.scalar_one_or_none()

    if not tag:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tag not found",
        )

    if tag.is_system:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot delete system tag",
        )

    await session.delete(tag)
    await session.commit()


@router.get(
    "/{tag_id}/snippets",
    response_model=PaginatedResponse[dict],
    summary="Get snippets with tag",
)
async def get_tag_snippets(
    tag_id: UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[dict]:
    """Get snippets tagged with this tag."""
    # Verify tag access
    result = await session.execute(
        select(Tag).where(
            Tag.id == tag_id,
            or_(Tag.owner_id == user_id, Tag.is_system == True),
        )
    )
    tag = result.scalar_one_or_none()

    if not tag:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tag not found",
        )

    from app.models.snippet import Snippet, SnippetVisibility
    from sqlalchemy import or_

    query = select(Snippet).options(
        selectinload(Snippet.owner),
        selectinload(Snippet.tags),
    ).where(
        Snippet.is_deleted == False,
        Snippet.tags.any(Tag.id == tag_id),
    )

    # Apply visibility
    query = query.where(
        or_(
            Snippet.visibility == SnippetVisibility.PUBLIC,
            Snippet.owner_id == user_id,
        )
    ).order_by(Snippet.updated_at.desc())

    total = await session.scalar(select(func.count()).select_from(query.subquery()))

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


from sqlalchemy import or_  # noqa: E402