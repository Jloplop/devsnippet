"""Snippet endpoints."""

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select, func, or_, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.logging import get_logger, log_audit
from app.core.security import get_current_user_id
from app.models.snippet import Snippet, SnippetLanguage, SnippetVersion, SnippetVisibility
from app.models.tag import Tag, snippet_tags
from app.models.collection import Collection, CollectionSnippet
from app.schemas.common import PaginatedResponse
from app.schemas.snippet import (
    SnippetCreate,
    SnippetFork,
    SnippetListItem,
    SnippetResponse,
    SnippetSearchParams,
    SnippetSearchResult,
    SnippetUpdate,
    SnippetVersionResponse,
)

router = APIRouter()
logger = get_logger(__name__)


# ────────----------------------------
# Helpers
# ────────----------------------------
def generate_slug(title: str, existing_slugs: set[str]) -> str:
    """Generate unique slug from title."""
    import re
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    slug = slug[:100]
    base = slug
    counter = 1
    while slug in existing_slugs:
        slug = f"{base}-{counter}"
        counter += 1
    return slug


async def get_snippet_or_404(
    session: AsyncSession,
    snippet_id: UUID,
    user_id: UUID | None = None,
    check_ownership: bool = False,
) -> Snippet:
    """Get snippet by ID with access control."""
    result = await session.execute(
        select(Snippet)
        .options(selectinload(Snippet.owner), selectinload(Snippet.tags))
        .where(Snippet.id == snippet_id)
    )
    snippet = result.scalar_one_or_none()

    if not snippet or snippet.is_deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Snippet not found",
        )

    # Check visibility
    if snippet.visibility == SnippetVisibility.PRIVATE:
        if not user_id or snippet.owner_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Snippet not found",
            )

    if check_ownership and snippet.owner_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not the owner of this snippet",
        )

    return snippet


