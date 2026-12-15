"""Seed database with sample data."""

import asyncio
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import db
from app.core.security import hash_password
from app.models.collection import Collection, CollectionVisibility
from app.models.snippet import Snippet, SnippetLanguage, SnippetVisibility, SnippetVersion
from app.models.tag import Tag
from app.models.user import User, UserRole, UserStatus


SAMPLE_SNIPPETS = [
    {
        "title": "Async FastAPI Endpoint with Pydantic",
        "description": "Modern async endpoint with request/response validation",
        "language": SnippetLanguage.PYTHON,
        "code": '''from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.user import User
from app.core.security import get_current_user_id

router = APIRouter()


class UserCreate(BaseModel):
    email: EmailStr
    username: str
    full_name: str | None = None


class UserResponse(BaseModel):
    id: str
    email: str
    username: str
    full_name: str | None
    created_at: str

    class Config:
        from_attributes = True


@router.post("/users", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    data: UserCreate,
    db: AsyncSession = Depends(get_db),
    current_user_id: str = Depends(get_current_user_id),
):
    """Create a new user."""
    # Check if user exists
    existing = await db.execute(
        select(User).where(
            (User.email == data.email) | (User.username == data.username)
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email or username already registered"
        )

    user = User(
        email=data.email,
        username=data.username,
        full_name=data.full_name,
        hashed_password="hashed_password_here",  # In real app, hash it!
    )

    db.add(user)
    await db.commit()
    await db.refresh(user)

    return UserResponse(
        id=str(user.id),
        email=user.email,
        username=user.username,
        full_name=user.full_name,
        created_at=user.created_at.isoformat(),
    )''',
        "tags": ["fastapi", "async", "pydantic", "api"],
    },
    {
        "title": "React Custom Hook for Data Fetching",
        "description": "Reusable hook with TanStack Query for server state",
        "language": SnippetLanguage.TYPESCRIPT,
        "code": '''import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';

interface Snippet {
  id: string;
  title: string;
  code: string;
  language: string;
  updated_at: string;
}

interface SnippetListResponse {
  items: Snippet[];
  total: number;
  page: number;
  page_size: number;
}

export function useSnippets(params?: { page?: number; page_size?: number; q?: string }) {
  return useQuery({
    queryKey: ['snippets', params],
    queryFn: () => api.snippets.list(params).then(res => res.data),
    staleTime: 60 * 1000,
  });
}

export function useSnippet(id: string) {
  return useQuery({
    queryKey: ['snippet', id],
    queryFn: () => api.snippets.get(id).then(res => res.data),
    enabled: !!id,
  });
}

export function useCreateSnippet() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: Partial<Snippet>) => api.snippets.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['snippets'] });
    },
  });
}

export function useUpdateSnippet() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ id, data }: { id: string; data: Partial<Snippet> }) =>
      api.snippets.update(id, data),
    onSuccess: (_, { id }) => {
      queryClient.invalidateQueries({ queryKey: ['snippets'] });
      queryClient.invalidateQueries({ queryKey: ['snippet', id] });
    },
  });
}''',
        "tags": ["react", "tanstack-query", "hooks", "typescript"],
    },
    {
        "title": "PostgreSQL Upsert with ON CONFLICT",
        "description": "Efficient upsert pattern for PostgreSQL",
        "language": SnippetLanguage.SQL,
        "code": '''-- Insert or update user profile
INSERT INTO user_profiles (user_id, full_name, avatar_url, bio, updated_at)
VALUES ($1, $2, $3, $4, NOW())
ON CONFLICT (user_id) DO UPDATE SET
    full_name = EXCLUDED.full_name,
    avatar_url = EXCLUDED.avatar_url,
    bio = EXCLUDED.bio,
    updated_at = NOW()
WHERE user_profiles.updated_at < EXCLUDED.updated_at
RETURNING *;

-- Batch upsert with CTE
WITH new_data AS (
    SELECT * FROM jsonb_to_recordset($1) AS x(
        user_id uuid,
        full_name text,
        avatar_url text
    )
)
INSERT INTO user_profiles (user_id, full_name, avatar_url, updated_at)
SELECT user_id, full_name, avatar_url, NOW()
FROM new_data
ON CONFLICT (user_id) DO UPDATE SET
    full_name = EXCLUDED.full_name,
    avatar_url = EXCLUDED.avatar_url,
    updated_at = NOW();''',
        "tags": ["postgresql", "upsert", "sql", "database"],
    },
    {
        "title": "Docker Multi-stage Build for Python",
        "description": "Optimized Dockerfile with uv for fast builds",
        "language": SnippetLanguage.DOCKERFILE,
        "code": '''# syntax = docker/dockerfile:1.7

# Base stage
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \\
    PYTHONUNBUFFERED=1 \\
    PYTHONPATH=/app \\
    PIP_NO_CACHE_DIR=1 \\
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN apt-get update && apt-get install -y --no-install-recommends \\
    build-essential \\
    libpq-dev \\
    curl \\
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Dependencies stage
FROM base AS deps

COPY pyproject.toml uv.lock* ./
RUN uv sync --frozen --no-dev

# Development stage
FROM base AS development

COPY pyproject.toml uv.lock* ./
RUN uv sync --frozen --dev

COPY . .

EXPOSE 8000

CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

# Production stage
FROM base AS production

RUN groupadd -r appuser && useradd -r -g appuser appuser

COPY pyproject.toml uv.lock* ./
RUN uv sync --frozen --no-dev

COPY --chown=appuser:appuser . .

USER appuser

EXPOSE 8000

CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]''',
        "tags": ["docker", "python", "uv", "multi-stage", "production"],
    },
    {
        "title": "GitHub Actions CI Pipeline",
        "description": "Complete CI with lint, test, build, and deploy",
        "language": SnippetLanguage.YAML,
        "code": '''name: CI/CD

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main]
  release:
    types: [published]

env:
  REGISTRY: ghcr.io
  IMAGE_NAME: ${{ github.repository }}

jobs:
  lint:
    name: Lint & Type Check
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v3
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: uv sync --frozen --dev
      - run: uv run ruff check .
      - run: uv run ruff format --check .
      - run: uv run mypy app/

  test:
    name: Tests
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:16-alpine
        env:
          POSTGRES_DB: test
          POSTGRES_USER: test
          POSTGRES_PASSWORD: test
        ports: [5432:5432]
        options: --health-cmd "pg_isready" --health-interval 10s --health-timeout 5s --health-retries 5
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v3
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: uv sync --frozen --dev
      - run: uv run alembic upgrade head
        env:
          DATABASE_URL: postgresql+asyncpg://test:test@localhost:5432/test
      - run: uv run pytest --cov=app --cov-report=xml

  build:
    name: Build Docker Image
    needs: [lint, test]
    runs-on: ubuntu-latest
    if: github.event_name == 'push' || github.event_name == 'release'
    permissions:
      packages: write
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v3
      - uses: docker/login-action@v3
        with:
          registry: ${{ env.REGISTRY }}
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}
      - uses: docker/metadata-action@v5
        id: meta
        with:
          images: ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}
          tags: |
            type=ref,event=branch
            type=semver,pattern={{version}}
            type=sha
      - uses: docker/build-push-action@v5
        with:
          context: .
          push: true
          tags: ${{ steps.meta.outputs.tags }}
          labels: ${{ steps.meta.outputs.labels }}
          cache-from: type=gha
          cache-to: type=gha,mode=max''',
        "tags": ["github-actions", "ci", "cd", "docker", "python"],
    },
    {
        "title": "Tailwind CSS Custom Theme Config",
        "description": "Extended theme with CSS variables for dark mode",
        "language": SnippetLanguage.JAVASCRIPT,
        "code": '''import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: [
    "./src/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        border: "hsl(var(--border))",
        input: "hsl(var(--input))",
        ring: "hsl(var(--ring))",
        background: "hsl(var(--background))",
        foreground: "hsl(var(--foreground))",
        primary: {
          DEFAULT: "hsl(var(--primary))",
          foreground: "hsl(var(--primary-foreground))",
        },
        secondary: {
          DEFAULT: "hsl(var(--secondary))",
          foreground: "hsl(var(--secondary-foreground))",
        },
        destructive: {
          DEFAULT: "hsl(var(--destructive))",
          foreground: "hsl(var(--destructive-foreground))",
        },
        muted: {
          DEFAULT: "hsl(var(--muted))",
          foreground: "hsl(var(--muted-foreground))",
        },
        accent: {
          DEFAULT: "hsl(var(--accent))",
          foreground: "hsl(var(--accent-foreground))",
        },
        popover: {
          DEFAULT: "hsl(var(--popover))",
          foreground: "hsl(var(--popover-foreground))",
        },
        card: {
          DEFAULT: "hsl(var(--card))",
          foreground: "hsl(var(--card-foreground))",
        },
      },
      borderRadius: {
        lg: "var(--radius)",
        md: "calc(var(--radius) - 2px)",
        sm: "calc(var(--radius) - 4px)",
      },
      fontFamily: {
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "monospace"],
      },
      keyframes: {
        "accordion-down": {
          from: { height: "0" },
          to: { height: "var(--radix-accordion-content-height)" },
        },
        "accordion-up": {
          from: { height: "var(--radix-accordion-content-height)" },
          to: { height: "0" },
        },
        "fade-in": {
          from: { opacity: "0" },
          to: { opacity: "1" },
        },
        "slide-in-from-top": {
          from: { transform: "translateY(-100%)" },
          to: { transform: "translateY(0)" },
        },
      },
      animation: {
        "accordion-down": "accordion-down 0.2s ease-out",
        "accordion-up": "accordion-up 0.2s ease-out",
        "fade-in": "fade-in 0.2s ease-out",
        "slide-in-from-top": "slide-in-from-top 0.3s ease-out",
      },
    },
  },
  plugins: [require("tailwindcss-animate")],
};

export default config;''',
        "tags": ["tailwind", "css", "theme", "dark-mode", "config"],
    },
]


