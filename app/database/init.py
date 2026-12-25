"""Database connectivity check; use Alembic for schema changes."""

from sqlalchemy import text

from app.database.connection import engine


def init_db() -> None:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
