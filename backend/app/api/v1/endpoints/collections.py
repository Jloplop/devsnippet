"""Collection endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.logging import get_logger
from app.core.security import get_current_user_id
from app.models.collection import Collection, CollectionSnippet, CollectionVisibility
from app.models.snippet import Snippet
from app.schemas.collection import (
    CollectionCreate,
    CollectionResponse,
    CollectionTreeItem,
    CollectionUpdate,
    CollectionWithSnippets,
)
from app.schemas.common import PaginatedResponse

router = APIRouter()
logger = get_logger(__name__)


# ────────----------------------------
# Helpers
# ────────----------------------------
async def get_collection_or_404(
    session: AsyncSession,
    collection_id: UUID,
    user_id: UUID,
    check_ownership: bool = False,
) -> Collection:
    """Get collection by ID with access control."""
    result = await session.execute(
        select(Collection).where(Collection.id == collection_id)
    )
    collection = result.scalar_one_or_none()

    if not collection or collection.deleted_at:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Collection not found",
        )

    if collection.visibility == CollectionVisibility.PRIVATE and collection.owner_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Collection not found",
        )

    if check_ownership and collection.owner_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not the owner of this collection",
        )

    return collection


def build_collection_tree(collections: list[Collection]) -> list[CollectionTreeItem]:
    """Build tree structure from flat collection list."""
    collection_map = {c.id: CollectionTreeItem.model_validate(c) for c in collections}
    roots = []

    for collection in collections:
        item = collection_map[collection.id]
        if collection.parent_id and collection.parent_id in collection_map:
            parent = collection_map[collection.parent_id]
            parent.children.append(item)
        else:
            roots.append(item)

    return roots


# ────────----------------------------
# CRUD Endpoints
# ────────----------------------------
@router.post(
    "",
    response_model=CollectionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create collection",
)
async def create_collection(
    data: CollectionCreate,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> CollectionResponse:
    """Create a new collection."""
    # Verify parent exists and belongs to user
    if data.parent_id:
        parent = await get_collection_or_404(session, data.parent_id, user_id, check_ownership=True)
        if parent.owner_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Parent collection not owned by user",
            )

    collection = Collection(
        owner_id=user_id,
        parent_id=data.parent_id,
        name=data.name,
        slug=data.slug or data.name.lower().replace(" ", "-"),
        description=data.description,
        icon=data.icon,
        color=data.color,
        visibility=data.visibility,
    )

    session.add(collection)
    await session.flush()

    # Add snippets
    if data.snippet_ids:
        for idx, snippet_id in enumerate(data.snippet_ids):
            result = await session.execute(
                select(Snippet).where(Snippet.id == snippet_id)
            )
            snippet = result.scalar_one_or_none()
            if snippet and (snippet.owner_id == user_id or snippet.visibility != CollectionVisibility.PRIVATE):
                cs = CollectionSnippet(
                    collection_id=collection.id,
                    snippet_id=snippet.id,
                    position=idx,
                )
                session.add(cs)
                collection.snippet_count += 1

    await session.commit()
    await session.refresh(collection)

    return CollectionResponse.model_validate(collection)


@router.get(
    "",
    response_model=PaginatedResponse[CollectionResponse],
    summary="List collections",
)
async def list_collections(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    parent_id: UUID | None = Query(None),
    include_children: bool = Query(False),
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[CollectionResponse]:
    """List user's collections."""
    query = select(Collection).where(
        Collection.owner_id == user_id,
        Collection.deleted_at.is_(None),
    )

    if parent_id:
        query = query.where(Collection.parent_id == parent_id)
    elif not include_children:
        query = query.where(Collection.parent_id.is_(None))

    query = query.order_by(Collection.is_pinned.desc(), Collection.name)

    total = await session.scalar(select(func.count()).select_from(query.subquery()))

    offset = (page - 1) * page_size
    result = await session.execute(query.offset(offset).limit(page_size))
    collections = result.scalars().all()

    return PaginatedResponse(
        items=[CollectionResponse.model_validate(c) for c in collections],
        total=total or 0,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size if total else 0,
        has_next=page * page_size < (total or 0),
        has_prev=page > 1,
    )


