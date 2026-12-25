"""Database repository and empty-schema migration tests."""

from datetime import datetime, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker

from app.database import connection
from app.database.models import Base, Click, User, Watchlist
from app.core import config as app_config
from app.database.repositories.clicks import get_clicks_since, insert_clicks
from app.database.repositories.users import create_local_user, get_user_by_id, get_user_by_username
from app.database.repositories.watchlists import add_watchlist_item, check_watchlist_item, list_watchlist_items, remove_watchlist_item
from app.models.click import ClickRecord


@pytest.fixture
def isolated_database(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    monkeypatch.setattr(connection, "SessionLocal", sessionmaker(bind=engine, expire_on_commit=False))
    yield
    engine.dispose()


def test_user_create_and_lookup_round_trip(isolated_database):
    user_id = create_local_user("test_user", "hashed-password", "user@example.test")
    user_by_id = get_user_by_id(user_id)
    user_by_username = get_user_by_username("test_user")
    assert user_by_id is not None
    assert user_by_username is not None
    assert user_by_id["username"] == "test_user"
    assert user_by_username["email"] == "user@example.test"


def test_watchlist_crud_and_duplicate_conflict(isolated_database):
    user_id = create_local_user("watch_user", "hashed-password")
    assert add_watchlist_item(user_id, "aapl") is True
    assert add_watchlist_item(user_id, "AAPL") is False
    assert check_watchlist_item(user_id, "aapl") is True
    assert list_watchlist_items(user_id) == ["AAPL"]
    assert remove_watchlist_item(user_id, "aapl") is True
    assert check_watchlist_item(user_id, "aapl") is False


def test_database_url_normalizes_hosted_postgres_schemes():
    assert connection._normalize_database_url("postgres://user:pass@host/db").startswith("postgresql+psycopg://")
    assert connection._normalize_database_url("postgresql://user:pass@host/db").startswith("postgresql+psycopg://")
    assert connection._normalize_database_url("sqlite:///local.db") == "sqlite:///local.db"


def test_alembic_initial_migration_creates_an_empty_database(tmp_path, monkeypatch):
    database_url = URL.create("sqlite", database=str(tmp_path / "empty.db")).render_as_string(hide_password=False)
    monkeypatch.setattr(app_config, "DATABASE_URL", database_url)
    monkeypatch.setenv("DATABASE_URL", database_url)
    root = Path(__file__).resolve().parents[1]
    alembic_config = AlembicConfig(str(root / "alembic.ini"))
    alembic_config.set_main_option("script_location", str(root / "migrations"))

    command.upgrade(alembic_config, "head")
    command.check(alembic_config)

    engine = create_engine(database_url)
    try:
        inspector = inspect(engine)
        assert {"users", "watchlists", "clicks", "alembic_version"} <= set(inspector.get_table_names())
        with engine.connect() as connection:
            assert connection.scalar(select(User.id)) is None
            assert connection.scalar(select(Watchlist.id)) is None
            assert connection.scalar(select(Click.id)) is None
    finally:
        engine.dispose()


def test_click_repository_uses_typed_datetime_values(isolated_database):
    now = datetime(2026, 12, 24, 10, 0, tzinfo=timezone.utc)
    insert_clicks([ClickRecord("AAPL", None, now)])

    assert get_clicks_since(now.replace(hour=9)) == [("AAPL", "2026-12-24 10:00:00")]
