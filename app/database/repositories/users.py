"""Persistence operations for authentication users."""

from typing import Any

from sqlalchemy import select

from app.database.connection import db_session
from app.database.models import User


def _row(user: User | None) -> dict[str, Any] | None:
    if user is None:
        return None
    return {
        "id": user.id,
        "username": user.username,
        "hash": user.password_hash,
        "email": user.email,
        "auth_provider": user.auth_provider,
        "provider_id": user.provider_id,
    }


def get_user_by_id(user_id: int) -> Any | None:
    with db_session() as session:
        user = session.scalar(select(User).where(User.id == user_id))
        return _row(user)


def get_user_by_username(username: str) -> Any | None:
    with db_session() as session:
        user = session.scalar(select(User).where(User.username == username))
        return _row(user)


def get_user_by_email(email: str) -> Any | None:
    with db_session() as session:
        user = session.scalar(select(User).where(User.email == email))
        return _row(user)


def get_user_by_provider(provider: str, provider_id: str) -> Any | None:
    with db_session() as session:
        user = session.scalar(
            select(User).where(User.auth_provider == provider, User.provider_id == provider_id)
        )
        return _row(user)


def create_local_user(username: str, password_hash: str, email: str | None = None) -> int:
    with db_session() as session:
        user = User(username=username, password_hash=password_hash, email=email, auth_provider="local")
        session.add(user)
        session.flush()
        return user.id


def create_google_user(username: str, email: str | None, provider_id: str) -> int:
    with db_session() as session:
        user = User(
            username=username,
            password_hash="",
            email=email,
            auth_provider="google",
            provider_id=provider_id,
        )
        session.add(user)
        session.flush()
        return user.id
