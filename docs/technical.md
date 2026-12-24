# Technical guide

## Runtime

Run from the repository root with Python 3.10+ and Redis available. Install `requirement.txt`, set a non-empty `SECRET_KEY`, then start `uvicorn app.main:app --reload`. Persistence currently uses SQLite through `DB_PATH`; despite being present in configuration, `DATABASE_URL` is not yet wired to the repositories. PostgreSQL support and schema migrations are planned and must be verified before setting the deployed app to PostgreSQL.

## Configuration

Settings are read from environment variables in `app/core/config.py`. `app/main.py` attempts to load `app/.env` with override enabled. Supported settings include `REDIS_URL`, `DATABASE_URL` (not currently used by persistence), `DB_PATH`, `SECRET_KEY`, `SESSION_COOKIE_SECURE`, `SESSION_SAME_SITE`, `SESSION_MAX_AGE`, Google OAuth credentials/redirect URI, and provider API keys (`FINNHUB_API_KEY`, `ALPHA_VANTAGE_API_KEY`, `MASSIVE_API_KEY`/`POLYGON_API_KEY`, `TIINGO_API_KEY`). Never put real credentials in source control. For production, supply a strong secret and set secure cookie behavior behind HTTPS.

Provider flags, timeouts, retries, rate limits, and cache lifetimes are configured in this module. TradingView and yfinance are enabled by default in the current configuration; Massive and Tiingo are enabled when their keys are present. TradingView uses a direct HTTPX request to a TradingView scanner endpoint in `providers/tradingview.py`; it returns snapshot quotes only, not historical candles. This endpoint is unofficial/undocumented and its continued availability, response schema, and permitted use have not been established by this repository. Treat it as unverified until adapter tests and live checks pass.

## Data lifecycle

At startup, `init_db()` creates/updates basic SQLite tables. Market data and trending state are served through Redis and market-data services. Click interactions are queued through Redis and flushed during shutdown. External-provider errors are modeled by the market-data layer; quote and candle endpoints return a JSON error envelope when a provider failure is represented there. Inspect provider integration before assuming exact freshness, completeness, or service guarantees.

## Security and operations notes

Authentication uses signed Starlette sessions. Local passwords are hashed through `app/core/security.py`; Google OAuth is optional. Watchlist routes require an authenticated session, while search and click recording permit anonymous users. Validate deployment proxy/TLS/session settings and review rate limiting, CSRF protections for cookie-authenticated state changes, secret rotation, backups, and privacy/retention before operating a public community service.

No supported production deployment recipe or CI/CD workflow is currently checked in. See [CI/CD](ci-cd.md). Existing test suite is invoked with `pytest`; this document does not claim that tests were executed for this documentation change.
