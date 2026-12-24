# API contracts

The API is served by FastAPI. Interactive OpenAPI is available at `/docs` while the app runs. The summaries below follow route decorators and response construction in `app/routers`; schemas can evolve with code. Error behavior also depends on FastAPI validation, session dependencies, Redis state, and external providers.

| Method and path | Access | Contract summary |
|---|---|---|
| `GET /health` | Public | `{"status":"success"}` |
| `GET /api/search?q=...` | Public/optional session | Search suggestions from configured/fallback instruments; shape is returned by `search_symbols`. |
| `GET /api/market-updates` or `/api/dashboard-updates?offset=0&limit=15` | Public | `{"stocks":[...]}`; limit 1–100, offset >= 0. |
| `GET /api/chart-config` | Public | Chart range keys with default and allowed intervals. |
| `GET /api/quote?symbol=...` | Public | Success: `status`, canonical `symbol`, normalized `quote` (available fields include price, open, previous close, change, change percent, volume, and timestamp); provider failure: `status:error`, `error`, `symbol`. |
| `GET /api/candles/{instrument_id}?range=1y&interval=...&start=...&end=...` | Public | Normalized OHLCV points under `provider_data`; error envelope on provider failure. A compatibility alias `/candles/{instrument_id}` exists. |
| `GET /api/graph/{instrument_id}?mode=line&range=1y&interval=...` | Public | `mode` is `line` or `candle`; response includes range/interval metadata and points, or provider error. |
| `GET /api/news/market?offset=0` | Public | Paginated market news object from news service. |
| `GET /api/news/instrument/{symbol}?offset=0` | Public | Paginated instrument news object. |
| `POST /api/clicks` | Public/optional session | JSON `{"symbol":"..."}`; returns 202 `{"status":"accepted"}` or 400 validation detail. |
| `GET /api/watchlists` | Authenticated | `{"symbols":[...]}`. Slash alias exists. |
| `GET /api/watchlists/status/{symbol}` | Authenticated | `{"symbol":"...","saved":true|false}`. |
| `POST /api/watchlists` or `/api/watchlists/add` | Authenticated | JSON `{"symbol":"..."}`; returns 201 with `added` and canonical symbol. |
| `DELETE /api/watchlists/{symbol}` | Authenticated | Returns `removed` boolean. |

HTML routes include `/`, `/quote?symbol=...`, `/watchlist`, `/market-news`, `/signup`, and `/login`. Authentication form routes are `POST /signup`, `POST /login`, `POST /logout`; Google OAuth routes are `/auth/google` and `/auth/google/callback`. They primarily return HTML or redirects, not a token API.

Instrument IDs are resolved against the configured registry and unknown instruments produce 404 in quote/chart data routes. Cookie-session authentication is required for watchlist routes. The route contract is not a promise of provider freshness or trading execution capability.
