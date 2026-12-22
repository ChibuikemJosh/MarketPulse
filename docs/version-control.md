# Version control

## Branch inventory observed

- `main`: current default branch and the basis of this documentation.
- `fastapi-migration`: local and remote branch associated with the FastAPI migration.
- `degraded_flask_version`: remote branch representing the Flask-era implementation.
- `react_frontend_migration`: intended branch for the planned Jinja-to-React redesign; verify branch state in each checkout.

## Suggested workflow

Keep changes focused, update docs alongside changed contracts, and use pull requests to review cross-cutting changes. Avoid merging the degraded Flask branch into the FastAPI baseline without a deliberate migration plan. Do not force-push shared branches or commit secrets, local databases, caches, or virtual environments. There is no separate documentation branch requirement; update docs alongside implementation.
