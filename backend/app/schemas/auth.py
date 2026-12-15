"""Authentication schemas."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.schemas.common import SuccessResponse


# ────────----------------------------
# Constraints
# ────────----------------------------
PasswordStr = Annotated[str, StringConstraints(min_length=8, max_length=128)]
UsernameStr = Annotated[str, StringConstraints(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_-]+$")]


# ────────----------------------------
# Request Schemas
# ────────----------------------------
class RegisterRequest(BaseModel):
    """User registration request."""

    email: EmailStr
    username: UsernameStr
    password: PasswordStr
    full_name: Annotated[str, StringConstraints(min_length=1, max_length=100)] | None = None


class LoginRequest(BaseModel):
    """User login request."""

    email: EmailStr
    password: str
    remember_me: bool = False


class TokenRequest(BaseModel):
    """Token request (for refresh)."""

    refresh_token: str


class RefreshTokenRequest(BaseModel):
    """Refresh token request."""

    refresh_token: str


class ForgotPasswordRequest(BaseModel):
    """Forgot password request."""

    email: EmailStr


class ResetPasswordRequest(BaseModel):
    """Reset password request."""

    token: str
    password: PasswordStr


class VerifyEmailRequest(BaseModel):
    """Verify email request."""

    token: str


class ResendVerificationRequest(BaseModel):
    """Resend verification email request."""

    email: EmailStr


# ────────----------------------------
# Response Schemas
# ────────----------------------------
class TokenResponse(BaseModel):
    """Token pair response."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds


class AuthResponse(SuccessResponse):
    """Authentication response with user data."""

    data: dict | None = None


class MessageResponse(SuccessResponse):
    """Simple message response."""

    pass