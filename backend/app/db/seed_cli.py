"""One-shot idempotent database seeding CLI.

Run once after `alembic upgrade head` (before starting multi-worker uvicorn)
to avoid concurrent seeding races across workers on PostgreSQL.
"""

from __future__ import annotations

from app.core.logging import configure_logging, get_logger
from app.db.seed import seed_database
from app.db.session import SessionLocal

logger = get_logger(__name__)


def main() -> None:
    configure_logging("INFO")
    with SessionLocal() as db:
        seed_database(db)
    logger.info("Database seeding completed successfully.")


if __name__ == "__main__":
    main()
