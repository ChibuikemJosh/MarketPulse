# Contributor and agent instructions

- The active application is FastAPI (`uvicorn app.main:app`) with Jinja templates. Read `docs/` before changing architecture, API contracts, frontend behavior, or product direction.
- Preserve existing user changes. Check `git status` before editing.
- Keep docs accurate as implementation changes. Update relevant docs alongside changes to routes, behavior, architecture, setup, branch workflow, or accepted product direction. Never describe planned work as implemented.
- The unused Flask entry point and helper files were removed. Do not restore or build on the degraded Flask version unless explicitly asked.
- Product sequence: (1) profiles and user search, (2) view-only public portfolios with user-controlled sharing, (3) posts and trade snapshots as the first community release's central experience.
- The React migration is also a product redesign; improve the experience rather than treating a pixel-for-pixel port as the goal.
- After application code changes, run relevant existing tests when verification is needed or the change could affect behavior. Do not add or run tests for docs-only changes unless asked. Report what was run and do not claim unrun tests passed.
- Keep changes focused. Do not commit secrets, local databases, caches, or virtual environments.
- There is no need for a separate documentation branch; update docs with the related implementation branch.
