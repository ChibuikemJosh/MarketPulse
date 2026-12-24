"""Contract tests for the direct TradingView scanner adapter.

These tests mock HTTP and make no claim that TradingView's undocumented endpoint
is currently reachable. See docs/technical.md for the live-verification caveat.
"""

from datetime import date

import httpx
import pytest

from app.services.market_data.models import Instrument, ProviderFailure, Quote
from app.services.market_data.providers import tradingview


class FakeResponse:
    def __init__(self, payload=None, error: Exception | None = None):
        self.payload = payload or {}
        self.error = error

    def raise_for_status(self):
        if self.error:
            raise self.error

    def json(self):
        return self.payload


class FakeClient:
    def __init__(self, response):
        self.response = response
        self.calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    async def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.response


@pytest.mark.asyncio
async def test_scan_sends_expected_request_and_exact_matches(monkeypatch):
    columns = tradingview._COLUMNS
    response = FakeResponse({"data": [
        {"d": ["AAPL.US", 1, 2, 0.5, 1.5, 100, 1, 0.1]},
        {"d": ["AAPL", 180, 185, 179, 184, 1000, 2.2, 4]},
    ]})
    client = FakeClient(response)
    monkeypatch.setattr(tradingview.httpx, "AsyncClient", lambda **_: client)

    row = await tradingview._scan("america", "AAPL")

    assert row == dict(zip(columns, ["AAPL", 180, 185, 179, 184, 1000, 2.2, 4]))
    url, kwargs = client.calls[0]
    assert url == "https://scanner.tradingview.com/america/scan"
    assert kwargs["json"]["filter"] == [
        {"left": "name", "operation": "equal", "right": "AAPL"}
    ]
    assert kwargs["json"]["columns"] == columns
    assert kwargs["headers"]["Origin"] == "https://www.tradingview.com"


@pytest.mark.asyncio
async def test_scan_returns_none_when_exact_ticker_is_missing(monkeypatch):
    client = FakeClient(FakeResponse({"data": [{"d": ["AAPL.US", 1, 2, 0.5, 1.5, 100, 1, 0.1]}]}))
    monkeypatch.setattr(tradingview.httpx, "AsyncClient", lambda **_: client)
    assert await tradingview._scan("america", "AAPL") is None


@pytest.mark.asyncio
async def test_quote_maps_snapshot_values_using_unqualified_ticker(monkeypatch):
    async def fake_scan(market, ticker):
        assert market == "america"
        assert ticker == "AAPL"
        return {"close": "184", "change": "2", "change_abs": "4"}

    monkeypatch.setattr(tradingview, "_scan", fake_scan)
    result = await tradingview.TradingViewProvider().quote(
        Instrument("AAPL", exchange="US", provider_symbols={"tradingview": "NASDAQ:AAPL"})
    )
    assert result == Quote("AAPL", price=184, previous_close=180, change=4, change_percent=2)


@pytest.mark.asyncio
async def test_quote_returns_non_retryable_failure_for_unmapped_market():
    result = await tradingview.TradingViewProvider().quote(Instrument("ABC", exchange="XX"))
    assert isinstance(result, ProviderFailure)
    assert result.retryable is False
    assert "No TradingView market mapping" in result.message


@pytest.mark.asyncio
async def test_quote_wraps_http_errors_as_retryable_provider_failures(monkeypatch):
    async def failed_scan(*_):
        raise httpx.ConnectError("scanner unavailable")

    monkeypatch.setattr(tradingview, "_scan", failed_scan)
    result = await tradingview.TradingViewProvider().quote(
        Instrument("AAPL", exchange="US", market="america")
    )
    assert isinstance(result, ProviderFailure)
    assert result.retryable is True
    assert "scanner unavailable" in result.message


@pytest.mark.asyncio
async def test_historical_candles_are_explicitly_unsupported():
    result = await tradingview.TradingViewProvider().historical_candles(
        Instrument("AAPL"), date(2026, 1, 1), date(2026, 1, 2), "1d"
    )
    assert isinstance(result, ProviderFailure)
    assert result.retryable is False
    assert "does not provide historical" in result.message
