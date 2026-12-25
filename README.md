# MarketPulse

MarketPulse is a market-data and portfolio-oriented web application. The current implementation uses Python's FastAPI, server-rendered Jinja templates, SQLAlchemy persistence configured by `DATABASE_URL`, and Redis for market caching and click-event queuing. SQLite remains the local default; PostgreSQL is supported for deployment. Its current scope is market discovery, quote/chart views, news, account sessions, and personal watchlists.

This README describes the `main` branch. See [docs](docs/README.md) for architecture, implementation, API, frontend, version-control, delivery, and roadmap documentation.

## Current features

- Dashboard with cached trending instruments and market news.
- Instrument search and quote pages, with normalized quote and historical candle/graph APIs.
- Provider orchestration and fallback for supported market data providers, including TradingView, yfinance, Massive, and Tiingo when configured.
- Market and instrument news routes backed by Finnhub integration.
- Local username/password and optional Google OAuth sign-in using signed sessions.
- Authenticated personal watchlists and interaction-based click tracking.
- Redis-backed market cache, refresh coordination, and queued click persistence.

Options chains, order execution, brokerage connections, forex and crypto product coverage, community posts/media, public portfolios, AI-generated analysis, and recommendation feeds are not implemented features of this branch. They are product directions described in the roadmap.

## Requirements

- Python 3.10 or newer (the source uses modern union type syntax).
- Redis available at `REDIS_URL` (defaults to `redis://localhost:6379`).
- API credentials for optional external providers. Market data availability depends on provider coverage, credentials, rate limits, and network access.

## Local setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirement.txt
$env:SECRET_KEY = "replace-with-a-random-local-secret"
uvicorn app.main:app --reload
```

Start Redis separately before launching the app. Configure `DATABASE_URL` to select the database; if it is omitted, local development uses `sqlite:///./marketpulse.db`. Set `DATABASE_URL` to the PostgreSQL connection URL before running `alembic upgrade head` against a new, empty PostgreSQL database. The initial migration creates the schema but does not import data from SQLite. Configure `REDIS_URL`, `SECRET_KEY`, `SESSION_COOKIE_SECURE`, `SESSION_SAME_SITE`, `SESSION_MAX_AGE`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`, `FINNHUB_API_KEY`, `ALPHA_VANTAGE_API_KEY`, `MASSIVE_API_KEY` (or `POLYGON_API_KEY`), and `TIINGO_API_KEY` as needed. Do not commit secrets. See [configuration notes](docs/technical.md#configuration).

Open `http://localhost:8000/`. FastAPI's interactive API schema is at `/docs`; the basic liveness endpoint is `/health`.

## Project layout

```text
app/       FastAPI application, routers, services, templates, static assets, persistence, cache
 tests/    Existing pytest suites
 docs/     Project and implementation documentation
```

## Verification

Run the existing suite with `pytest` when making a change. Provider-backed functionality may depend on local Redis and external service availability; see the test setup and individual tests for their requirements.

## Product direction

The planned community sequence is user profiles and search, then posts with trade snapshots, then opt-in public portfolios with user-controlled sharing. A React frontend redesign is planned on `react_frontend_migration`. Richer market analysis and later options, exchange, forex, and crypto support are also under consideration. These are plans, not current features; see the [roadmap](docs/roadmap.md).

## Financial notice

Market data and software outputs are informational. MarketPulse does not currently provide personalized or certified financial advice, and this repository does not establish that data is suitable for trading decisions.
