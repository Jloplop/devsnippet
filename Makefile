# DevSnippet - Makefile for common tasks
# Usage: make <target>

.PHONY: help dev up down logs build test lint format migrate shell db-reset clean

# Default target
help:
	@echo "DevSnippet - Available commands:"
	@echo ""
	@echo "Development:"
	@echo "  make dev          Start all services in development mode"
	@echo "  make up           Start services in background"
	@echo "  make down         Stop all services"
	@echo "  make logs         View logs (all services)"
	@echo "  make logs-api     View API logs"
	@echo "  make logs-frontend View frontend logs"
	@echo "  make shell-api    Open shell in API container"
	@echo "  make shell-db     Open psql in database"
	@echo ""
	@echo "Database:"
	@echo "  make migrate      Run database migrations"
	@echo "  make migrate-create Create new migration"
	@echo "  make db-reset     Reset database (WARNING: destroys data)"
	@echo ""
	@echo "Testing:"
	@echo "  make test         Run all tests"
	@echo "  make test-backend Run backend tests"
	@echo "  make test-frontend Run frontend tests"
	@echo "  make test-e2e     Run E2E tests"
	@echo ""
	@echo "Code Quality:"
	@echo "  make lint         Run all linters"
	@echo "  make format       Format all code"
	@echo "  make typecheck    Run type checks"
	@echo ""
	@echo "Build:"
	@echo "  make build        Build Docker images"
	@echo "  make build-api    Build API image"
	@echo "  make build-frontend Build frontend image"
	@echo ""
	@echo "Utils:"
	@echo "  make clean        Clean build artifacts"
	@echo "  make superuser    Create admin user"
	@echo "  make seed         Seed database with sample data"

# ──────────────────────────────────────────────
# Development
# ────────----------------------------
dev:
	docker compose up --build

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f

logs-api:
	docker compose logs -f api

logs-frontend:
	docker compose logs -f frontend

logs-worker:
	docker compose logs -f worker

shell-api:
	docker compose exec api bash

shell-frontend:
	docker compose exec frontend sh

shell-db:
	docker compose exec postgres psql -U devsnippet -d devsnippet

shell-redis:
	docker compose exec redis redis-cli

# ────────----------------------------
# Database
# ────────----------------------------
migrate:
	docker compose exec api alembic upgrade head

migrate-create:
	@read -p "Migration message: " msg; \
	docker compose exec api alembic revision --autogenerate -m "$$msg"

db-reset:
	@echo "⚠️  This will destroy all data!"
	@read -p "Are you sure? (yes/no): " confirm; \
	if [ "$$confirm" = "yes" ]; then \
		docker compose down -v; \
		docker compose up -d postgres redis minio; \
		sleep 5; \
		docker compose exec api alembic upgrade head; \
		echo "Database reset complete"; \
	else \
		echo "Cancelled"; \
	fi

# ────────----------------------------
# Testing
# ────────----------------------------
test: test-backend test-frontend

test-backend:
	docker compose exec -T api pytest -v

test-backend-cov:
	docker compose exec -T api pytest --cov=app --cov-report=term-missing --cov-report=html

test-frontend:
	docker compose exec -T frontend pnpm test

test-e2e:
	docker compose exec -T frontend pnpm test:e2e

# ────────----------------------------
# Code Quality
# ────────----------------------------
lint:
	docker compose exec -T api ruff check .
	docker compose exec -T frontend pnpm lint

format:
	docker compose exec -T api ruff format .
	docker compose exec -T frontend pnpm format

typecheck:
	docker compose exec -T api mypy app/
	docker compose exec -T frontend pnpm type-check

# ────────----------------------------
# Build
# ────────----------------------------
build:
	docker compose build

build-api:
	docker compose build api

build-frontend:
	docker compose build frontend

# ────────----------------------------
# Utils
# ────────----------------------------
clean:
	docker compose down -v --remove-orphans
	docker system prune -f

superuser:
	@read -p "Email: " email; \
	read -p "Username: " username; \
	read -s -p "Password: " password; echo; \
	docker compose exec -T api python -m app.scripts.create_superuser --email "$$email" --username "$$username" --password "$$password"

seed:
	docker compose exec -T api python -m app.scripts.seed_data

# ────────----------------------------
# Production
# ────────----------------------------
prod-up:
	docker compose --profile production up -d

prod-down:
	docker compose --profile production down

prod-logs:
	docker compose --profile production logs -f