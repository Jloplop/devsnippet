"""Pydantic schemas package."""

from app.schemas.user import (
    UserCreate,
    UserUpdate,
    UserResponse,
    UserPublic,
    UserPreferences,
)
from app.schemas.snippet import (
    SnippetCreate,
    SnippetUpdate,
    SnippetResponse,
    SnippetListItem,
    SnippetVersionResponse,
    SnippetSearchParams,
    SnippetSearchResult,
)
from app.schemas.tag import TagCreate, TagUpdate, TagResponse
from app.schemas.collection import (
    CollectionCreate,
    CollectionUpdate,
    CollectionResponse,
    CollectionTreeItem,
)
from app.schemas.auth import (
    TokenRequest,
    TokenResponse,
    RefreshTokenRequest,
    RegisterRequest,
    LoginRequest,
    ForgotPasswordRequest,
    ResetPasswordRequest,
)
from app.schemas.collaboration import (
    CollaborationInviteCreate,
    CollaborationInviteResponse,
    CommentCreate,
    CommentUpdate,
    CommentResponse,
)
from app.schemas.common import (
    PaginatedResponse,
    ErrorResponse,
    SuccessResponse,
    HealthCheckResponse,
)

__all__ = [
    # User
    "UserCreate",
    "UserUpdate",
    "UserResponse",
    "UserPublic",
    "UserPreferences",
    # Snippet
    "SnippetCreate",
    "SnippetUpdate",
    "SnippetResponse",
    "SnippetListItem",
    "SnippetVersionResponse",
    "SnippetSearchParams",
    "SnippetSearchResult",
    # Tag
    "TagCreate",
    "TagUpdate",
    "TagResponse",
    # Collection
    "CollectionCreate",
    "CollectionUpdate",
    "CollectionResponse",
    "CollectionTreeItem",
    # Auth
    "TokenRequest",
    "TokenResponse",
    "RefreshTokenRequest",
    "RegisterRequest",
    "LoginRequest",
    "ForgotPasswordRequest",
    "ResetPasswordRequest",
    # Collaboration
    "CollaborationInviteCreate",
    "CollaborationInviteResponse",
    "CommentCreate",
    "CommentUpdate",
    "CommentResponse",
    # Common
    "PaginatedResponse",
    "ErrorResponse",
    "SuccessResponse",
    "HealthCheckResponse",
]