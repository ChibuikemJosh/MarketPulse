"""TradingView screener adapter for configured market snapshots."""

import logging
from datetime import date

import httpx

from app.services.market_data.base import MarketDataProvider
from app.services.market_data.models import Candle, Instrument, ProviderFailure, Quote

logger = logging.getLogger(__name__)

_SCANNER_URL = "https://scanner.tradingview.com/{market}/scan"
_COLUMNS = ["name", "open", "high", "low", "close", "volume", "change", "change_abs"]
_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Origin": "https://www.tradingview.com",
    "Referer": "https://www.tradingview.com/",
}


async def _scan(market: str, ticker: str) -> dict | None:
    """Query the TradingView scanner endpoint directly for a specific ticker."""
    payload = {
        "filter": [{"left": "name", "operation": "equal", "right": ticker}],
        "options": {"lang": "en"},
        "symbols": {"query": {"types": []}, "tickers": []},
        "columns": _COLUMNS,
        "range": [0, 50],
    }

    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.post(
            _SCANNER_URL.format(market=market),
            json=payload,
            headers=_HEADERS,
        )
        response.raise_for_status()
        data = response.json().get("data", [])

    # Match exact ticker name (since 'equal' can match prefixes on some exchanges)
    matches = [
        dict(zip(_COLUMNS, item["d"]))
        for item in data
        if item.get("d") and item["d"][0] == ticker
    ]
    return matches[-1] if matches else None


class TradingViewProvider(MarketDataProvider):
    """Use TradingView screener snapshots where market configuration supports it."""

    name = "tradingview"

    async def historical_candles(self, instrument: Instrument, start: date, end: date, interval: str):
        return ProviderFailure(
            self.name,
            "historical_candles",
            "Screener does not provide historical candle downloads",
            retryable=False,
        )

    async def quote(self, instrument: Instrument):
        market = instrument.market or _market_from_exchange(instrument.exchange)
        ticker = instrument.provider_symbol(self.name).rsplit(":", 1)[-1]
        if not market:
            return ProviderFailure(self.name, "quote", "No TradingView market mapping", retryable=False)
        try:
            row = await _scan(market, ticker)
            if row is None:
                return ProviderFailure(self.name, "quote", "Symbol was not returned by screener", retryable=False)
            close = _number(row.get("close"))
            change_percent = _number(row.get("change"))
            change = _number(row.get("change_abs"))
            previous_close = close - change if close is not None and change is not None else None
            if change is None and close is not None and change_percent is not None:
                previous_close = close / (1 + change_percent / 100) if change_percent != -100 else None
                change = close - previous_close if previous_close is not None else None
            return Quote(
                symbol=instrument.symbol,
                price=close,
                previous_close=previous_close,
                change=change,
                change_percent=change_percent,
            )
        except Exception as error:
            logger.warning("TradingView screener request failed for %s", instrument.symbol, exc_info=True)
            return ProviderFailure(self.name, "quote", str(error), retryable=True)


def _number(value) -> float | None:
    """Convert numeric values while preserving missing data."""
    try:
        number = float(value)
        return number if number == number else None
    except (TypeError, ValueError):
        return None


def _market_from_exchange(exchange: str | None) -> str | None:
    """Map common exchange groups to TradingView screener markets."""
    return {"US": "america", "CA": "canada", "NG": "nigeria", "GB": "uk", "DE": "germany", "DK": "denmark"}.get(exchange or "")
