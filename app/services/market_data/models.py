"""Canonical market-data models shared by providers and API routes."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
import math
from typing import Any

TREND_METADATA_MAX_AGE_SECONDS = 1200


@dataclass(frozen=True)
class Instrument:
    """A canonical tradable identity with provider-specific symbols."""

    symbol: str
    exchange: str | None = None
    asset_type: str = "stock"
    currency: str | None = None
    timezone: str | None = None
    market: str | None = None
    display_name: str | None = None
    provider_symbols: dict[str, str] = field(default_factory=dict)
    tradingview_symbol: str | None = None

    @property
    def instrument_id(self) -> str:
        """Return a stable identity that does not discard exchange information."""
        exchange = self.exchange or "global"
        return f"{self.asset_type}:{exchange}:{self.symbol}".upper()

    def provider_symbol(self, provider: str) -> str:
        """Return the provider symbol, falling back to the canonical symbol."""
        return self.provider_symbols.get(provider, self.symbol)

    def chart_symbol(self) -> str:
        """Return the exact exchange-qualified TradingView chart symbol."""
        return self.tradingview_symbol or self.provider_symbols.get("tradingview", self.symbol)


@dataclass(frozen=True)
class Candle:
    """One normalized OHLCV market-data candle."""

    timestamp: datetime
    open: float | None
    high: float | None
    low: float | None
    close: float | None
    volume: float | None = None
    vwap: float | None = None


@dataclass(frozen=True)
class Quote:
    """A normalized latest quote or market snapshot."""

    symbol: str
    price: float | None = None
    previous_close: float | None = None
    change: float | None  = None
    change_percent: float | None = None
    volume: float | None = None
    as_of: datetime | None = None
    open: float | None = None


def is_usable_price(value: Any) -> bool:
    """Return whether a value can represent a positive traded price."""
    try:
        return math.isfinite(float(value)) and float(value) > 0
    except (TypeError, ValueError, OverflowError):
        return False


def normalize_quote(quote: Quote) -> Quote | None:
    """Validate a quote and derive change values only from compatible fields."""
    if not is_usable_price(quote.price):
        return None

    previous_close = quote.previous_close if is_usable_price(quote.previous_close) else None
    try:
        change = quote.change if quote.change is not None and math.isfinite(float(quote.change)) else None
    except (TypeError, ValueError, OverflowError):
        change = None
    try:
        change_percent = (
            quote.change_percent
            if quote.change_percent is not None and math.isfinite(float(quote.change_percent))
            else None
        )
    except (TypeError, ValueError, OverflowError):
        change_percent = None
    price = float(quote.price)
    if previous_close is not None:
        change = price - float(previous_close)
        change_percent = change / float(previous_close) * 100

    return Quote(
        symbol=quote.symbol,
        price=price,
        previous_close=float(previous_close) if previous_close is not None else None,
        change=change,
        change_percent=change_percent,
        volume=quote.volume,
        as_of=quote.as_of,
        open=quote.open,
    )


def is_current_trend_metadata(metadata: dict[str, Any], now: datetime | None = None) -> bool:
    """Require a successful refresh record within the trend refresh window."""
    if metadata.get("status") != "ok" or metadata.get("is_stale", True):
        return False
    updated_at = metadata.get("updated_at")
    if not isinstance(updated_at, str):
        return False
    try:
        refreshed_at = datetime.fromisoformat(updated_at.replace("Z", "+00:00"))
    except ValueError:
        return False
    if refreshed_at.tzinfo is None:
        refreshed_at = refreshed_at.replace(tzinfo=timezone.utc)
    current_time = now or datetime.now(timezone.utc)
    return 0 <= (current_time - refreshed_at).total_seconds() <= TREND_METADATA_MAX_AGE_SECONDS


@dataclass(frozen=True)
class ProviderFailure:
    """A provider failure that can be classified by the fallback orchestrator."""

    provider: str
    operation: str
    message: str
    retryable: bool = False
    status_code: int | None = None
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class SearchMatch:
    """A provider or local search result tied to a canonical instrument."""

    instrument: Instrument
    score: float = 0.0
    source: str = "local"
    metadata: dict[str, Any] = field(default_factory=dict)
