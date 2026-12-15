"""Arq worker settings."""

from arq import cron
from arq.connections import RedisSettings

from app.core.config import get_settings


def get_redis_settings() -> RedisSettings:
    """Get Redis settings from config."""
    settings = get_settings()
    return RedisSettings.from_dsn(str(settings.REDIS_URL))


class WorkerSettings:
    """Arq worker configuration."""

    redis_settings = get_redis_settings()
    max_jobs = 10
    job_timeout = 300
    keep_result = 3600
    health_check_interval = 30
    health_check_key = "arq:health"

    # Cron jobs
    cron_jobs = [
        cron(
            cleanup_old_sessions,
            hour=3,
            minute=0,
            run_at_startup=False,
        ),
        cron(
            update_snippet_embeddings,
            minute="*/30",
            run_at_startup=True,
        ),
        cron(
            generate_user_stats,
            hour=1,
            minute=0,
            run_at_startup=False,
        ),
    ]

    # Functions to register
    functions = [
        "generate_embedding",
        "process_snippet_embedding",
        "send_email",
        "cleanup_expired_invites",
        "sync_user_data",
    ]


# ────────----------------------------
# Job Functions
# ────────----------------------------
async def generate_embedding(ctx, text: str) -> list[float]:
    """Generate embedding for text."""
    settings = get_settings()

    if settings.EMBEDDING_PROVIDER == "openai" and settings.OPENAI_API_KEY:
        import openai
        client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        response = await client.embeddings.create(
            model=settings.OPENAI_EMBEDDING_MODEL,
            input=text,
        )
        return response.data[0].embedding

    elif settings.EMBEDDING_PROVIDER == "ollama":
        import httpx
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{settings.OLLAMA_URL}/api/embeddings",
                json={"model": settings.OLLAMA_EMBEDDING_MODEL, "prompt": text},
                timeout=30,
            )
            return response.json()["embedding"]

    else:
        # Local sentence-transformers
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer(settings.EMBEDDING_MODEL, device=settings.EMBEDDING_DEVICE)
        embedding = model.encode(text, normalize_embeddings=True)
        return embedding.tolist()


async def process_snippet_embedding(ctx, snippet_id: str):
    """Generate and store embedding for a snippet."""
    from uuid import UUID
    from sqlalchemy import select

    from app.core.database import db
    from app.models.snippet import Snippet

    async with db.session() as session:
        result = await session.execute(
            select(Snippet).where(Snippet.id == UUID(snippet_id))
        )
        snippet = result.scalar_one_or_none()

        if not snippet or snippet.is_deleted:
            return

        # Combine title, description, and code for embedding
        text = f"{snippet.title}\n{snippet.description or ''}\n{snippet.code}"
        embedding = await generate_embedding(ctx, text)

        # Store embedding (requires pgvector extension)
        # snippet.embedding = embedding
        # await session.commit()


async def update_snippet_embeddings(ctx):
    """Update embeddings for snippets that don't have them."""
    from sqlalchemy import select

    from app.core.database import db
    from app.models.snippet import Snippet

    async with db.session() as session:
        result = await session.execute(
            select(Snippet.id)
            .where(Snippet.embedding.is_(None), Snippet.is_deleted == False)
            .limit(100)
        )
        snippet_ids = [str(row[0]) for row in result.all()]

    for snippet_id in snippet_ids:
        await ctx.enqueue_job("process_snippet_embedding", snippet_id)


async def send_email(ctx, to: str, subject: str, body: str, html: str | None = None):
    """Send email via SMTP."""
    from app.core.config import get_settings
    import smtplib
    from email.mime.text import MIMEText
    from email.mime.multipart import MIMEMultipart

    settings = get_settings()

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"{settings.EMAIL_FROM_NAME} <{settings.EMAIL_FROM}>"
    msg["To"] = to

    msg.attach(MIMEText(body, "plain"))
    if html:
        msg.attach(MIMEText(html, "html"))

    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
        if settings.SMTP_TLS:
            server.starttls()
        if settings.SMTP_USER:
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        server.send_message(msg)


async def cleanup_expired_invites(ctx):
    """Clean up expired collaboration invites."""
    from datetime import UTC, datetime
    from sqlalchemy import update

    from app.core.database import db
    from app.models.collaboration import CollaborationInvite

    async with db.session() as session:
        await session.execute(
            update(CollaborationInvite)
            .where(
                CollaborationInvite.status == CollaborationInvite.InviteStatus.PENDING,
                CollaborationInvite.expires_at < datetime.now(UTC),
            )
            .values(status=CollaborationInvite.InviteStatus.EXPIRED)
        )


async def cleanup_old_sessions(ctx):
    """Clean up old collaboration sessions."""
    from datetime import UTC, datetime, timedelta
    from sqlalchemy import update

    from app.core.database import db
    from app.models.collaboration import Collaboration, CollaborationStatus

    async with db.session() as session:
        # Mark inactive sessions as ended
        cutoff = datetime.now(UTC) - timedelta(hours=24)
        await session.execute(
            update(Collaboration)
            .where(
                Collaboration.status == CollaborationStatus.ACTIVE,
                Collaboration.last_active_at < cutoff,
            )
            .values(status=CollaborationStatus.ENDED, left_at=datetime.now(UTC))
        )


async def generate_user_stats(ctx):
    """Generate daily user statistics."""
    # TODO: Implement stats aggregation
    pass


async def sync_user_data(ctx, user_id: str):
    """Sync user data from external sources (GitHub, etc.)."""
    # TODO: Implement
    pass