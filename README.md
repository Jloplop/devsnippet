# DevSnippet

> **Collaborative code snippet manager with semantic search, real-time editing, and offline-first sync.**

[![CI](https://github.com/yourusername/devsnippet/actions/workflows/ci.yml/badge.svg)](https://github.com/yourusername/devsnippet/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![Node 20+](https://img.shields.io/badge/node-20+-green.svg)](https://nodejs.org/)

## ✨ Features

- 🔍 **Semantic Search** - Find snippets by meaning, not just keywords (pgvector + sentence-transformers)
- 👥 **Real-time Collaboration** - Edit snippets together with live cursors, selections, and presence (WebSocket + CRDT)
- 📱 **Offline-First** - Full PWA support with IndexedDB, background sync when online
- 🏷️ **Smart Organization** - Nested collections, tags, pinning, starring, forking
- 📝 **Version History** - Automatic versioning with diff view and restore
- 🌙 **Dark Mode** - System-aware theme with manual toggle
- ⌨️ **Command Palette** - `⌘K` / `Ctrl+K` for instant search and actions
- 🔐 **Secure Auth** - JWT with refresh tokens, HttpOnly cookies, rate limiting
- 📦 **Modern Stack** - FastAPI + Next.js 15 + React 19 + TypeScript + Tailwind CSS

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
                        DevSnippet                             
├─────────────┬─────────────┬─────────────┬───────────────────┤
│  Frontend   │   Backend   │  Workers    │     Infra         │
│  (Next.js)  │  (FastAPI)  │   (Arq)     │  (Docker/K8s)     │
├─────────────┼─────────────┼─────────────┼───────────────────┤
│ React 19    │ Python 3.12 │ Redis Queue │ PostgreSQL 16     │
│ TanStack Q  │ SQLAlchemy  │ Embeddings  │ Redis 7           │
│ Zustand     │ Pydantic    │ Email/Sync  │ MinIO (S3)        │
│ Monaco      │ JWT Auth    │ Cleanup     │ Caddy (TLS)       │
│ PWA         │ WebSocket   │ Analytics   │ GitHub Actions    │
└─────────────┴─────────────┴─────────────┴───────────────────┘
```

## 🚀 Quick Start

### Prerequisites

- Docker & Docker Compose
- Node.js 20+ (for local frontend dev)
- Python 3.12+ (for local backend dev)
- pnpm 9+ (for frontend)

### Development with Docker (Recommended)

```bash
# Clone and enter
git clone https://github.com/yourusername/devsnippet.git
cd devsnippet

# Copy environment file
cp .env.example .env
# Edit .env with your values (generate JWT_SECRET with: openssl rand -base64 32)

# Start all services
docker compose up -d

# View logs
docker compose logs -f api

# Run migrations (first time)
docker compose exec api alembic upgrade head

# Create superuser (optional)
docker compose exec api python -m app.scripts.create_superuser
```

### Services

| Service | URL | Description |
|---------|-----|-------------|
| Frontend | http://localhost:3000 | Next.js app |
| API | http://localhost:8000 | FastAPI backend |
| API Docs | http://localhost:8000/docs | Scalar API reference |
| MinIO Console | http://localhost:9001 | Object storage UI |
| Redis | localhost:6379 | Cache & queues |

### Local Development (without Docker)

#### Backend

```bash
cd backend

# Create virtual env
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows

# Install dependencies
pip install -e ".[dev]"

# Setup pre-commit
pre-commit install

# Run migrations
alembic upgrade head

# Start dev server
uvicorn app.main:app --reload --port 8000
```

#### Frontend

```bash
cd frontend

# Install dependencies
pnpm install

# Start dev server
pnpm dev
```

## 📁 Project Structure

```
devsnippet/
├── .github/workflows/       # CI/CD pipelines
├── backend/                 # FastAPI application
│   ├── app/
│   │   ├── api/v1/         # API routes
│   │   ├── core/           # Config, DB, security, logging
│   │   ├── models/         # SQLAlchemy models
│   │   ├── schemas/        # Pydantic schemas
│   │   ├── worker/         # Background jobs (Arq)
│   │   └── main.py         # App entry point
│   ├── alembic/            # DB migrations
│   ├── tests/              # Pytest tests
│   ├── Dockerfile
│   ├── pyproject.toml
│   └── requirements.txt
├── frontend/                # Next.js application
│   ├── src/
│   │   ├── app/            # App Router pages
│   │   ├── components/     # React components
│   │   ├── lib/            # Utilities, API client, auth
│   │   └── types/          # TypeScript types
│   ├── public/
│   ├── Dockerfile
│   ├── package.json
│   └── tailwind.config.ts
├── infra/                   # Infrastructure configs
│   ├── postgres/init.sql
│   └── caddy/Caddyfile
├── docker-compose.yml
├── .env.example
└── README.md
```

## 🔧 Configuration

Key environment variables (see `.env.example`):

| Variable | Description | Required |
|----------|-------------|----------|
| `JWT_SECRET` | Secret for JWT signing (min 32 chars) | Yes |
| `POSTGRES_PASSWORD` | Database password | Yes |
| `MINIO_ROOT_PASSWORD` | MinIO admin password | Yes |
| `EMBEDDING_PROVIDER` | `local` \| `openai` \| `ollama` | No (default: local) |
| `OPENAI_API_KEY` | OpenAI API key for embeddings | If using OpenAI |
| `SENTRY_DSN` | Sentry error tracking | No |

## 🧪 Testing

```bash
# Backend tests
cd backend
pytest                    # Run all tests
pytest -xvs              # Verbose, stop on first failure
pytest --cov=app         # With coverage

# Frontend tests
cd frontend
pnpm test                # Run vitest
pnpm test:ui             # With UI
```

## 📦 Deployment

### Production with Docker Compose

```bash
# Use production profile
docker compose --profile production up -d

# Or with Caddy for automatic HTTPS
docker compose --profile production up -d caddy
```

### Kubernetes

```bash
# Apply manifests (create them first)
kubectl apply -k k8s/overlays/production
```

### Environment-specific configs

- **Development**: `docker-compose.yml` (with hot reload)
- **Staging**: `docker-compose.staging.yml`
- **Production**: `docker-compose.prod.yml` + Caddy

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

### Code Style

- **Backend**: Ruff (lint), MyPy (types), Black-compatible formatting
- **Frontend**: ESLint + Prettier + Tailwind CSS sorting
- **Commits**: Conventional Commits (`feat:`, `fix:`, `docs:`, etc.)

## 📄 License

MIT License - see [LICENSE](LICENSE) for details.

## 🙏 Acknowledgments

- [FastAPI](https://fastapi.tiangolo.com/) - Modern Python web framework
- [Next.js](https://nextjs.org/) - React framework for production
- [Tailwind CSS](https://tailwindcss.com/) - Utility-first CSS
- [Radix UI](https://www.radix-ui.com/) - Accessible component primitives
- [TanStack Query](https://tanstack.com/query) - Server state management
- [Arq](https://arq-docs.helpmanual.io/) - Redis job queue
- [pgvector](https://github.com/pgvector/pgvector) - Vector similarity search

---

Built with ❤️ for developers who love clean code.