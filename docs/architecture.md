# Architecture

## Current system

`app/main.py` creates the FastAPI application, loads `app/.env` when present, initializes SQLite on startup, creates a shared Redis service and async HTTP client, builds the market-data orchestrator, loads an instrument registry, and starts market-cache refresh work. Shutdown cancels the refresh task, flushes queued click events, and closes Redis and HTTP resources. The app mounts `app/static` and registers page, search, market, click, watchlist, data, news, and authentication routers.

```mermaid
flowchart TD
  Browser[Browser] -->|HTML forms and pages| FastAPI[FastAPI routers]
  Browser -->|JSON APIs| FastAPI
  FastAPI --> Jinja[Jinja templates and static assets]
  FastAPI --> SQLite[(SQLite: users, watchlists, clicks)]
  FastAPI --> Redis[(Redis: cached market data and click queue)]
  FastAPI --> Orchestrator[Market data orchestrator]
  Orchestrator --> Providers[TradingView / scope-specific fallback providers]
  Providers --> NG[NGX: Kobo Terminal]
  Providers --> US[US: yfinance / Twelve Data / Massive]
  Providers --> Global[Other global: yfinance / Twelve Data / Tiingo]
  FastAPI --> Finnhub[Finnhub news integration]
```

The diagram reflects code wiring, not guaranteed provider availability. The TradingView adapter posts to an undocumented scanner endpoint for snapshot quotes; it does not supply historical candles, and endpoint reliability is unverified. Provider configuration and coverage vary. `app/services/market_data` contains normalized instrument and candle models, chart configuration, provider adapters, orchestration, and graph transforms. Repositories under `app/database/repositories` currently use SQLite-specific SQL. `DATABASE_URL` is not yet used. Authentication is session-cookie based.

## Persistence and boundaries

SQLite currently stores users, watchlists, and click events. Redis is used for market cache/coordination and queued click work. A relational database is a natural source of truth for future users, portfolios, posts, follows, and engagement. Keep external market-provider integration behind service interfaces and expose stable API contracts to any future web or mobile clients.

Current code has no established job queue platform, object-storage upload path, community domain, trading execution subsystem, or formal deployment topology. Do not infer those capabilities from product ideas or dependencies listed in `requirement.txt`.

## Main code areas

- `app/routers`: HTTP routes and request-level dependencies.
- `app/services/market_data`: instrument resolution, adapters, normalization, orchestration, chart ranges and data conversion.
- `app/services/news.py`, `search.py`, `trends.py`, `clicks.py`: application services.
- `app/database`: SQLite connection, startup schema creation, repositories.
- `app/cache`: Redis client, keys, locks.
- `app/templates`, `app/static`: Jinja pages, CSS, browser scripts/assets.
- `tests`: existing tests.