@router.get(
    "/tree",
    response_model=list[CollectionTreeItem],
    summary="Get collection tree",
)
async def get_collection_tree(
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> list[CollectionTreeItem]:
    """Get full collection hierarchy as tree."""
    result = await session.execute(
        select(Collection).where(
            Collection.owner_id == user_id,
            Collection.deleted_at.is_(None),
        ).order_by(Collection.name)
    )
    collections = result.scalars().all()

    return build_collection_tree(collections)


@router.get(
    "/{collection_id}",
    response_model=CollectionWithSnippets,
    summary="Get collection with snippets",
)
async def get_collection(
    collection_id: UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> CollectionWithSnippets:
    """Get collection with its snippets."""
    collection = await get_collection_or_404(session, collection_id, user_id)

    # Get snippets in collection
    from sqlalchemy import or_
    from app.models.snippet import SnippetVisibility

    query = (
        select(CollectionSnippet, Snippet)
        .join(Snippet, CollectionSnippet.snippet_id == Snippet.id)
        .where(
            CollectionSnippet.collection_id == collection_id,
            Snippet.is_deleted == False,
            or_(
                Snippet.visibility == SnippetVisibility.PUBLIC,
                Snippet.owner_id == user_id,
            ),
        )
        .order_by(CollectionSnippet.position)
    )

    total = await session.scalar(select(func.count()).select_from(query.subquery()))

    offset = (page - 1) * page_size
    result = await session.execute(query.offset(offset).limit(page_size))
    rows = result.all()

    snippets = []
    for cs, snippet in rows:
        snippets.append({
            "snippet": {
                "id": str(snippet.id),
                "title": snippet.title,
                "slug": snippet.slug,
                "description": snippet.description,
                "language": snippet.language.value,
                "visibility": snippet.visibility.value,
                "view_count": snippet.view_count,
                "copy_count": snippet.copy_count,
                "fork_count": snippet.fork_count,
                "like_count": snippet.like_count,
                "updated_at": snippet.updated_at.isoformat(),
                "owner": {
                    "id": str(snippet.owner.id),
                    "username": snippet.owner.username,
                    "full_name": snippet.owner.full_name,
                    "avatar_url": snippet.owner.avatar_url,
                } if snippet.owner else None,
            },
            "position": cs.position,
            "note": cs.note,
            "added_at": cs.added_at.isoformat(),
        })

    response = CollectionWithSnippets.model_validate(collection)
    response.snippets = snippets

    return response


@router.patch(
    "/{collection_id}",
    response_model=CollectionResponse,
    summary="Update collection",
)
async def update_collection(
    collection_id: UUID,
    data: CollectionUpdate,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> CollectionResponse:
    """Update a collection."""
    collection = await get_collection_or_404(session, collection_id, user_id, check_ownership=True)

    update_data = data.model_dump(exclude_unset=True)

    # Verify parent if changing
    if "parent_id" in update_data and update_data["parent_id"]:
        new_parent_id = update_data["parent_id"]
        if new_parent_id == collection_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot set collection as its own parent",
            )
        parent = await get_collection_or_404(session, new_parent_id, user_id, check_ownership=True)
        if parent.owner_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Parent collection not owned by user",
            )
        # Check for circular reference
        current = parent
        while current.parent_id:
            if current.parent_id == collection_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Circular reference detected",
                )
            result = await session.execute(
                select(Collection).where(Collection.id == current.parent_id)
            )
            current = result.scalar_one()

    for field, value in update_data.items():
        setattr(collection, field, value)

    await session.commit()
    await session.refresh(collection)

    return CollectionResponse.model_validate(collection)


@router.delete(
    "/{collection_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete collection",
)
async def delete_collection(
    collection_id: UUID,
    recursive: bool = Query(False, description="Delete child collections too"),
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> None:
    """Soft delete a collection."""
    collection = await get_collection_or_404(session, collection_id, user_id, check_ownership=True)

    if recursive:
        # Delete children recursively
        async def delete_children(parent_id: UUID):
            result = await session.execute(
                select(Collection).where(Collection.parent_id == parent_id)
            )
            children = result.scalars().all()
            for child in children:
                await delete_children(child.id)
                child.deleted_at = func.now()
                child.is_deleted = True

        await delete_children(collection_id)

    collection.deleted_at = func.now()
    await session.commit()


@router.post(
    "/{collection_id}/snippets",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Add snippets to collection",
)
async def add_snippets_to_collection(
    collection_id: UUID,
    snippet_ids: list[UUID],
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> None:
    """Add snippets to a collection."""
    collection = await get_collection_or_404(session, collection_id, user_id, check_ownership=True)

    # Get max position
    result = await session.execute(
        select(func.max(CollectionSnippet.position)).where(
            CollectionSnippet.collection_id == collection_id
        )
    )
    max_pos = result.scalar() or -1

    for idx, snippet_id in enumerate(snippet_ids):
        result = await session.execute(
            select(Snippet).where(Snippet.id == snippet_id)
        )
        snippet = result.scalar_one_or_none()

        if not snippet or snippet.is_deleted:
            continue

        if snippet.visibility == CollectionVisibility.PRIVATE and snippet.owner_id != user_id:
            continue

        # Check if already in collection
        existing = await session.execute(
            select(CollectionSnippet).where(
                CollectionSnippet.collection_id == collection_id,
                CollectionSnippet.snippet_id == snippet_id,
            )
        )
        if existing.scalar_one_or_none():
            continue

        cs = CollectionSnippet(
            collection_id=collection_id,
            snippet_id=snippet_id,
            position=max_pos + idx + 1,
        )
        session.add(cs)
        collection.snippet_count += 1

    await session.commit()


@router.delete(
    "/{collection_id}/snippets/{snippet_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove snippet from collection",
)
async def remove_snippet_from_collection(
    collection_id: UUID,
    snippet_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> None:
    """Remove a snippet from a collection."""
    collection = await get_collection_or_404(session, collection_id, user_id, check_ownership=True)

    result = await session.execute(
        delete(CollectionSnippet).where(
            CollectionSnippet.collection_id == collection_id,
            CollectionSnippet.snippet_id == snippet_id,
        )
    )

    if result.rowcount > 0:
        collection.snippet_count = max(0, collection.snippet_count - 1)
        await session.commit()


@router.patch(
    "/{collection_id}/reorder",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Reorder collection items",
)
async def reorder_collection(
    collection_id: UUID,
    items: list[dict],  # [{"snippet_id": uuid, "position": int}]
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> None:
    """Reorder snippets in a collection."""
    collection = await get_collection_or_404(session, collection_id, user_id, check_ownership=True)

    for item in items:
        snippet_id = item.get("snippet_id")
        position = item.get("position", 0)

        result = await session.execute(
            select(CollectionSnippet).where(
                CollectionSnippet.collection_id == collection_id,
                CollectionSnippet.snippet_id == snippet_id,
            )
        )
        cs = result.scalar_one_or_none()
        if cs:
            cs.position = position

    await session.commit()