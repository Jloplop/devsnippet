"""Authentication endpoints."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.logging import get_logger, log_audit
from app.core.security import (
    create_access_token,
    create_refresh_token,
    create_token_pair,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.user import User, UserStatus
from app.schemas.auth import (
    AuthResponse,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    VerifyEmailRequest,
)
from app.schemas.common import ErrorResponse, MessageResponse

router = APIRouter()
logger = get_logger(__name__)
security = HTTPBearer(auto_error=False)

# In-memory token blacklist (use Redis in production)
_token_blacklist: set[str] = set()


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register new user",
    responses={
        400: {"model": ErrorResponse, "description": "Validation error"},
        409: {"model": ErrorResponse, "description": "User already exists"},
    },
)
async def register(
    request: Request,
    data: RegisterRequest,
    session: AsyncSession = Depends(get_db),
) -> AuthResponse:
    """Register a new user."""
    settings = get_settings()

    # Check if user exists
    existing = await session.execute(
        select(User).where(
            (User.email == data.email) | (User.username == data.username)
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email or username already registered",
        )

    # Create user
    user = User(
        email=data.email,
        username=data.username,
        hashed_password=hash_password(data.password),
        full_name=data.full_name,
        status=UserStatus.PENDING_VERIFICATION,
    )

    session.add(user)
    await session.commit()
    await session.refresh(user)

    # TODO: Send verification email

    logger.info("user_registered", user_id=str(user.id), email=user.email)

    # Create tokens
    tokens = create_token_pair(str(user.id))

    return AuthResponse(
        message="Registration successful. Please verify your email.",
        data={
            "user": {
                "id": str(user.id),
                "email": user.email,
                "username": user.username,
                "full_name": user.full_name,
            },
            "tokens": tokens.model_dump(),
        },
    )


@router.post(
    "/login",
    response_model=AuthResponse,
    summary="Login user",
    responses={
        401: {"model": ErrorResponse, "description": "Invalid credentials"},
        403: {"model": ErrorResponse, "description": "Account locked or inactive"},
    },
)
async def login(
    request: Request,
    response: Response,
    data: LoginRequest,
    session: AsyncSession = Depends(get_db),
) -> AuthResponse:
    """Authenticate user and return tokens."""
    settings = get_settings()

    # Find user
    result = await session.execute(select(User).where(User.email == data.email))
    user = result.scalar_one_or_none()

    if not user or not verify_password(data.password, user.hashed_password):
        # Increment failed attempts
        if user:
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= 5:
                user.locked_until = datetime.now(UTC) + timedelta(minutes=15)
            await session.commit()

        log_audit(
            action="login_failed",
            resource_type="user",
            resource_id=str(user.id) if user else "unknown",
            user_id=str(user.id) if user else "unknown",
            success=False,
            ip=request.client.host if request.client else None,
        )

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    # Check account status
    if not user.can_login():
        log_audit(
            action="login_blocked",
            resource_type="user",
            resource_id=str(user.id),
            user_id=str(user.id),
            success=False,
            ip=request.client.host if request.client else None,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is locked, inactive, or pending verification",
        )

    # Reset failed attempts
    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = datetime.now(UTC)
    await session.commit()

    # Create tokens
    tokens = create_token_pair(str(user.id))

    # Set refresh token as HttpOnly cookie
    response.set_cookie(
        key="refresh_token",
        value=tokens.refresh_token,
        httponly=True,
        secure=settings.ENVIRONMENT == "production",
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
    )

    log_audit(
        action="login_success",
        resource_type="user",
        resource_id=str(user.id),
        user_id=str(user.id),
        success=True,
        ip=request.client.host if request.client else None,
    )

    logger.info("user_logged_in", user_id=str(user.id))

    return AuthResponse(
        message="Login successful",
        data={
            "user": {
                "id": str(user.id),
                "email": user.email,
                "username": user.username,
                "full_name": user.full_name,
                "role": user.role.value,
                "is_verified": user.is_verified,
            },
            "tokens": tokens.model_dump(),
        },
    )


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Refresh access token",
    responses={401: {"model": ErrorResponse, "description": "Invalid refresh token"}},
)
async def refresh_token(
    request: Request,
    response: Response,
    data: RefreshTokenRequest | None = None,
    session: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Refresh access token using refresh token."""
    settings = get_settings()

    # Get refresh token from cookie or body
    refresh_token = data.refresh_token if data else request.cookies.get("refresh_token")

    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token required",
        )

    # Check blacklist
    if refresh_token in _token_blacklist:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token revoked",
        )

    try:
        payload = decode_token(refresh_token)
    except HTTPException:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )

    if payload.type != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
        )

    # Verify user still exists and is active
    result = await session.execute(select(User).where(User.id == payload.sub))
    user = result.scalar_one_or_none()

    if not user or not user.can_login():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )

    # Create new token pair
    tokens = create_token_pair(str(user.id))

    # Set new refresh token cookie
    response.set_cookie(
        key="refresh_token",
        value=tokens.refresh_token,
        httponly=True,
        secure=settings.ENVIRONMENT == "production",
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
    )

    # Blacklist old refresh token
    _token_blacklist.add(refresh_token)

    return tokens


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Logout user",
)
async def logout(
    request: Request,
    response: Response,
    data: RefreshTokenRequest | None = None,
) -> MessageResponse:
    """Logout user and revoke refresh token."""
    settings = get_settings()

    # Get refresh token from cookie or body
    refresh_token = data.refresh_token if data else request.cookies.get("refresh_token")

    if refresh_token:
        _token_blacklist.add(refresh_token)

    # Clear cookie
    response.delete_cookie(
        key="refresh_token",
        httponly=True,
        secure=settings.ENVIRONMENT == "production",
        samesite="lax",
    )

    return MessageResponse(message="Logged out successfully")


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    summary="Request password reset",
)
async def forgot_password(
    data: ForgotPasswordRequest,
    session: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Request password reset email."""
    result = await session.execute(select(User).where(User.email == data.email))
    user = result.scalar_one_or_none()

    # Always return success to prevent email enumeration
    if user:
        # TODO: Generate reset token, send email
        logger.info("password_reset_requested", user_id=str(user.id))

    return MessageResponse(
        message="If the email exists, a password reset link has been sent"
    )


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    summary="Reset password",
    responses={400: {"model": ErrorResponse, "description": "Invalid or expired token"}},
)
async def reset_password(
    data: ResetPasswordRequest,
    session: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Reset password with token."""
    try:
        payload = decode_token(data.token)
    except HTTPException:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset token",
        )

    if payload.type != "access" or "password_reset" not in payload.scopes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid token type",
        )

    result = await session.execute(select(User).where(User.id == payload.sub))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User not found",
        )

    user.hashed_password = hash_password(data.password)
    user.password_changed_at = datetime.now(UTC)
    await session.commit()

    log_audit(
        action="password_reset",
        resource_type="user",
        resource_id=str(user.id),
        user_id=str(user.id),
        success=True,
    )

    return MessageResponse(message="Password has been reset successfully")


