"""Search endpoints with semantic search support."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func, text, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.database import get_db
from app.core.logging import get_logger
from app.core.security import get_current_user_id
from app.models.snippet import Snippet, SnippetVisibility, SnippetLanguage
from app.models.tag import Tag
from app.models.collection import Collection, CollectionSnippet
from app.schemas.snippet import (
    SnippetSearchParams,
    SnippetSearchResult,
    SnippetListItem,
)
from app.schemas.common import PaginatedResponse

router = APIRouter()
logger = get_logger(__name__)


# ────────----------------------------
# Embedding Service (placeholder - implement with sentence-transformers)
# ────────----------------------------
async def get_embedding(text: str) -> list[float]:
    """Generate embedding for text. Replace with actual implementation."""
    # TODO: Implement with sentence-transformers or OpenAI/Ollama
    # For now, return dummy embedding
    import hashlib
    hash_val = hashlib.md5(text.encode()).hexdigest()
    # Convert to pseudo-embedding (384 dims for MiniLM)
    embedding = []
    for i in range(0, len(hash_val), 2):
        val = int(hash_val[i:i+2], 16) / 255.0
        embedding.append(val)
    # Pad to 384
    while len(embedding) < 384:
        embedding.extend(embedding[:384 - len(embedding)])
    return embedding[:384]


async def semantic_search(
    session: AsyncSession,
    query_embedding: list[float],
    user_id: UUID | None,
    limit: int = 50,
    min_score: float = 0.3,
) -> list[tuple[Snippet, float]]:
    """Perform semantic search using pgvector."""
    # Build base query with visibility filter
    from sqlalchemy import or_

    visibility_filter = or_(
        Snippet.visibility == SnippetVisibility.PUBLIC,
        Snippet.visibility == SnippetVisibility.UNLISTED,
    )
    if user_id:
        visibility_filter = or_(visibility_filter, Snippet.owner_id == user_id)

    # Use pgvector cosine similarity
    # Requires: CREATE EXTENSION vector; ALTER TABLE snippets ADD COLUMN embedding vector(384);
    sql = text("""
        SELECT s.*, 1 - (s.embedding <=> :embedding) as similarity
        FROM snippets s
        WHERE s.is_deleted = false
        AND s.embedding IS NOT NULL
        AND (:visibility_filter)
        AND 1 - (s.embedding <=> :embedding) > :min_score
        ORDER BY similarity DESC
        LIMIT :limit
    """)

    result = await session.execute(
        sql,
        {
            "embedding": query_embedding,
            "visibility_filter": visibility_filter,
            "min_score": min_score,
            "limit": limit,
        }
    )

    snippets_with_scores = []
    for row in result:
        snippet = Snippet(**row._mapping)
        snippets_with_scores.append((snippet, row.similarity))

    return snippets_with_scores


# ────────----------------------------
# Search Endpoints
# ────────----------------------------
@router.post(
    "",
    response_model=PaginatedResponse[SnippetSearchResult],
    summary="Search snippets",
)
async def search_snippets(
    params: SnippetSearchParams,
    user_id: UUID | None = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[SnippetSearchResult]:
    """Search snippets with full-text and optional semantic search."""
    settings = get_settings()

    # If semantic search enabled and query provided
    semantic_results = []
    if params.semantic and params.q and settings.FEATURE_SEMANTIC_SEARCH:
        try:
            query_embedding = await get_embedding(params.q)
            semantic_results = await semantic_search(
                session,
                query_embedding,
                user_id,
                limit=params.page_size * 3,  # Get more for merging
                min_score=settings.SEARCH_MIN_SCORE,
            )
        except Exception as e:
            logger.warning("semantic_search_failed", error=str(e))

    # Build full-text search query
    from app.models.snippet import Snippet

    query = select(Snippet).options(
        selectinload(Snippet.owner),
        selectinload(Snippet.tags),
    ).where(Snippet.is_deleted == False)

    # Visibility filter
    if user_id:
        query = query.where(
            or_(
                Snippet.visibility == SnippetVisibility.PUBLIC,
                Snippet.visibility == SnippetVisibility.UNLISTED,
                Snippet.owner_id == user_id,
            )
        )
    else:
        query = query.where(Snippet.visibility == SnippetVisibility.PUBLIC)

    # Filters
    if params.tags:
        for tag_slug in params.tags:
            query = query.where(Snippet.tags.any(Tag.slug == tag_slug))

    if params.language:
        query = query.where(Snippet.language == params.language)

    if params.visibility:
        query = query.where(Snippet.visibility == params.visibility)

    if params.owner_id:
        query = query.where(Snippet.owner_id == params.owner_id)

    if params.collection_id:
        query = query.join(CollectionSnippet).where(
            CollectionSnippet.collection_id == params.collection_id
        )

    if params.is_pinned is not None:
        query = query.where(Snippet.is_pinned == params.is_pinned)

    if params.q:
        # Full-text search
        query = query.where(
            or_(
                Snippet.title.ilike(f"%{params.q}%"),
                Snippet.description.ilike(f"%{params.q}%"),
                Snippet.code.ilike(f"%{params.q}%"),
            )
        )

    # Sorting
    sort_column = getattr(Snippet, params.sort_by, Snippet.updated_at)
    if params.sort_order == "desc":
        query = query.order_by(sort_column.desc())
    else:
        query = query.order_by(sort_column.asc())

    # Execute full-text search
    total = await session.scalar(select(func.count()).select_from(query.subquery()))

    offset = (params.page - 1) * params.page_size
    result = await session.execute(query.offset(offset).limit(params.page_size))
    ft_snippets = result.scalars().all()

    # Merge results (semantic first, then full-text, deduplicate)
    seen_ids = set()
    merged_results = []

    # Add semantic results first
    for snippet, score in semantic_results:
        if snippet.id not in seen_ids:
            seen_ids.add(snippet.id)
            merged_results.append(SnippetSearchResult(
                snippet=SnippetListItem.model_validate(snippet),
                score=score,
                highlights={},
                matched_tags=[],
            ))

    # Add full-text results
    for snippet in ft_snippets:
        if snippet.id not in seen_ids:
            seen_ids.add(snippet.id)
            merged_results.append(SnippetSearchResult(
                snippet=SnippetListItem.model_validate(snippet),
                score=1.0,  # Full-text gets max score
                highlights={},  # TODO: implement highlighting
                matched_tags=[],
            ))

    # Paginate merged results
    start = (params.page - 1) * params.page_size
    end = start + params.page_size
    paginated = merged_results[start:end]

    return PaginatedResponse(
        items=paginated,
        total=len(merged_results),
        page=params.page,
        page_size=params.page_size,
        total_pages=(len(merged_results) + params.page_size - 1) // params.page_size,
        has_next=end < len(merged_results),
        has_prev=params.page > 1,
    )


@router.get(
    "/suggestions",
    response_model=list[str],
    summary="Get search suggestions",
)
async def get_search_suggestions(
    q: str = Query(..., min_length=2),
    limit: int = Query(10, ge=1, le=20),
    user_id: UUID | None = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> list[str]:
    """Get search suggestions based on snippet titles and tags."""
    from app.models.snippet import SnippetVisibility
    from sqlalchemy import or_

    suggestions = set()

    # Title suggestions
    query = select(Snippet.title).where(
        Snippet.is_deleted == False,
        Snippet.title.ilike(f"%{q}%"),
    )
    if user_id:
        query = query.where(
            or_(
                Snippet.visibility == SnippetVisibility.PUBLIC,
                Snippet.owner_id == user_id,
            )
        )
    else:
        query = query.where(Snippet.visibility == SnippetVisibility.PUBLIC)

    result = await session.execute(query.limit(limit))
    for title in result.scalars().all():
        suggestions.add(title)

    # Tag suggestions
    tag_query = select(Tag.name).where(Tag.name.ilike(f"%{q}%")).limit(limit)
    result = await session.execute(tag_query)
    for name in result.scalars().all():
        suggestions.add(f"tag:{name}")

    return list(suggestions)[:limit]


@router.get(
    "/stats",
    summary="Get search statistics",
)
async def get_search_stats(
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> dict:
    """Get search-related statistics for the user."""
    from app.models.snippet import Snippet

    # Total snippets
    total = await session.scalar(
        select(func.count(Snippet.id)).where(
            Snippet.owner_id == user_id,
            Snippet.is_deleted == False,
        )
    )

    # By language
    lang_result = await session.execute(
        select(Snippet.language, func.count(Snippet.id))
        .where(Snippet.owner_id == user_id, Snippet.is_deleted == False)
        .group_by(Snippet.language)
    )
    by_language = {row[0].value: row[1] for row in lang_result.all()}

    # By visibility
    vis_result = await session.execute(
        select(Snippet.visibility, func.count(Snippet.id))
        .where(Snippet.owner_id == user_id, Snippet.is_deleted == False)
        .group_by(Snippet.visibility)
    )
    by_visibility = {row[0].value: row[1] for row in vis_result.all()}

    # Total views/copies/forks
    stats_result = await session.execute(
        select(
            func.sum(Snippet.view_count),
            func.sum(Snippet.copy_count),
            func.sum(Snippet.fork_count),
            func.sum(Snippet.like_count),
        ).where(Snippet.owner_id == user_id, Snippet.is_deleted == False)
    )
    views, copies, forks, likes = stats_result.one()

    return {
        "total_snippets": total or 0,
        "total_views": views or 0,
        "total_copies": copies or 0,
        "total_forks": forks or 0,
        "total_likes": likes or 0,
        "by_language": by_language,
        "by_visibility": by_visibility,
    }