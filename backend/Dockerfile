# ──────────────────────────────────────────────
# Backend Dockerfile - Multi-stage
# ──────────────────────────────────────────────

# Base stage
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install uv for fast package management
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# ──────────────────────────────────────────────
# Development stage
# ──────────────────────────────────────────────
FROM base AS development

# Install dependencies with uv
COPY pyproject.toml uv.lock* ./
RUN uv sync --frozen --dev

# ──────────────────────────────────────────────
# Production stage
# ──────────────────────────────────────────────
FROM base AS production

# Create non-root user
RUN groupadd -r appuser && useradd -r -g appuser appuser

COPY pyproject.toml uv.lock* ./
RUN uv sync --frozen --no-dev

COPY --chown=appuser:appuser . .

USER appuser

EXPOSE 8000

CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]