@router.post(
    "/verify-email",
    response_model=MessageResponse,
    summary="Verify email address",
    responses={400: {"model": ErrorResponse, "description": "Invalid or expired token"}},
)
async def verify_email(
    data: VerifyEmailRequest,
    session: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Verify user's email address."""
    try:
        payload = decode_token(data.token)
    except HTTPException:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification token",
        )

    if payload.type != "access" or "email_verification" not in payload.scopes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid token type",
        )

    result = await session.execute(select(User).where(User.id == payload.sub))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User not found",
        )

    user.is_verified = True
    user.email_verified_at = datetime.now(UTC)
    user.status = UserStatus.ACTIVE
    await session.commit()

    log_audit(
        action="email_verified",
        resource_type="user",
        resource_id=str(user.id),
        user_id=str(user.id),
        success=True,
    )

    return MessageResponse(message="Email verified successfully")


@router.get(
    "/me",
    response_model=AuthResponse,
    summary="Get current user",
)
async def get_current_user(
    request: Request,
    session: AsyncSession = Depends(get_db),
) -> AuthResponse:
    """Get current authenticated user."""
    # Token is validated by dependency
    from app.core.security import get_current_user_id

    user_id = await get_current_user_id(request.headers.get("Authorization", "").replace("Bearer ", ""))

    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    return AuthResponse(
        message="Current user",
        data={
            "id": str(user.id),
            "email": user.email,
            "username": user.username,
            "full_name": user.full_name,
            "role": user.role.value,
            "is_verified": user.is_verified,
            "preferences": user.preferences,
        },
    )