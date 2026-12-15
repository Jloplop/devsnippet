"""Create superuser script."""

import argparse
import asyncio
import sys
from uuid import uuid4

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import db
from app.core.security import hash_password
from app.models.user import User, UserRole, UserStatus


async def create_superuser(
    email: str,
    username: str,
    password: str,
    full_name: str | None = None,
) -> User:
    """Create a superuser."""
    settings = get_settings()
    db.initialize()

    async with db.session() as session:
        # Check if user exists
        result = await session.execute(
            select(User).where(
                (User.email == email) | (User.username == username)
            )
        )
        existing = result.scalar_one_or_none()

        if existing:
            print(f"User with email '{email}' or username '{username}' already exists")
            return existing

        # Create superuser
        user = User(
            id=uuid4(),
            email=email,
            username=username,
            hashed_password=hash_password(password),
            full_name=full_name,
            role=UserRole.ADMIN,
            status=UserStatus.ACTIVE,
            is_verified=True,
            is_active=True,
            is_superuser=True,
        )

        session.add(user)
        await session.commit()
        await session.refresh(user)

        print(f"Superuser created successfully!")
        print(f"  ID: {user.id}")
        print(f"  Email: {user.email}")
        print(f"  Username: {user.username}")
        print(f"  Role: {user.role.value}")

        return user


def main():
    parser = argparse.ArgumentParser(description="Create a superuser")
    parser.add_argument("--email", required=True, help="User email")
    parser.add_argument("--username", required=True, help="Username")
    parser.add_argument("--password", required=True, help="Password")
    parser.add_argument("--full-name", help="Full name (optional)")

    args = parser.parse_args()

    try:
        asyncio.run(create_superuser(
            email=args.email,
            username=args.username,
            password=args.password,
            full_name=args.full_name,
        ))
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()