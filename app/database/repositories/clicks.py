"""Persistence operations for click analytics."""

import logging
from collections.abc import Iterable
from datetime import datetime

from sqlalchemy import select

from app.database.connection import db_session
from app.database.models import Click
from app.models.click import ClickRecord

logger = logging.getLogger(__name__)


def insert_clicks(records: Iterable[ClickRecord]) -> int:
    click_records = list(records)
    if not click_records:
        return 0
    with db_session() as session:
        session.add_all(
            Click(symbol=record.symbol, user_id=record.user_id, timestamp=record.timestamp)
            for record in click_records
        )
    return len(click_records)


def get_clicks_since(since: datetime, user_id: str | None = None) -> list[tuple[str, str]]:
    query = select(Click.symbol, Click.timestamp).where(Click.timestamp > since)
    if user_id is not None:
        query = query.where(Click.user_id == user_id)
    with db_session() as session:
        rows = session.execute(query).all()
        return [(row.symbol, str(row.timestamp)) for row in rows]
