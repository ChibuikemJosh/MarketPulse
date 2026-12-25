# Technical guide

## Runtime

Run from the repository root with Python 3.10+ and Redis available. Install `requirement.txt`, set a non-empty `SECRET_KEY`, then start `uvicorn app.main:app --reload`. SQLAlchemy now uses `DATABASE_URL` for persistence. With no value configured it defaults to `sqlite:///./marketpulse.db` for local development; PostgreSQL URLs (`postgres://`, `postgresql://`) are normalized to psycopg. Apply the schema with `alembic upgrade head`. PostgreSQL begins empty; the migration does not import SQLite records.

## Configuration

Settings are read from environment variables in `app/core/config.py`. `app/main.py` attempts to load `app/.env` with override enabled. Supported settings include `DATABASE_URL`, `REDIS_URL`, `SECRET_KEY`, `SESSION_COOKIE_SECURE`, `SESSION_SAME_SITE`, `SESSION_MAX_AGE`, Google OAuth credentials/redirect URI, and provider API keys (`FINNHUB_API_KEY`, `ALPHA_VANTAGE_API_KEY`, `MASSIVE_API_KEY`/`POLYGON_API_KEY`, `TIINGO_API_KEY`, `KOBO_API_KEY`, `TWELVE_DATA_API_KEY`). Never put real credentials in source control. For production, supply a strong secret and set secure cookie behavior behind HTTPS.

Provider flags, timeouts, retries, rate limits, and cache lifetimes are configured in this module. TradingView and yfinance are enabled by default; Kobo Terminal, Twelve Data, Massive, and Tiingo are enabled when their keys are present. The fallback sequence is scope-specific: NGX uses TradingView then Kobo Terminal; US equities use TradingView, yfinance, Twelve Data, then Massive; other global instruments use TradingView, yfinance, Twelve Data, then Tiingo. Twelve Data requests are capped locally at 8 per minute and 780 per UTC day; Redis shares those quota counters across workers when configured. Kobo Terminal requests are capped at 3,000 per UTC month. Its free plan may return only the latest session, in which case previous-close and change values remain unavailable. Actual availability, coverage, freshness, free-tier rules, and permitted use are provider-specific.

Run `python scripts/tradingview_live_smoke.py` from the repository root for an opt-in live check. It uses configured instruments and checks Kobo/Twelve Data only when their API keys are set; live calls consume provider quota.

## Render database migrations

When deploying to Render, set the web service's pre-deploy command to `alembic upgrade head`. This applies pending schema migrations against the service's `DATABASE_URL` before the new application version receives traffic. For a database that is already deployed without tables, run `alembic upgrade head` once from the Render Shell for that web service, then redeploy or restart the app. Verify with `alembic current`; it should report the latest migration revision. Do not run `Base.metadata.create_all()` or point this command at a production database unless that is the intended `DATABASE_URL`.

## Data lifecycle

At startup, `init_db()` checks database connectivity only. Alembic owns schema changes; apply migrations explicitly before launching a fresh environment. The initial revision creates users, watchlists, and clicks. Market data and trending state are served through Redis and market-data services. Click interactions are queued through Redis and flushed during shutdown. External-provider errors are modeled by the market-data layer; quote and candle endpoints return a JSON error envelope when a provider failure is represented there. Inspect provider integration before assuming exact freshness, completeness, or service guarantees.

## Security and operations notes

Authentication uses signed Starlette sessions. Local passwords are hashed through `app/core/security.py`; Google OAuth is optional. Watchlist routes require an authenticated session, while search and click recording permit anonymous users. Validate deployment proxy/TLS/session settings and review rate limiting, CSRF protections for cookie-authenticated state changes, secret rotation, backups, and privacy/retention before operating a public community service.

No supported production deployment recipe or CI/CD workflow is currently checked in. See [CI/CD](ci-cd.md). Run automated tests with `pytest`; the live market-data smoke script makes opt-in requests and may consume provider quota.