# ────────----------------------------
# CRUD Endpoints
# ────────----------------------------
@router.post(
    "",
    response_model=SnippetResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create snippet",
)
async def create_snippet(
    request: Request,
    data: SnippetCreate,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> SnippetResponse:
    """Create a new snippet."""
    # Generate slug if not provided
    if not data.slug:
        existing = await session.execute(
            select(Snippet.slug).where(Snippet.owner_id == user_id)
        )
        existing_slugs = {row[0] for row in existing.all()}
        data.slug = generate_slug(data.title, existing_slugs)

    # Create snippet
    snippet = Snippet(
        owner_id=user_id,
        title=data.title,
        slug=data.slug,
        description=data.description,
        code=data.code,
        language=data.language,
        visibility=data.visibility,
        is_pinned=data.is_pinned,
    )

    session.add(snippet)
    await session.flush()

    # Handle tags
    if data.tag_names:
        for tag_name in data.tag_names:
            result = await session.execute(
                select(Tag).where(Tag.name == tag_name, Tag.owner_id == user_id)
            )
            tag = result.scalar_one_or_none()
            if not tag:
                tag = Tag(name=tag_name, owner_id=user_id, slug=tag_name.lower())
                session.add(tag)
            snippet.tags.append(tag)

    # Handle collections
    if data.collection_ids:
        for idx, coll_id in enumerate(data.collection_ids):
            result = await session.execute(
                select(Collection).where(Collection.id == coll_id, Collection.owner_id == user_id)
            )
            collection = result.scalar_one_or_none()
            if collection:
                cs = CollectionSnippet(
                    collection_id=collection.id,
                    snippet_id=snippet.id,
                    position=idx,
                )
                session.add(cs)

    # Create initial version
    version = SnippetVersion(
        snippet_id=snippet.id,
        version_number=1,
        title=snippet.title,
        description=snippet.description,
        code=snippet.code,
        language=snippet.language,
        change_summary="Initial version",
        changed_by_id=user_id,
    )
    session.add(version)

    await session.commit()
    await session.refresh(snippet)

    # TODO: Trigger embedding generation (background job)

    log_audit(
        action="snippet_created",
        resource_type="snippet",
        resource_id=str(snippet.id),
        user_id=str(user_id),
        success=True,
        ip=request.client.host if request.client else None,
    )

    logger.info("snippet_created", snippet_id=str(snippet.id), user_id=str(user_id))

    return SnippetResponse.model_validate(snippet)


@router.get(
    "",
    response_model=PaginatedResponse[SnippetListItem],
    summary="List snippets",
)
async def list_snippets(
    request: Request,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: str | None = Query(None),
    tags: list[str] | None = Query(None),
    language: SnippetLanguage | None = Query(None),
    visibility: SnippetVisibility | None = Query(None),
    is_pinned: bool | None = Query(None),
    sort_by: str = Query("updated_at"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    user_id: UUID | None = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[SnippetListItem]:
    """List snippets with filters and pagination."""
    # Build query
    query = select(Snippet).options(
        selectinload(Snippet.owner),
        selectinload(Snippet.tags),
    ).where(Snippet.is_deleted == False)

    # Apply visibility filter
    if user_id:
        # User can see their own private snippets
        query = query.where(
            or_(
                Snippet.visibility == SnippetVisibility.PUBLIC,
                Snippet.visibility == SnippetVisibility.UNLISTED,
                Snippet.owner_id == user_id,
            )
        )
    else:
        # Anonymous users only see public
        query = query.where(Snippet.visibility == SnippetVisibility.PUBLIC)

    # Apply filters
    if visibility:
        query = query.where(Snippet.visibility == visibility)

    if language:
        query = query.where(Snippet.language == language)

    if is_pinned is not None:
        query = query.where(Snippet.is_pinned == is_pinned)

    if tags:
        # Filter by tags (all must match)
        for tag_slug in tags:
            query = query.where(
                Snippet.tags.any(Tag.slug == tag_slug)
            )

    if q:
        # Full-text search
        query = query.where(
            or_(
                Snippet.title.ilike(f"%{q}%"),
                Snippet.description.ilike(f"%{q}%"),
                Snippet.code.ilike(f"%{q}%"),
            )
        )

    # Sorting
    sort_column = getattr(Snippet, sort_by, Snippet.updated_at)
    if sort_order == "desc":
        query = query.order_by(sort_column.desc())
    else:
        query = query.order_by(sort_column.asc())

    # Count total
    total = await session.scalar(select(func.count()).select_from(query.subquery()))

    # Paginate
    offset = (page - 1) * page_size
    result = await session.execute(query.offset(offset).limit(page_size))
    snippets = result.scalars().all()

    return PaginatedResponse(
        items=[SnippetListItem.model_validate(s) for s in snippets],
        total=total or 0,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size if total else 0,
        has_next=page * page_size < (total or 0),
        has_prev=page > 1,
    )


@router.get(
    "/{snippet_id}",
    response_model=SnippetResponse,
    summary="Get snippet",
)
async def get_snippet(
    snippet_id: UUID,
    request: Request,
    user_id: UUID | None = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> SnippetResponse:
    """Get a snippet by ID."""
    snippet = await get_snippet_or_404(session, snippet_id, user_id)

    # Increment view count
    snippet.view_count += 1
    snippet.last_accessed_at = datetime.now(UTC)
    await session.commit()

    log_audit(
        action="snippet_viewed",
        resource_type="snippet",
        resource_id=str(snippet.id),
        user_id=str(user_id) if user_id else "anonymous",
        success=True,
        ip=request.client.host if request.client else None,
    )

    return SnippetResponse.model_validate(snippet)


@router.patch(
    "/{snippet_id}",
    response_model=SnippetResponse,
    summary="Update snippet",
)
async def update_snippet(
    snippet_id: UUID,
    request: Request,
    data: SnippetUpdate,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> SnippetResponse:
    """Update a snippet (creates new version)."""
    snippet = await get_snippet_or_404(session, snippet_id, user_id, check_ownership=True)

    # Store old values for version
    old_title = snippet.title
    old_description = snippet.description
    old_code = snippet.code
    old_language = snippet.language

    # Update fields
    update_data = data.model_dump(exclude_unset=True)

    # Handle tags
    if "tag_names" in update_data:
        tag_names = update_data.pop("tag_names")
        snippet.tags.clear()
        for tag_name in tag_names:
            result = await session.execute(
                select(Tag).where(Tag.name == tag_name, Tag.owner_id == user_id)
            )
            tag = result.scalar_one_or_none()
            if not tag:
                tag = Tag(name=tag_name, owner_id=user_id, slug=tag_name.lower())
                session.add(tag)
            snippet.tags.append(tag)

    # Handle collections
    if "collection_ids" in update_data:
        collection_ids = update_data.pop("collection_ids")
        # Remove old associations
        await session.execute(
            CollectionSnippet.__table__.delete().where(
                CollectionSnippet.snippet_id == snippet.id
            )
        )
        # Add new
        for idx, coll_id in enumerate(collection_ids):
            result = await session.execute(
                select(Collection).where(Collection.id == coll_id, Collection.owner_id == user_id)
            )
            collection = result.scalar_one_or_none()
            if collection:
                cs = CollectionSnippet(
                    collection_id=collection.id,
                    snippet_id=snippet.id,
                    position=idx,
                )
                session.add(cs)

    # Apply remaining updates
    for field, value in update_data.items():
        setattr(snippet, field, value)

    snippet.current_version += 1
    snippet.updated_at = datetime.now(UTC)

    # Create version
    version = SnippetVersion(
        snippet_id=snippet.id,
        version_number=snippet.current_version,
        title=snippet.title,
        description=snippet.description,
        code=snippet.code,
        language=snippet.language,
        change_summary=data.change_summary or "Updated",
        changed_by_id=user_id,
    )
    session.add(version)

    await session.commit()
    await session.refresh(snippet)

    # TODO: Trigger embedding update (background job)

    log_audit(
        action="snippet_updated",
        resource_type="snippet",
        resource_id=str(snippet.id),
        user_id=str(user_id),
        success=True,
        ip=request.client.host if request.client else None,
    )

    logger.info("snippet_updated", snippet_id=str(snippet.id), version=snippet.current_version)

    return SnippetResponse.model_validate(snippet)


@router.delete(
    "/{snippet_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete snippet",
)
async def delete_snippet(
    snippet_id: UUID,
    request: Request,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> None:
    """Soft delete a snippet."""
    snippet = await get_snippet_or_404(session, snippet_id, user_id, check_ownership=True)

    snippet.is_deleted = True
    snippet.deleted_at = datetime.now(UTC)
    await session.commit()

    log_audit(
        action="snippet_deleted",
        resource_type="snippet",
        resource_id=str(snippet.id),
        user_id=str(user_id),
        success=True,
        ip=request.client.host if request.client else None,
    )

    logger.info("snippet_deleted", snippet_id=str(snippet.id))


@router.post(
    "/{snippet_id}/fork",
    response_model=SnippetResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Fork snippet",
)
async def fork_snippet(
    snippet_id: UUID,
    request: Request,
    data: SnippetFork,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> SnippetResponse:
    """Create a fork of a snippet."""
    original = await get_snippet_or_404(session, snippet_id, user_id)

    if original.visibility == SnippetVisibility.PRIVATE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot fork private snippet",
        )

    # Generate slug
    existing = await session.execute(
        select(Snippet.slug).where(Snippet.owner_id == user_id)
    )
    existing_slugs = {row[0] for row in existing.all()}

    title = data.title or f"Fork of {original.title}"
    slug = data.slug or generate_slug(title, existing_slugs)

    # Create fork
    fork = Snippet(
        owner_id=user_id,
        title=title,
        slug=slug,
        description=data.description or original.description,
        code=original.code,
        language=original.language,
        visibility=data.visibility,
    )

    session.add(fork)
    await session.flush()

    # Copy tags
    for tag in original.tags:
        fork.tags.append(tag)

    # Create initial version
    version = SnippetVersion(
        snippet_id=fork.id,
        version_number=1,
        title=fork.title,
        description=fork.description,
        code=fork.code,
        language=fork.language,
        change_summary=f"Forked from {original.title}",
        changed_by_id=user_id,
    )
    session.add(version)

    # Increment fork count
    original.fork_count += 1

    await session.commit()
    await session.refresh(fork)

    log_audit(
        action="snippet_forked",
        resource_type="snippet",
        resource_id=str(fork.id),
        user_id=str(user_id),
        success=True,
        details={"original_id": str(original.id)},
        ip=request.client.host if request.client else None,
    )

    return SnippetResponse.model_validate(fork)


# ────────----------------------------
# Version Endpoints
# ────────----------------------------
@router.get(
    "/{snippet_id}/versions",
    response_model=list[SnippetVersionResponse],
    summary="List snippet versions",
)
async def list_versions(
    snippet_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> list[SnippetVersionResponse]:
    """List all versions of a snippet."""
    snippet = await get_snippet_or_404(session, snippet_id, user_id)

    result = await session.execute(
        select(SnippetVersion)
        .where(SnippetVersion.snippet_id == snippet_id)
        .order_by(SnippetVersion.version_number.desc())
    )
    versions = result.scalars().all()

    return [SnippetVersionResponse.model_validate(v) for v in versions]


@router.post(
    "/{snippet_id}/versions/{version_number}/restore",
    response_model=SnippetResponse,
    summary="Restore snippet version",
)
async def restore_version(
    snippet_id: UUID,
    version_number: int,
    request: Request,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> SnippetResponse:
    """Restore a snippet to a previous version."""
    snippet = await get_snippet_or_404(session, snippet_id, user_id, check_ownership=True)

    result = await session.execute(
        select(SnippetVersion).where(
            SnippetVersion.snippet_id == snippet_id,
            SnippetVersion.version_number == version_number,
        )
    )
    version = result.scalar_one_or_none()

    if not version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Version not found",
        )

    # Create new version with old content
    snippet.title = version.title
    snippet.description = version.description
    snippet.code = version.code
    snippet.language = version.language
    snippet.current_version += 1

    new_version = SnippetVersion(
        snippet_id=snippet.id,
        version_number=snippet.current_version,
        title=snippet.title,
        description=snippet.description,
        code=snippet.code,
        language=snippet.language,
        change_summary=f"Restored from version {version_number}",
        changed_by_id=user_id,
    )
    session.add(new_version)

    await session.commit()
    await session.refresh(snippet)

    log_audit(
        action="snippet_restored",
        resource_type="snippet",
        resource_id=str(snippet.id),
        user_id=str(user_id),
        success=True,
        details={"restored_from_version": version_number},
        ip=request.client.host if request.client else None,
    )

    return SnippetResponse.model_validate(snippet)


# ────────----------------------------
# Stats Endpoints
# ────────----------------------------
@router.post(
    "/{snippet_id}/copy",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Record copy event",
)
async def record_copy(
    snippet_id: UUID,
    user_id: UUID | None = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> None:
    """Record that snippet was copied."""
    result = await session.execute(
        select(Snippet).where(Snippet.id == snippet_id, Snippet.is_deleted == False)
    )
    snippet = result.scalar_one_or_none()

    if not snippet:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Snippet not found",
        )

    snippet.copy_count += 1
    await session.commit()


@router.post(
    "/{snippet_id}/like",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Like snippet",
)
async def like_snippet(
    snippet_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> None:
    """Like a snippet."""
    result = await session.execute(
        select(Snippet).where(Snippet.id == snippet_id, Snippet.is_deleted == False)
    )
    snippet = result.scalar_one_or_none()

    if not snippet:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Snippet not found",
        )

    # TODO: Check if already liked, implement unlike
    snippet.like_count += 1
    await session.commit()