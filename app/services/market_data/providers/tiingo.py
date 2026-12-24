"""Tiingo REST adapter for end-of-day historical candles."""

from datetime import date, datetime, timedelta, timezone
import logging

import httpx

from app.core import config
from app.services.market_data.base import MarketDataProvider
from app.services.market_data.models import Candle, Instrument, ProviderFailure, Quote
from app.services.market_data.providers.scope import is_other_global

logger = logging.getLogger(__name__)


class TiingoProvider(MarketDataProvider):
    """Fetch Tiingo daily candles when a token is configured."""

    name = "tiingo"
    base_url = "https://api.tiingo.com"

    def supports_instrument(self, instrument: Instrument) -> bool:
        return is_other_global(instrument)

    def __init__(self, api_key: str = config.TIINGO_API_KEY, redis=None, client: httpx.AsyncClient | None = None):
        self.api_key = api_key
        self.redis = redis
        self._client = client if client else httpx.AsyncClient(timeout=config.PROVIDER_TIMEOUT_SECONDS)

    async def historical_candles(self, instrument, start: date, end: date, interval: str):
        if not self.api_key:
            return ProviderFailure(self.name, "historical_candles", "Provider is disabled", retryable=False)
        if self.redis is not None:
            period = datetime.now(timezone.utc).strftime("%Y%m%d")
            if not await self.redis.reserve_provider_quota(self.name, period, 500, 86400):
                return ProviderFailure(self.name, "historical_candles", "Tiingo request quota exhausted", retryable=False, status_code=429)
        if interval not in {"1d", "1wk", "1mo"}:
            return ProviderFailure(self.name, "historical_candles", "Tiingo adapter supports daily intervals only", retryable=False)
        url = f"{self.base_url}/tiingo/daily/{instrument.provider_symbol(self.name)}/prices"
        try:
            response = await self._client.get(url, params={"startDate": start.isoformat(), "endDate": end.isoformat(), "token": self.api_key})
            if response.status_code in {429, 500, 502, 503, 504}:
                return ProviderFailure(self.name, "historical_candles", response.text, retryable=True, status_code=response.status_code)
            response.raise_for_status()
            candles = [Candle(
                timestamp=datetime.fromisoformat(item["date"].replace("Z", "+00:00")).astimezone(timezone.utc),
                open=item.get("adjOpen", item.get("open")), high=item.get("adjHigh", item.get("high")),
                low=item.get("adjLow", item.get("low")), close=item.get("adjClose", item.get("close")), volume=item.get("volume"),
            ) for item in response.json()]
            return candles or ProviderFailure(self.name, "historical_candles", "No candles returned", retryable=False)
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
            logger.debug("Tiingo historical request failed for %s: %s", instrument.symbol, error)
            return ProviderFailure(
                self.name,
                "historical_candles",
                "provider_data_unavailable",
                retryable=False,
                details={"reason": "historical_data_unavailable"},
            )

    async def quote(self, instrument):
        end = datetime.now(timezone.utc).date()
        start = end - timedelta(days=14)
        result = await self.historical_candles(instrument, start, end, "1d")
        if isinstance(result, ProviderFailure):
            return ProviderFailure(self.name, "quote", result.message, retryable=result.retryable, status_code=result.status_code)
        if not result or result[-1].close is None or result[-1].close <= 0:
            return ProviderFailure(self.name, "quote", "Tiingo returned no usable quote", retryable=False)

        latest = result[-1]
        previous_close = result[-2].close if len(result) > 1 else None
        change = latest.close - previous_close if previous_close is not None else None
        change_percent = change / previous_close * 100 if change is not None and previous_close else None
        return Quote(
            symbol=instrument.symbol,
            price=latest.close,
            previous_close=previous_close,
            change=change,
            change_percent=change_percent,
            volume=latest.volume,
            as_of=latest.timestamp,
            open=latest.open,
        )