async def seed_data():
    """Seed database with sample data."""
    settings = get_settings()
    db.initialize()

    async with db.session() as session:
        # Create demo user
        result = await session.execute(
            select(User).where(User.email == "demo@devsnippet.local")
        )
        demo_user = result.scalar_one_or_none()

        if not demo_user:
            demo_user = User(
                id=uuid4(),
                email="demo@devsnippet.local",
                username="demo",
                hashed_password=hash_password("demo123456"),
                full_name="Demo User",
                role=UserRole.USER,
                status=UserStatus.ACTIVE,
                is_verified=True,
                is_active=True,
            )
            session.add(demo_user)
            await session.flush()
            print(f"Created demo user: {demo_user.username}")

        # Create system tags
        system_tags = [
            {"name": "python", "color": "#3776ab", "description": "Python snippets"},
            {"name": "javascript", "color": "#f7df1e", "description": "JavaScript snippets"},
            {"name": "typescript", "color": "#3178c6", "description": "TypeScript snippets"},
            {"name": "react", "color": "#61dafb", "description": "React snippets"},
            {"name": "fastapi", "color": "#009688", "description": "FastAPI snippets"},
            {"name": "docker", "color": "#2496ed", "description": "Docker snippets"},
            {"name": "sql", "color": "#e38c00", "description": "SQL snippets"},
            {"name": "css", "color": "#1572b6", "description": "CSS snippets"},
            {"name": "github-actions", "color": "#2088ff", "description": "GitHub Actions snippets"},
            {"name": "tailwind", "color": "#38bdf8", "description": "Tailwind CSS snippets"},
        ]

        tag_map = {}
        for tag_data in system_tags:
            result = await session.execute(
                select(Tag).where(Tag.name == tag_data["name"], Tag.is_system == True)
            )
            tag = result.scalar_one_or_none()
            if not tag:
                tag = Tag(
                    id=uuid4(),
                    name=tag_data["name"],
                    slug=tag_data["name"].lower(),
                    description=tag_data["description"],
                    color=tag_data["color"],
                    is_system=True,
                )
                session.add(tag)
            tag_map[tag_data["name"]] = tag

        await session.flush()

        # Create sample collections
        collections = [
            {"name": "Favorites", "slug": "favorites", "icon": "star", "color": "#f59e0b", "is_system": True},
            {"name": "Recent", "slug": "recent", "icon": "clock", "color": "#6366f1", "is_system": True},
            {"name": "Python", "slug": "python", "icon": "code", "color": "#3776ab"},
            {"name": "Frontend", "slug": "frontend", "icon": "layout", "color": "#61dafb"},
            {"name": "DevOps", "slug": "devops", "icon": "server", "color": "#2496ed"},
        ]

        collection_map = {}
        for coll_data in collections:
            result = await session.execute(
                select(Collection).where(Collection.slug == coll_data["slug"], Collection.owner_id == demo_user.id)
            )
            collection = result.scalar_one_or_none()
            if not collection:
                collection = Collection(
                    id=uuid4(),
                    owner_id=demo_user.id,
                    name=coll_data["name"],
                    slug=coll_data["slug"],
                    icon=coll_data.get("icon"),
                    color=coll_data["color"],
                    visibility=CollectionVisibility.PRIVATE,
                    is_system=coll_data.get("is_system", False),
                )
                session.add(collection)
            collection_map[coll_data["slug"]] = collection

        await session.flush()

        # Create sample snippets
        for i, snippet_data in enumerate(SAMPLE_SNIPPETS):
            result = await session.execute(
                select(Snippet).where(
                    Snippet.title == snippet_data["title"],
                    Snippet.owner_id == demo_user.id,
                )
            )
            existing = result.scalar_one_or_none()
            if existing:
                continue

            snippet = Snippet(
                id=uuid4(),
                owner_id=demo_user.id,
                title=snippet_data["title"],
                slug=snippet_data["title"].lower().replace(" ", "-").replace("/", "-")[:100],
                description=snippet_data["description"],
                code=snippet_data["code"],
                language=snippet_data["language"],
                visibility=SnippetVisibility.PUBLIC,
                is_pinned=i < 2,
            )

            # Add tags
            for tag_name in snippet_data["tags"]:
                if tag_name in tag_map:
                    snippet.tags.append(tag_map[tag_name])

            session.add(snippet)
            await session.flush()

            # Create initial version
            version = SnippetVersion(
                id=uuid4(),
                snippet_id=snippet.id,
                version_number=1,
                title=snippet.title,
                description=snippet.description,
                code=snippet.code,
                language=snippet.language,
                change_summary="Initial version",
                changed_by_id=demo_user.id,
            )
            session.add(version)

            # Add to collections
            if i < 3:
                fav_collection = collection_map.get("favorites")
                if fav_collection:
                    cs = CollectionSnippet(
                        collection_id=fav_collection.id,
                        snippet_id=snippet.id,
                        position=i,
                    )
                    session.add(cs)
                    fav_collection.snippet_count += 1

            # Add to language collection
            lang = snippet_data["language"].value
            lang_collection = collection_map.get(lang) or collection_map.get("python")
            if lang_collection:
                cs = CollectionSnippet(
                    collection_id=lang_collection.id,
                    snippet_id=snippet.id,
                    position=i,
                )
                session.add(cs)
                lang_collection.snippet_count += 1

        await session.commit()
        print("Sample data seeded successfully!")


if __name__ == "__main__":
    asyncio.run(seed_data())