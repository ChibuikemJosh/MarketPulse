"""Massive (formerly Polygon) REST adapter."""

from datetime import date, datetime, timezone
import logging
import math

import httpx

from app.core import config
from app.cache.redis import RedisService

from app.services.market_data.base import MarketDataProvider
from app.services.market_data.models import Candle, Instrument, ProviderFailure, Quote
from app.services.market_data.providers.quota import ProviderQuotaLimiter
from app.services.market_data.providers.response import decode_provider_response
from app.services.market_data.providers.scope import is_us_stock

logger = logging.getLogger(__name__)


class MassiveProvider(MarketDataProvider):
    """Fetch stock aggregates from Massive when an API key is configured."""

    name = "massive"
    base_url = "https://api.massive.com"

    def supports_instrument(self, instrument: Instrument) -> bool:
        return is_us_stock(instrument)

    def __init__(self, api_key: str = config.MASSIVE_API_KEY, redis : RedisService | None =None, client: httpx.AsyncClient | None = None):
        self.api_key = api_key
        self.redis = redis
        self._client = client if client else httpx.AsyncClient(timeout=config.PROVIDER_TIMEOUT_SECONDS)
        self._quota = ProviderQuotaLimiter(
            self.name,
            redis,
            (("minute", config.PROVIDER_RATE_LIMITS["massive_per_minute"], 70),),
        )

    async def historical_candles(self, instrument: Instrument, start: date, end: date, interval: str):
        if not self.api_key:
            return ProviderFailure(self.name, "historical_candles", "API key not configured", retryable=False)
        if not await self._quota.reserve():
            return ProviderFailure(self.name, "historical_candles", "Massive request quota exhausted", retryable=False, status_code=429)
        multiplier, timespan = _interval(interval)
        url = f"{self.base_url}/v2/aggs/ticker/{instrument.provider_symbol(self.name)}/range/{multiplier}/{timespan}/{start}/{end}"
        try:
            response = await self._client.get(url, params={"adjusted": "true", "sort": "asc", "limit": 50000, "apiKey": self.api_key})
            if response.status_code in {429, 500, 502, 503, 504}:
                return ProviderFailure(self.name, "historical_candles", response.text, retryable=True, status_code=response.status_code)
            response.raise_for_status()
            payload = response.json()
            candles = [Candle(
                timestamp=datetime.fromtimestamp(item["t"] / 1000, tz=timezone.utc),
                open=item.get("o"), high=item.get("h"), low=item.get("l"), close=item.get("c"),
                volume=item.get("v"), vwap=item.get("vw"),
            ) for item in payload.get("results", [])]
            return candles or ProviderFailure(self.name, "historical_candles", "No candles returned", retryable=False)
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
            logger.warning("Massive historical request failed for %s", instrument.symbol, exc_info=True)
            return ProviderFailure(self.name, "historical_candles", str(error), retryable=True)

    async def quote(self, instrument: Instrument) -> Quote | ProviderFailure:
        if not self.api_key:
            return ProviderFailure(self.name, "quote", "API key not configured", retryable=False)
        if not await self._quota.reserve():
            return ProviderFailure(self.name, "quote", "Massive request quota exhausted", retryable=False, status_code=429)

        ticker = instrument.provider_symbol(self.name)
        url = f"{self.base_url}/v2/snapshot/locale/us/markets/stocks/tickers/{ticker}"
        try:
            response = await self._client.get(url, params={"apiKey": self.api_key})
        except httpx.HTTPError as error:
            logger.warning("Massive quote request failed for %s: %s", instrument.symbol, type(error).__name__)
            return ProviderFailure(self.name, "quote", "Massive request failed", retryable=True)

        payload = decode_provider_response(response, self.name, "quote")
        if isinstance(payload, ProviderFailure):
            return payload
        snapshot = payload.get("ticker")
        if not isinstance(snapshot, dict):
            return ProviderFailure(self.name, "quote", "Massive returned no ticker snapshot", retryable=False)

        day = snapshot.get("day") if isinstance(snapshot.get("day"), dict) else {}
        previous_day = snapshot.get("prevDay") if isinstance(snapshot.get("prevDay"), dict) else {}
        last_trade = snapshot.get("lastTrade") if isinstance(snapshot.get("lastTrade"), dict) else {}
        price = _number(last_trade.get("p")) or _number(day.get("c")) if last_trade and day else None
        if price is None or price <= 0:
            return ProviderFailure(self.name, "quote", "Massive returned no usable price", retryable=False)

        previous_close = _number(previous_day.get("c")) if previous_day else None
        change = _number(snapshot.get("todaysChange"))
        if change is None and previous_close is not None:
            change = price - previous_close
        change_percent = _number(snapshot.get("todaysChangePerc"))
        if change_percent is None and change is not None and previous_close:
            change_percent = change / previous_close * 100

        return Quote(
            symbol=instrument.symbol,
            price=price,
            previous_close=previous_close,
            change=change,
            change_percent=change_percent,
            volume=_number(day.get("v")) if day else None,
            as_of=_timestamp(snapshot.get("updated")),
            open=_number(day.get("o")) if day else None,
        )


def _number(value) -> float | None:
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def _timestamp(value) -> datetime | None:
    try:
        return datetime.fromtimestamp(float(value) / 1_000_000_000, tz=timezone.utc)
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _interval(interval: str) -> tuple[int, str]:
    """Convert application intervals to Massive aggregate path components."""
    mapping = {"1m": (1, "minute"), "5m": (5, "minute"), "15m": (15, "minute"), "1h": (1, "hour"), "1d": (1, "day"), "1wk": (1, "week"), "1mo": (1, "month")}
    return mapping.get(interval, (1, "day"))
