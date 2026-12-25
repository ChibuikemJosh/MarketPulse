# Architecture

## Current system

`app/main.py` creates the FastAPI application, loads `app/.env` when present, checks database connectivity on startup, creates a shared Redis service and async HTTP client, builds the market-data orchestrator, loads an instrument registry, and starts market-cache refresh work. SQLAlchemy uses `DATABASE_URL`; Alembic owns schema creation and migration. Shutdown cancels the refresh task, flushes queued click events, and closes Redis and HTTP resources. The app mounts `app/static` and registers page, search, market, click, watchlist, data, news, and authentication routers.

```mermaid
flowchart TD
  Browser[Browser] -->|HTML forms and pages| FastAPI[FastAPI routers]
  Browser -->|JSON APIs| FastAPI
  FastAPI --> Jinja[Jinja templates and static assets]
  FastAPI --> Database[(DATABASE_URL: PostgreSQL or local SQLite)]
  FastAPI --> Redis[(Redis: cached market data and click queue)]
  FastAPI --> Orchestrator[Market data orchestrator]
  Orchestrator --> Providers[TradingView / scope-specific fallback providers]
  Providers --> NG[NGX: Kobo Terminal]
  Providers --> US[US: yfinance / Twelve Data / Massive]
  Providers --> Global[Other global: yfinance / Twelve Data / Tiingo]
  FastAPI --> Finnhub[Finnhub news integration]
```

The diagram reflects code wiring, not guaranteed provider availability. The TradingView adapter posts to an undocumented scanner endpoint for snapshot quotes; it does not supply historical candles, and endpoint reliability is unverified. Provider configuration and coverage vary. `app/services/market_data` contains normalized instrument and candle models, chart configuration, provider adapters, orchestration, and graph transforms. SQLAlchemy models and repositories under `app/database` provide dialect-independent persistence; apply Alembic migrations before running against a fresh database. Authentication is session-cookie based.

## Persistence and boundaries

`DATABASE_URL` selects the database for users, watchlists, and click events. Local development defaults to SQLite; deployments can use PostgreSQL. A newly provisioned database starts empty and is initialized by Alembic migrations; there is no automatic SQLite-to-PostgreSQL data copy. Redis is used for market cache/coordination and queued click work. A relational database is a natural source of truth for future users, portfolios, posts, follows, and engagement. Keep external market-provider integration behind service interfaces and expose stable API contracts to any future web or mobile clients.

Current code has no established job queue platform, object-storage upload path, community domain, trading execution subsystem, or formal deployment topology. Do not infer those capabilities from product ideas or dependencies listed in `requirement.txt`.

## Main code areas

- `app/routers`: HTTP routes and request-level dependencies.
- `app/services/market_data`: instrument resolution, adapters, normalization, orchestration, chart ranges and data conversion.
- `app/services/news.py`, `search.py`, `trends.py`, `clicks.py`: application services.
- `app/database`: SQLAlchemy engine/models/repositories; `migrations/` contains Alembic revisions.
- `app/cache`: Redis client, keys, locks.
- `app/templates`, `app/static`: Jinja pages, CSS, browser scripts/assets.
- `tests`: existing tests.
