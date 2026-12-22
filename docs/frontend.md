# Frontend

## Current implementation

The current browser UI is served by FastAPI with Jinja templates in `app/templates` and static files in `app/static`. Page handlers render the dashboard, quote, watchlist, market-news, login, and signup views. Browser interactions use the exposed JSON routes (for example watchlist, search, news, and chart data). Session state is provided through signed cookies. This is a server-rendered HTML application, not a React application.

## React migration direction

The `react_frontend_migration` branch is intended to introduce a React client while retaining FastAPI as the API and market-data service. Migrate incrementally: establish a build/tooling baseline, define stable API schemas and error/loading states, port one read-only surface first, then authentication and watchlists, and finally remove or retain Jinja routes deliberately. Preserve existing URLs or add redirects where useful. Keep secrets and provider access on the backend. Document local development and production static-asset serving once a concrete deployment is chosen.

Before broad migration, settle API versioning, session/CORS strategy, CSRF protection, frontend build system, accessibility, and whether the React app is same-origin. API contracts in this repository are descriptive and should be formalized through schemas and contract tests during implementation.
