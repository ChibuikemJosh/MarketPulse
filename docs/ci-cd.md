# CI/CD

## Current state

No CI/CD workflow or deployment pipeline is checked into the current repository. There is no configured automatic test, build, release, or deploy process documented by the codebase. Do not treat the presence of `pytest` in dependencies as evidence of an active pipeline.

## Proposed first pipeline

Add a provider-independent CI workflow after choosing a hosting platform. A useful initial sequence is: install a pinned dependency set; run formatting/lint checks if adopted; run `pytest` with deterministic service fakes or declared Redis services; build/check the React bundle once introduced; and publish artifacts only from approved branch/tag events. Keep credentials in the CI secret store and use least privilege. Add deployment, migrations, rollback, health checks, and environment-specific configuration only after the target runtime is selected.

This is a recommendation, not a configuration already present in the repository. Record the chosen platform, branch triggers, required checks, artifact policy, deployment target, and rollback procedure here when implemented.
