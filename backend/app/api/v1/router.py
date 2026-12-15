"""API v1 router."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    auth,
    users,
    snippets,
    tags,
    collections,
    search,
    collaboration,
    health,
)

api_router = APIRouter()

# Health & System
api_router.include_router(health.router, tags=["Health"])

# Authentication
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])

# Users
api_router.include_router(users.router, prefix="/users", tags=["Users"])

# Snippets
api_router.include_router(snippets.router, prefix="/snippets", tags=["Snippets"])

# Tags
api_router.include_router(tags.router, prefix="/tags", tags=["Tags"])

# Collections
api_router.include_router(collections.router, prefix="/collections", tags=["Collections"])

# Search
api_router.include_router(search.router, prefix="/search", tags=["Search"])

# Collaboration
api_router.include_router(collaboration.router, prefix="/collaboration", tags=["Collaboration"])