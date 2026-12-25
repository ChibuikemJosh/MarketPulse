"""Persistence operations for authenticated watchlists."""

import logging

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app.database.connection import db_session
from app.database.models import Watchlist

logger = logging.getLogger(__name__)


def add_watchlist_item(user_id: int, symbol: str) -> bool:
    normalized_symbol = symbol.upper()
    with db_session() as session:
        try:
            with session.begin_nested():
                session.add(Watchlist(user_id=user_id, symbol=normalized_symbol))
                session.flush()
            return True
        except IntegrityError:
            existing = session.scalar(
                select(Watchlist.id).where(
                    Watchlist.user_id == user_id,
                    Watchlist.symbol == normalized_symbol,
                )
            )
            if existing is not None:
                return False
            raise


def remove_watchlist_item(user_id: int, symbol: str) -> bool:
    with db_session() as session:
        result = session.execute(
            delete(Watchlist).where(
                Watchlist.user_id == user_id,
                Watchlist.symbol == symbol.upper(),
            )
        )
        return result.rowcount == 1


def list_watchlist_items(user_id: int) -> list[str]:
    with db_session() as session:
        rows = session.scalars(
            select(Watchlist.symbol)
            .where(Watchlist.user_id == user_id)
            .order_by(Watchlist.created_at, Watchlist.id)
        ).all()
        return list(rows)


def check_watchlist_item(user_id: int, symbol: str) -> bool:
    with db_session() as session:
        return session.scalar(
            select(Watchlist.id).where(
                Watchlist.user_id == user_id,
                Watchlist.symbol == symbol.upper(),
            )
        ) is not None
