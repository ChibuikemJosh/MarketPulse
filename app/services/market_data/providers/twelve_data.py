"""Twelve Data adapter for global quotes and historical candles."""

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

_INTERVALS = {
    "1m": "1min",
    "5m": "5min",
    "15m": "15min",
    "1h": "1h",
    "1d": "1day",
    "1wk": "1week",
    "1mo": "1month",
}


class TwelveDataProvider(MarketDataProvider):
    """Fetch market quotes and time series from Twelve Data."""

    name = "twelve_data"
    base_url = "https://api.twelvedata.com"

    def __init__(self, api_key: str = config.TWELVE_DATA_API_KEY, redis=None, client: httpx.AsyncClient | None = None):
        self.api_key = api_key
        self.redis = redis
        self._client = client
        self._quota = ProviderQuotaLimiter(
            self.name,
            redis,
            (
                ("minute", config.PROVIDER_RATE_LIMITS["twelve_data_per_minute"], 70),
                ("day", config.PROVIDER_RATE_LIMITS["twelve_data_daily"], 86460),
            ),
        )

    def supports_instrument(self, instrument: Instrument) -> bool:
        return not is_nigerian(instrument)

    async def quote(self, instrument: Instrument) -> Quote | ProviderFailure:
        if is_nigerian(instrument):
            return ProviderFailure(self.name, "quote", "Provider does not cover NG equities", retryable=False)
        if not self.api_key:
            return ProviderFailure(self.name, "quote", "API key not configured", retryable=False)
        if not await self._quota.reserve():
            return ProviderFailure(self.name, "quote", "Twelve Data local request limit reached", retryable=False, status_code=429)

        payload = await self._get_json(
            "/quote",
            {"symbol": instrument.provider_symbol(self.name), "apikey": self.api_key},
            "quote",
            instrument,
        )
        if isinstance(payload, ProviderFailure):
            return payload

        close = _number(payload.get("close"))
        if close is None or close <= 0:
            return ProviderFailure(self.name, "quote", "Twelve Data returned no closing price", retryable=False)
        previous_close = _number(payload.get("previous_close"))
        return Quote(
            symbol=instrument.symbol,
            price=close,
            previous_close=previous_close,
            change=_number(payload.get("change")),
            change_percent=_number(payload.get("percent_change")),
            volume=_number(payload.get("volume")),
            as_of=_date_time(payload.get("datetime")),
            open=_number(payload.get("open")),
        )

    async def historical_candles(
        self,
        instrument: Instrument,
        start: date,
        end: date,
        interval: str,
    ) -> list[Candle] | ProviderFailure:
        if is_nigerian(instrument):
            return ProviderFailure(self.name, "historical_candles", "Provider does not cover NG equities", retryable=False)
        if not self.api_key:
            return ProviderFailure(self.name, "historical_candles", "API key not configured", retryable=False)
        selected_interval = _INTERVALS.get(interval)
        if selected_interval is None:
            return ProviderFailure(self.name, "historical_candles", f"Unsupported interval: {interval}", retryable=False)
        if not await self._quota.reserve():
            return ProviderFailure(self.name, "historical_candles", "Twelve Data local request limit reached", retryable=False, status_code=429)

        payload = await self._get_json(
            "/time_series",
            {
                "symbol": instrument.provider_symbol(self.name),
                "interval": selected_interval,
                "start_date": start.isoformat(),
                "end_date": end.isoformat(),
                "order": "ASC",
                "timezone": "UTC",
                "apikey": self.api_key,
            },
            "historical_candles",
            instrument,
        )
        if isinstance(payload, ProviderFailure):
            return payload

        values = payload.get("values")
        if not isinstance(values, list):
            return ProviderFailure(self.name, "historical_candles", "Twelve Data returned no candle values", retryable=False)

        candles = []
        for item in values:
            if not isinstance(item, dict):
                return ProviderFailure(self.name, "historical_candles", "Twelve Data returned an invalid candle", retryable=False)
            timestamp = _date_time(item.get("datetime"))
            if timestamp is None:
                return ProviderFailure(self.name, "historical_candles", "Twelve Data returned an invalid candle timestamp", retryable=False)
            candles.append(Candle(
                timestamp=timestamp,
                open=_number(item.get("open")),
                high=_number(item.get("high")),
                low=_number(item.get("low")),
                close=_number(item.get("close")),
                volume=_number(item.get("volume")),
            ))
        return candles or ProviderFailure(self.name, "historical_candles", "No candles returned", retryable=False)

    async def _get_json(self, path: str, params: dict, operation: str, instrument: Instrument):
        try:
            if self._client is not None:
                response = await self._client.get(f"{self.base_url}{path}", params=params)
            else:
                async with httpx.AsyncClient(timeout=config.PROVIDER_TIMEOUT_SECONDS) as client:
                    response = await client.get(f"{self.base_url}{path}", params=params)
        except httpx.HTTPError as error:
            logger.warning("Twelve Data request failed for %s: %s", instrument.symbol, type(error).__name__)
            return ProviderFailure(self.name, operation, "Twelve Data request failed", retryable=True)
        return decode_provider_response(response, self.name, operation)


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
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)
