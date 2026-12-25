"""SQLAlchemy database engine and session helpers."""

from contextlib import contextmanager
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import DATABASE_URL


def _normalize_database_url(url: str) -> str:
    """Normalize common hosted PostgreSQL URLs for SQLAlchemy's psycopg driver."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


def build_engine(database_url: str = DATABASE_URL) -> Engine:
    options: dict[str, Any] = {"pool_pre_ping": True}
    if database_url.startswith(("sqlite:", "sqlite+")):
        options["connect_args"] = {"check_same_thread": False}
    return create_engine(_normalize_database_url(database_url), **options)


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


@contextmanager
def db_session():
    """Yield a SQLAlchemy session and roll back failed work."""
    session: Session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
