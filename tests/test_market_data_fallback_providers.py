from datetime import date, datetime, timezone

import pytest

from app.core import config
from app.services.market_data.models import Instrument, ProviderFailure, Quote
from app.services.market_data.orchestrator import MarketDataOrchestrator
from app.services.market_data.providers.factory import build_default_providers
from app.services.market_data.providers.kobo_terminal import KoboTerminalProvider
from app.services.market_data.providers.massive import MassiveProvider
from app.services.market_data.providers.tiingo import TiingoProvider
from app.services.market_data.providers.twelve_data import TwelveDataProvider


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self.payload = payload
        self.status_code = status_code

    def json(self):
        return self.payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class FakeClient:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    async def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.responses.pop(0)


@pytest.mark.asyncio
async def test_kobo_quote_maps_latest_and_previous_ngx_sessions():
    client = FakeClient(FakeResponse({"prices": [
        {"trade_date": "2026-12-22", "close_price": "100", "volume": "1200"},
        {"trade_date": "2026-12-23", "open_price": "102", "close_price": "105", "volume": "1500"},
    ]}))
    instrument = Instrument(
        "GTCO.LG",
        exchange="NSENG",
        market="nigeria",
        provider_symbols={"kobo": "GTCO"},
    )

    result = await KoboTerminalProvider("kobo-key", client=client).quote(instrument)

    assert result == Quote(
        "GTCO.LG",
        price=105,
        previous_close=100,
        change=5,
        change_percent=5,
        volume=1500,
        as_of=datetime(2026, 12, 23, tzinfo=timezone.utc),
        open=102,
    )
    url, kwargs = client.calls[0]
    assert url == "https://koboterminal.com/api/ngxdata/prices/GTCO"
    assert kwargs["headers"] == {"X-API-Key": "kobo-key"}


@pytest.mark.asyncio
async def test_kobo_missing_key_and_non_ng_scope_fail_without_request():
    client = FakeClient()
    provider = KoboTerminalProvider("", client=client)

    missing_key = await provider.quote(Instrument("GTCO", exchange="NG"))
    wrong_scope = await KoboTerminalProvider("key", client=client).quote(Instrument("AAPL", market="america"))

    assert isinstance(missing_key, ProviderFailure)
    assert missing_key.message == "API key not configured"
    assert missing_key.retryable is False
    assert isinstance(wrong_scope, ProviderFailure)
    assert wrong_scope.retryable is False
    assert client.calls == []


@pytest.mark.asyncio
async def test_kobo_single_session_quote_keeps_previous_close_unavailable():
    client = FakeClient(FakeResponse({"prices": [
        {"trade_date": "2026-12-23", "open_price": "102", "close_price": "105", "volume": "1500"},
    ]}))

    result = await KoboTerminalProvider("kobo-key", client=client).quote(
        Instrument("GTCO.LG", exchange="NG")
    )

    assert isinstance(result, Quote)
    assert result.open == 102
    assert result.price == 105
    assert result.previous_close is None
    assert result.change is None
    assert result.change_percent is None


@pytest.mark.asyncio
async def test_twelve_data_quote_maps_normalized_fields():
    client = FakeClient(FakeResponse({
        "close": "205.5",
        "previous_close": "200",
        "change": "5.5",
        "percent_change": "2.75",
        "volume": "500",
        "datetime": "2026-12-23",
    }))
    provider = TwelveDataProvider("twelve-key", client=client)

    result = await provider.quote(Instrument("AAPL", market="america"))

    assert result == Quote(
        "AAPL",
        price=205.5,
        previous_close=200,
        change=5.5,
        change_percent=2.75,
        volume=500,
        as_of=datetime(2026, 12, 23, tzinfo=timezone.utc),
    )
    url, kwargs = client.calls[0]
    assert url == "https://api.twelvedata.com/quote"
    assert kwargs["params"] == {"symbol": "AAPL", "apikey": "twelve-key"}


@pytest.mark.asyncio
async def test_twelve_data_missing_key_returns_provider_failure_without_request():
    client = FakeClient()
    result = await TwelveDataProvider("", client=client).quote(
        Instrument("AAPL", market="america")
    )

    assert isinstance(result, ProviderFailure)
    assert result.message == "API key not configured"
    assert result.retryable is False
    assert client.calls == []


@pytest.mark.asyncio
async def test_massive_quote_uses_snapshot_and_previous_day_fields():
    client = FakeClient(FakeResponse({"status": "OK", "ticker": {
        "day": {"o": 102, "c": 105, "v": 1500},
        "prevDay": {"c": 100},
        "lastTrade": {"p": 105},
        "todaysChange": 5,
        "todaysChangePerc": 5,
        "updated": 1_798_000_000_000_000_000,
    }}))

    result = await MassiveProvider("massive-key", client=client).quote(
        Instrument("AAPL", exchange="NASDAQ", market="america")
    )

    assert isinstance(result, Quote)
    assert (result.price, result.open, result.previous_close, result.change, result.change_percent) == (
        105, 102, 100, 5, 5
    )
    assert result.volume == 1500
    assert client.calls[0][0].endswith("/v2/snapshot/locale/us/markets/stocks/tickers/AAPL")


