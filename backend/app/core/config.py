"""Application configuration using Pydantic Settings."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, PostgresDsn, RedisDsn, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        env_nested_delimiter="__",
    )

    # ──────────────────────────────────────────────
    # Application
    # ──────────────────────────────────────────────
    APP_NAME: str = "DevSnippet"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"

    # ──────────────────────────────────────────────
    # API
    # ──────────────────────────────────────────────
    API_PREFIX: str = "/api/v1"
    DOCS_URL: str = "/docs"
    REDOC_URL: str = "/redoc"
    OPENAPI_URL: str = "/openapi.json"

    # CORS
    CORS_ORIGINS: list[str] = Field(
        default=["http://localhost:3000", "http://127.0.0.1:3000"],
        description="Allowed CORS origins",
    )
    CORS_ALLOW_CREDENTIALS: bool = True
    CORS_ALLOW_METHODS: list[str] = ["*"]
    CORS_ALLOW_HEADERS: list[str] = ["*"]

    # ──────────────────────────────────────────────
    # Database
    # ──────────────────────────────────────────────
    DATABASE_URL: PostgresDsn = Field(
        default="postgresql+asyncpg://devsnippet:changeme@localhost:5432/devsnippet",
        description="Async PostgreSQL connection string",
    )
    DATABASE_POOL_SIZE: int = 20
    DATABASE_MAX_OVERFLOW: int = 10
    DATABASE_POOL_TIMEOUT: int = 30
    DATABASE_POOL_RECYCLE: int = 3600

    # ──────────────────────────────────────────────
    # Redis
    # ──────────────────────────────────────────────
    REDIS_URL: RedisDsn = Field(
        default="redis://localhost:6379/0",
        description="Redis connection string",
    )
    REDIS_MAX_CONNECTIONS: int = 50
    REDIS_SOCKET_TIMEOUT: int = 5
    REDIS_SOCKET_CONNECT_TIMEOUT: int = 5

    # ──────────────────────────────────────────────
    # Object Storage (MinIO/S3)
    # ──────────────────────────────────────────────
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "changeme"
    MINIO_BUCKET: str = "devsnippet"
    MINIO_SECURE: bool = False
    MINIO_REGION: str = "us-east-1"

    @computed_field
    @property
    def minio_public_url(self) -> str:
        """Public URL for MinIO bucket."""
        scheme = "https" if self.MINIO_SECURE else "http"
        return f"{scheme}://{self.MINIO_ENDPOINT}/{self.MINIO_BUCKET}"

    # ──────────────────────────────────────────────
    # Authentication (JWT)
    # ──────────────────────────────────────────────
    JWT_SECRET: str = Field(
        default="dev-secret-change-in-production-min-32-chars",
        description="Secret key for JWT signing (min 32 chars)",
    )
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    JWT_ISSUER: str = "devsnippet"
    JWT_AUDIENCE: str = "devsnippet-api"

    # Password hashing
    BCRYPT_ROUNDS: int = 12

    # ──────────────────────────────────────────────
    # Email (SMTP)
    # ──────────────────────────────────────────────
    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 1025
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_TLS: bool = False
    SMTP_SSL: bool = False
    EMAIL_FROM: str = "noreply@devsnippet.local"
    EMAIL_FROM_NAME: str = "DevSnippet"

    # ──────────────────────────────────────────────
    # Rate Limiting
    # ──────────────────────────────────────────────
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_REQUESTS: int = 100
    RATE_LIMIT_WINDOW: int = 60  # seconds

    # ──────────────────────────────────────────────
    # Embeddings / Semantic Search
    # ──────────────────────────────────────────────
    EMBEDDING_PROVIDER: Literal["local", "openai", "ollama"] = "local"
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    EMBEDDING_DIMENSION: int = 384
    EMBEDDING_BATCH_SIZE: int = 32
    EMBEDDING_DEVICE: str = "cpu"  # cpu | cuda | mps

    # OpenAI
    OPENAI_API_KEY: str = ""
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"

    # Ollama
    OLLAMA_URL: str = "http://localhost:11434"
    OLLAMA_EMBEDDING_MODEL: str = "nomic-embed-text"

    # ──────────────────────────────────────────────
    # WebSockets
    # ──────────────────────────────────────────────
    WS_HEARTBEAT_INTERVAL: int = 30
    WS_MAX_MESSAGE_SIZE: int = 1024 * 1024  # 1MB

    # ──────────────────────────────────────────────
    # File Uploads
    # ──────────────────────────────────────────────
    MAX_FILE_SIZE: int = 10 * 1024 * 1024  # 10MB
    ALLOWED_EXTENSIONS: set[str] = Field(
        default={".py", ".js", ".ts", ".jsx", ".tsx", ".json", ".yaml", ".yml",
                 ".md", ".txt", ".sql", ".sh", ".rs", ".go", ".java", ".kt",
                 ".swift", ".cpp", ".c", ".h", ".cs", ".php", ".rb", ".lua",
                 ".html", ".css", ".scss", ".vue", ".svelte", ".astro"},
    )

    # ──────────────────────────────────────────────
    # Pagination
    # ──────────────────────────────────────────────
    DEFAULT_PAGE_SIZE: int = 20
    MAX_PAGE_SIZE: int = 100

    # ──────────────────────────────────────────────
    # Search
    # ──────────────────────────────────────────────
    SEARCH_MIN_SCORE: float = 0.3
    SEARCH_MAX_RESULTS: int = 50

    # ──────────────────────────────────────────────
    # Sync / Offline-first
    # ──────────────────────────────────────────────
    SYNC_BATCH_SIZE: int = 100
    SYNC_CONFLICT_STRATEGY: Literal["server-wins", "client-wins", "merge", "manual"] = "merge"

    # ──────────────────────────────────────────────
    # Monitoring / Observability
    # ──────────────────────────────────────────────
    SENTRY_DSN: str = ""
    OTEL_EXPORTER_OTLP_ENDPOINT: str = ""
    METRICS_ENABLED: bool = True

    # ──────────────────────────────────────────────
    # Feature Flags
    # ──────────────────────────────────────────────
    FEATURE_SEMANTIC_SEARCH: bool = True
    FEATURE_COLLABORATION: bool = True
    FEATURE_PUBLIC_SHARING: bool = True
    FEATURE_AI_SUGGESTIONS: bool = False
    FEATURE_PLUGINS: bool = False


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Type alias for dependency injection
SettingsDep = Annotated[Settings, Field(description="Application settings")]