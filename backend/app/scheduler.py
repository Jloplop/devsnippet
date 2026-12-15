"""Periodic task scheduler using croniter."""

import asyncio
import signal
from datetime import UTC, datetime
from typing import Callable

from croniter import croniter

from app.core.config import get_settings
from app.core.database import db
from app.core.logging import get_logger, setup_logging


class Scheduler:
    """Simple cron-based scheduler for periodic tasks."""

    def __init__(self):
        self.settings = get_settings()
        self.tasks: list[tuple[croniter, Callable]] = []
        self.running = False
        self.logger = get_logger("scheduler")

    def add_job(self, cron_expr: str, func: Callable, *args, **kwargs):
        """Add a scheduled job."""
        base_time = datetime.now(UTC)
        cron = croniter(cron_expr, base_time)
        self.tasks.append((cron, lambda: func(*args, **kwargs)))
        self.logger.info("job_scheduled", cron_expr=cron_expr, func=func.__name__)

    async def run(self):
        """Run the scheduler loop."""
        self.running = True
        self.logger.info("scheduler_started")

        # Handle shutdown signals
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, lambda: setattr(self, "running", False))

        while self.running:
            now = datetime.now(UTC)

            for cron, job in self.tasks:
                next_run = cron.get_next(datetime)
                if next_run <= now:
                    self.logger.info("job_triggered", func=job.__name__)
                    try:
                        if asyncio.iscoroutinefunction(job):
                            await job()
                        else:
                            job()
                    except Exception as e:
                        self.logger.error("job_failed", func=job.__name__, error=str(e))

            # Sleep until next minute
            await asyncio.sleep(60)

        self.logger.info("scheduler_stopped")


# ────────----------------------------
# Default Jobs
# ────────----------------------------
async def cleanup_expired_data():
    """Clean up expired data periodically."""
    from datetime import UTC, datetime, timedelta
    from sqlalchemy import delete, update

    from app.models.collaboration import CollaborationInvite, Collaboration, CollaborationStatus
    from app.models.snippet import SnippetVersion

    async with db.session() as session:
        # Expire old invites
        await session.execute(
            update(CollaborationInvite)
            .where(
                CollaborationInvite.status == CollaborationInvite.InviteStatus.PENDING,
                CollaborationInvite.expires_at < datetime.now(UTC),
            )
            .values(status=CollaborationInvite.InviteStatus.EXPIRED)
        )

        # End inactive collaborations
        cutoff = datetime.now(UTC) - timedelta(hours=24)
        await session.execute(
            update(Collaboration)
            .where(
                Collaboration.status == CollaborationStatus.ACTIVE,
                Collaboration.last_active_at < cutoff,
            )
            .values(status=CollaborationStatus.ENDED, left_at=datetime.now(UTC))
        )

        # Delete old snippet versions (keep last 50 per snippet)
        # This is a simplified version - in production use a more efficient query
        result = await session.execute(
            text("""
                DELETE FROM snippet_versions
                WHERE id IN (
                    SELECT id FROM (
                        SELECT id, ROW_NUMBER() OVER (PARTITION BY snippet_id ORDER BY version_number DESC) as rn
                        FROM snippet_versions
                    ) t
                    WHERE rn > 50
                )
            """)
        )


async def update_search_index():
    """Update search indexes."""
    # TODO: Implement search index updates
    pass


async def generate_analytics():
    """Generate daily analytics."""
    # TODO: Implement analytics generation
    pass


# ────────----------------------------
# Main Entry Point
# ────────----------------------------
async def main():
    """Run scheduler."""
    setup_logging()

    # Initialize database
    db.initialize()

    scheduler = Scheduler()

    # Add default jobs
    scheduler.add_job("0 3 * * *", cleanup_expired_data)  # Daily at 3 AM
    scheduler.add_job("*/30 * * * *", update_search_index)  # Every 30 minutes
    scheduler.add_job("0 1 * * *", generate_analytics)  # Daily at 1 AM

    await scheduler.run()


if __name__ == "__main__":
    asyncio.run(main())