@pytest.mark.asyncio
async def test_tiingo_quote_uses_recent_daily_candles():
    client = FakeClient(FakeResponse([
        {"date": "2026-12-22T00:00:00Z", "open": 98, "high": 101, "low": 97, "close": 100, "volume": 1000},
        {"date": "2026-12-23T00:00:00Z", "open": 102, "high": 106, "low": 101, "close": 105, "volume": 1500},
    ]))

    result = await TiingoProvider("tiingo-key", client=client).quote(
        Instrument("SAP.DE", market="germany", provider_symbols={"tiingo": "SAP-DE"})
    )

    assert isinstance(result, Quote)
    assert (result.price, result.open, result.previous_close, result.change, result.change_percent) == (
        105, 102, 100, 5, 5
    )
    assert result.volume == 1500


@pytest.mark.asyncio
async def test_twelve_data_historical_candles_map_time_series_rows():
    client = FakeClient(FakeResponse({"values": [
        {
            "datetime": "2026-12-22 00:00:00",
            "open": "10",
            "high": "12",
            "low": "9",
            "close": "11",
            "volume": "100",
        },
    ]}))
    provider = TwelveDataProvider("twelve-key", client=client)

    result = await provider.historical_candles(
        Instrument("AAPL", market="america"),
        date(2026, 12, 22),
        date(2026, 12, 23),
        "1d",
    )

    assert len(result) == 1
    assert result[0].timestamp == datetime(2026, 12, 22, tzinfo=timezone.utc)
    assert (result[0].open, result[0].high, result[0].low, result[0].close, result[0].volume) == (
        10, 12, 9, 11, 100
    )
    assert client.calls[0][1]["params"]["interval"] == "1day"
    assert client.calls[0][1]["params"]["timezone"] == "UTC"


@pytest.mark.asyncio
async def test_twelve_data_429_is_not_retried_and_opens_local_circuit(monkeypatch):
    client = FakeClient(FakeResponse({"message": "rate limited"}, status_code=429))
    provider = TwelveDataProvider("twelve-key", client=client)
    monkeypatch.setattr(config, "PROVIDER_RETRY_COUNT", 5)
    orchestrator = MarketDataOrchestrator([provider])
    instrument = Instrument("AAPL", market="america")

    result = await orchestrator.quote(instrument)
    second_result = await orchestrator.quote(instrument)

    assert isinstance(result, ProviderFailure)
    assert len(client.calls) == 1
    assert isinstance(second_result, ProviderFailure)
    assert len(client.calls) == 1
    assert provider.name in orchestrator._open_until


@pytest.mark.asyncio
async def test_twelve_data_payload_rate_limit_is_classified_as_http_429():
    client = FakeClient(FakeResponse({
        "status": "error",
        "code": 429,
        "message": "Rate limit reached",
    }))

    result = await TwelveDataProvider("twelve-key", client=client).quote(
        Instrument("AAPL", market="america")
    )

    assert isinstance(result, ProviderFailure)
    assert result.status_code == 429
    assert result.retryable is True


@pytest.mark.asyncio
async def test_twelve_data_local_rate_limit_blocks_without_another_request(monkeypatch):
    monkeypatch.setitem(config.PROVIDER_RATE_LIMITS, "twelve_data_per_minute", 1)
    client = FakeClient(
        FakeResponse({"close": "11", "previous_close": "10"}),
        FakeResponse({"close": "12", "previous_close": "11"}),
    )
    provider = TwelveDataProvider("twelve-key", client=client)
    instrument = Instrument("AAPL", market="america")

    first = await provider.quote(instrument)
    second = await provider.quote(instrument)

    assert isinstance(first, Quote)
    assert isinstance(second, ProviderFailure)
    assert second.retryable is False
    assert len(client.calls) == 1


def test_factory_routes_providers_in_the_requested_scope_order(monkeypatch):
    monkeypatch.setattr(config, "PROVIDER_ENABLED", {
        "tradingview": True,
        "yfinance": True,
        "kobo": True,
        "twelve_data": True,
        "massive": True,
        "tiingo": True,
    })
    providers = build_default_providers(client=FakeClient())

    def names_for(instrument):
        return [
            provider.name
            for provider in providers
            if provider.supports_instrument(instrument)
        ]

    assert names_for(Instrument("GTCO.LG", exchange="NSENG", market="nigeria")) == [
        "tradingview", "kobo"
    ]
    assert names_for(Instrument("AAPL", exchange="NASDAQ", market="america")) == [
        "tradingview", "yfinance", "twelve_data", "massive"
    ]
    assert names_for(Instrument("SAP.DE", exchange="XETR", market="germany")) == [
        "tradingview", "yfinance", "twelve_data", "tiingo"
    ]
