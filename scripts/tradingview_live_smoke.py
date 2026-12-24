"""Opt-in live smoke test for configured TradingView scanner markets.

Run from the repository root with:
    python scripts\\tradingview_live_smoke.py

This contacts TradingView's undocumented scanner endpoint. It checks one
configured symbol per market and exits nonzero if the scanner or adapter fails.
"""

import asyncio
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / "app" / ".env", override=True)

from app.core import config
from app.services.market_data.models import ProviderFailure
from app.services.market_data.normalization import load_instrument_registry
from app.services.market_data.providers.kobo_terminal import KoboTerminalProvider
from app.services.market_data.providers.scope import is_nigerian, is_other_global, is_us_stock
from app.services.market_data.providers.twelve_data import TwelveDataProvider
from app.services.market_data.providers.tradingview import TradingViewProvider, _scan


def _finite_number(value) -> float | None:
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


async def _check_market(market: str, instrument) -> tuple[bool, bool]:
    qualified_symbol = instrument.provider_symbol("tradingview")
    ticker = qualified_symbol.rsplit(":", 1)[-1]

    try:
        row = await _scan(market, ticker)
    except Exception as error:
        print(f"SCANNER FAIL {market}/{instrument.symbol}: {type(error).__name__}: {error}")
        return False, False

    scanner_price = _finite_number(row.get("close")) if row else None
    scanner_ok = scanner_price is not None and scanner_price > 0
    if scanner_ok:
        print(f"SCANNER PASS {market}/{instrument.symbol}: close={scanner_price}")
    else:
        print(f"SCANNER FAIL {market}/{instrument.symbol}: no usable exact-ticker row; row={row}")

    try:
        quote = await TradingViewProvider().quote(instrument)
    except Exception as error:
        print(f"ADAPTER FAIL {market}/{instrument.symbol}: {type(error).__name__}: {error}")
        return scanner_ok, False

    if isinstance(quote, ProviderFailure):
        print(f"ADAPTER FAIL {market}/{instrument.symbol}: {quote.message}")
        return scanner_ok, False

    adapter_price = _finite_number(quote.price)
    scanner_change_percent = _finite_number(row.get("change")) if row else None
    scanner_change = _finite_number(row.get("change_abs")) if row else None
    scanner_previous_close = (
        scanner_price - scanner_change
        if scanner_price is not None and scanner_change is not None
        else None
    )
    adapter_ok = (
        scanner_ok
        and adapter_price is not None
        and adapter_price > 0
        and math.isclose(adapter_price, scanner_price, rel_tol=1e-6, abs_tol=1e-8)
    ) if scanner_price else None
    if scanner_change is not None:
        adapter_ok = adapter_ok and quote.change is not None and math.isclose(
            quote.change, scanner_change, rel_tol=1e-6, abs_tol=1e-8
        )
    if scanner_change_percent is not None:
        adapter_ok = adapter_ok and quote.change_percent is not None and math.isclose(
            quote.change_percent, scanner_change_percent, rel_tol=1e-6, abs_tol=1e-8
        )
    if scanner_previous_close is not None:
        adapter_ok = adapter_ok and quote.previous_close is not None and math.isclose(
            quote.previous_close, scanner_previous_close, rel_tol=1e-6, abs_tol=1e-8
        )
    if adapter_ok:
        print(
            f"ADAPTER PASS {market}/{instrument.symbol}: "
            f"price={adapter_price}, change={quote.change}, "
            f"change_percent={quote.change_percent}"
        )
    else:
        print(
            f"ADAPTER FAIL {market}/{instrument.symbol}: "
            f"adapter price={quote.price!r}, direct scanner close={scanner_price!r}"
        )
    return scanner_ok, adapter_ok if adapter_ok is not None else False


async def _check_optional_provider(label: str, provider, instrument) -> bool:
    try:
        quote = await provider.quote(instrument)
    except Exception as error:
        print(f"{label} FAIL {instrument.symbol}: {type(error).__name__}")
        return False
    if isinstance(quote, ProviderFailure):
        print(f"{label} FAIL {instrument.symbol}: {quote.message}")
        return False
    price = _finite_number(quote.price)
    if price is None or price <= 0:
        print(f"{label} FAIL {instrument.symbol}: unusable quote price")
        return False
    print(f"{label} PASS {instrument.symbol}: price={price}")
    return True


async def main() -> int:
    instruments = list(load_instrument_registry().values())
    samples = {}
    for instrument in instruments:
        if instrument.market:
            samples.setdefault(instrument.market, instrument)

    if not samples:
        print("No configured instruments with a market scope were found.")
        return 1

    scanner_failures = 0
    adapter_failures = 0
    for market, instrument in sorted(samples.items()):
        scanner_ok, adapter_ok = await _check_market(market, instrument)
        scanner_failures += not scanner_ok
        adapter_failures += not adapter_ok
        await asyncio.sleep(0.5)

    print(
        f"\nScopes checked: {len(samples)}; "
        f"scanner failures: {scanner_failures}; "
        f"adapter failures: {adapter_failures}"
    )

    optional_failures = 0
    nigeria_sample = next((item for item in instruments if is_nigerian(item)), None)
    us_sample = next((item for item in instruments if is_us_stock(item)), None)
    global_sample = next(
        (item for item in instruments if is_other_global(item) and item is not us_sample),
        None,
    )
    if config.KOBO_API_KEY and nigeria_sample:
        optional_failures += not await _check_optional_provider(
            "Kobo", KoboTerminalProvider(), nigeria_sample
        )
    else:
        print("Kobo SKIP: API key or configured NG instrument unavailable")
    if config.TWELVE_DATA_API_KEY:
        for label, instrument in (("Twelve Data US", us_sample), ("Twelve Data Global", global_sample)):
            if instrument is None:
                print(f"{label} SKIP: no matching configured instrument")
                continue
            optional_failures += not await _check_optional_provider(
                label, TwelveDataProvider(), instrument
            )
            await asyncio.sleep(1)
    else:
        print("Twelve Data SKIP: API key not configured")

    print(f"Optional provider failures: {optional_failures}")
    return int(scanner_failures > 0 or adapter_failures > 0 or optional_failures > 0)


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
