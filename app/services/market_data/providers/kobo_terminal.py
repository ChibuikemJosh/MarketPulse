"""Kobo Terminal adapter for Nigerian Exchange quotes."""

from datetime import date, datetime, timezone
import logging
import math

import httpx

from app.core import config
from app.services.market_data.base import MarketDataProvider
from app.services.market_data.models import Candle, Instrument, ProviderFailure, Quote
from app.services.market_data.providers.quota import ProviderQuotaLimiter
from app.services.market_data.providers.response import decode_provider_response
from app.services.market_data.providers.scope import is_nigerian

logger = logging.getLogger(__name__)


class KoboTerminalProvider(MarketDataProvider):
    """Fetch NGX daily quote snapshots from Kobo Terminal."""

    name = "kobo"
    base_url = "https://koboterminal.com/api/ngxdata/prices"

    def __init__(self, api_key: str = config.KOBO_API_KEY, redis=None, client: httpx.AsyncClient | None = None):
        self.api_key = api_key
        self.redis = redis
        self._client = client
        self._quota = ProviderQuotaLimiter(
            self.name,
            redis,
            (("month", config.PROVIDER_RATE_LIMITS["kobo_monthly"], 32 * 86400),),
        )

    def supports_instrument(self, instrument: Instrument) -> bool:
        return is_nigerian(instrument)

    async def historical_candles(self, instrument: Instrument, start: date, end: date, interval: str):
        if not is_nigerian(instrument):
            return ProviderFailure(self.name, "historical_candles", "Provider only supports NG equities", retryable=False)
        if not self.api_key:
            return ProviderFailure(self.name, "historical_candles", "API key not configured", retryable=False)
        return ProviderFailure(
            self.name,
            "historical_candles",
            "Historical candle downloads are not enabled for Kobo Terminal",
            retryable=False,
        )

    async def quote(self, instrument: Instrument) -> Quote | ProviderFailure:
        if not is_nigerian(instrument):
            return ProviderFailure(self.name, "quote", "Provider only supports NG equities", retryable=False)
        if not self.api_key:
            return ProviderFailure(self.name, "quote", "API key not configured", retryable=False)
        if not await self._quota.reserve():
            return ProviderFailure(self.name, "quote", "Kobo Terminal monthly request limit reached", retryable=False)

        ticker = instrument.provider_symbol(self.name)
        url = f"{self.base_url}/{ticker}"
        try:
            if self._client is not None:
                response = await self._client.get(url, headers={"X-API-Key": self.api_key})
            else:
                async with httpx.AsyncClient(timeout=config.PROVIDER_TIMEOUT_SECONDS) as client:
                    response = await client.get(url, headers={"X-API-Key": self.api_key})
        except httpx.HTTPError as error:
            logger.warning("Kobo Terminal request failed for %s: %s", instrument.symbol, type(error).__name__)
            return ProviderFailure(self.name, "quote", "Kobo Terminal request failed", retryable=True)

        payload = decode_provider_response(response, self.name, "quote")
        if isinstance(payload, ProviderFailure):
            return payload

        prices = payload.get("prices")
        if not isinstance(prices, list) or not prices:
            return ProviderFailure(self.name, "quote", "No prices returned by Kobo Terminal", retryable=False)

        latest = prices[-1]
        if not isinstance(latest, dict):
            return ProviderFailure(self.name, "quote", "Kobo Terminal returned an invalid price row", retryable=False)

        close = _number(latest.get("close_price"))
        if close is None or close <= 0:
            return ProviderFailure(self.name, "quote", "Kobo Terminal returned no closing price", retryable=False)

        previous_close = None
        if len(prices) > 1 and isinstance(prices[-2], dict):
            previous_close = _number(prices[-2].get("close_price"))
        change = close - previous_close if previous_close is not None else None
        change_percent = change / previous_close * 100 if change is not None and previous_close else None
        return Quote(
            symbol=instrument.symbol,
            price=close,
            previous_close=previous_close,
            change=change,
            change_percent=change_percent,
            volume=_number(latest.get("volume")),
            as_of=_date_time(latest.get("trade_date")),
            open=_number(latest.get("open_price")),
        )


def _number(value) -> float | None:
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def _date_time(value) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)
