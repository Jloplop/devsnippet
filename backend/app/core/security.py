"""Security utilities: JWT, password hashing, token management."""

from datetime import UTC, datetime, timedelta
from typing import Annotated, Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel

from app.core.config import get_settings


# ──────────────────────────────────────────────
# Password Hashing
# ──────────────────────────────────────────────
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Hash a password."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash."""
    return pwd_context.verify(plain_password, hashed_password)


# ──────────────────────────────────────────────
# JWT Token Models
# ──────────────────────────────────────────────
class TokenPayload(BaseModel):
    """JWT token payload."""

    sub: str  # user ID
    type: str  # "access" | "refresh"
    exp: int
    iat: int
    jti: str  # JWT ID for revocation
    scopes: list[str] = []


class TokenPair(BaseModel):
    """Access and refresh token pair."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds


# ──────────────────────────────────────────────
# Token Creation / Validation
# ──────────────────────────────────────────────
def create_token(
    subject: str,
    token_type: Literal["access", "refresh"],
    expires_delta: timedelta,
    scopes: list[str] | None = None,
    extra_claims: dict | None = None,
) -> str:
    """Create a JWT token."""
    settings = get_settings()
    now = datetime.now(UTC)
    expire = now + expires_delta
    jti = __import__("uuid").uuid4().hex

    claims = {
        "sub": subject,
        "type": token_type,
        "exp": int(expire.timestamp()),
        "iat": int(now.timestamp()),
        "jti": jti,
        "iss": settings.JWT_ISSUER,
        "aud": settings.JWT_AUDIENCE,
        "scopes": scopes or [],
    }

    if extra_claims:
        claims.update(extra_claims)

    return jwt.encode(claims, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def create_access_token(
    subject: str,
    scopes: list[str] | None = None,
    expires_delta: timedelta | None = None,
) -> str:
    """Create an access token."""
    settings = get_settings()
    delta = expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    return create_token(subject, "access", delta, scopes)


def create_refresh_token(
    subject: str,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a refresh token."""
    settings = get_settings()
    delta = expires_delta or timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    return create_token(subject, "refresh", delta)


def create_token_pair(
    subject: str,
    scopes: list[str] | None = None,
) -> TokenPair:
    """Create access and refresh token pair."""
    settings = get_settings()
    access_token = create_access_token(subject, scopes)
    refresh_token = create_refresh_token(subject)

    return TokenPair(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


def decode_token(token: str) -> TokenPayload:
    """Decode and validate a JWT token."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
            issuer=settings.JWT_ISSUER,
            audience=settings.JWT_AUDIENCE,
        )
        return TokenPayload(**payload)
    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {str(e)}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from e


# ──────────────────────────────────────────────
# FastAPI Dependencies
# ──────────────────────────────────────────────
security = HTTPBearer(auto_error=False)


async def get_current_user_id(
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(security)],
) -> str:
    """Extract user ID from JWT token."""
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_token(credentials.credentials)

    if payload.type != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return payload.sub


async def get_current_user_scopes(
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(security)],
) -> list[str]:
    """Extract scopes from JWT token."""
    if not credentials:
        return []

    payload = decode_token(credentials.credentials)
    return payload.scopes


# ──────────────────────────────────────────────
# Permission Helpers
# ──────────────────────────────────────────────
def require_scopes(*required_scopes: str):
    """Dependency factory for scope-based authorization."""

    async def check_scopes(
        scopes: Annotated[list[str], Depends(get_current_user_scopes)],
    ) -> list[str]:
        missing = set(required_scopes) - set(scopes)
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required scopes: {', '.join(missing)}",
            )
        return scopes

    return check_scopes


# ──────────────────────────────────────────────
# API Key Support (for programmatic access)
# ──────────────────────────────────────────────
class APIKey(BaseModel):
    """API Key model."""

    key: str
    name: str
    scopes: list[str]
    expires_at: datetime | None = None
    created_at: datetime
    last_used_at: datetime | None = None


def generate_api_key() -> str:
    """Generate a new API key."""
    import secrets
    return f"ds_{secrets.token_urlsafe(32)}"


def hash_api_key(key: str) -> str:
    """Hash an API key for storage."""
    return hash_password(key)


def verify_api_key(plain_key: str, hashed_key: str) -> bool:
    """Verify an API key against its hash."""
    return verify_password(plain_key, hashed_key)