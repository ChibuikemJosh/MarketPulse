"""Construction of the configured market-data provider chain."""
import httpx

from app.core import config

from app.services.market_data.base import MarketDataProvider

from app.services.market_data.providers.massive import MassiveProvider
from app.services.market_data.providers.kobo_terminal import KoboTerminalProvider
from app.services.market_data.providers.tiingo import TiingoProvider
from app.services.market_data.providers.twelve_data import TwelveDataProvider
from app.services.market_data.providers.tradingview import TradingViewProvider
from app.services.market_data.providers.yfinance import YFinanceProvider

def build_default_providers(redis=None, client : httpx.AsyncClient | None = None) -> list[MarketDataProvider]:
    """Build providers in the requested historical/live fallback order."""
    candidates: dict[str, MarketDataProvider] = {
        "tradingview": TradingViewProvider(),
        "yfinance": YFinanceProvider(),
        "kobo": KoboTerminalProvider(config.KOBO_API_KEY, redis=redis, client=client),
        "twelve_data": TwelveDataProvider(config.TWELVE_DATA_API_KEY, redis=redis, client=client),
        "massive": MassiveProvider(config.MASSIVE_API_KEY, redis=redis, client=client),
        "tiingo": TiingoProvider(config.TIINGO_API_KEY, redis=redis, client=client),
    }
    return [provider for name, provider in candidates.items() if config.PROVIDER_ENABLED.get(name, False)]