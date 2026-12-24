"""Provider routing scopes for market-data instruments."""

from app.services.market_data.models import Instrument


_US_EXCHANGES = {"AMEX", "ARCA", "BATS", "NASDAQ", "NYSE", "US"}


def is_nigerian(instrument: Instrument) -> bool:
    return (instrument.market or "").lower() == "nigeria" or (instrument.exchange or "").upper() == "NG"


def is_us_stock(instrument: Instrument) -> bool:
    return instrument.asset_type.lower() in {"stock", "equity"} and (
        (instrument.market or "").lower() == "america"
        or (instrument.exchange or "").upper() in _US_EXCHANGES
    )


def is_other_global(instrument: Instrument) -> bool:
    return not is_nigerian(instrument) and not is_us_stock(instrument)
