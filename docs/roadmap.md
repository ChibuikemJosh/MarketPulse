# Product and architecture roadmap

## Product direction

MarketPulse aims to grow from a portfolio-oriented market dashboard into a community for traders and investors, with deeper market and instrument analysis. Later areas under consideration include options, additional exchanges, forex, and crypto. Community ideas include profile images, user search, public/private portfolios, posts with text and images, trade screenshots, video, and engagement.

These are future ideas. The current code does not implement trading/order execution, option chains, forex/crypto workflows, public portfolios, posts, uploads, follows, or AI recommendations.

## Data architecture recommendation

Start with a relational source of truth (PostgreSQL is a reasonable eventual production choice) for users, profile metadata, portfolio visibility, posts, follows, comments/reactions, and audit/ownership relations. Model visibility and authorization explicitly. Keep media bytes in object storage and store metadata/ownership/visibility in the relational database; validate uploads and use signed delivery URLs as appropriate. Keep existing market provider adapters behind backend services and add instrument/asset-class coverage deliberately.

A graph database is not justified by the stated initial community features. Relational edges and indexes can support user follows, portfolio ownership, and feed queries at first. Revisit graph storage if measured traversals or recommendation workloads exceed the relational model.

A vector database is also premature until there is a defined embedding use case, consent/data policy, evaluation set, and quality metric. Personalized stock discovery can begin with explainable filters and ranked relational/event features; use embeddings only if semantic content retrieval or recommendations demonstrate a measurable need. Do not infer suitability from the mere presence of ML dependencies.

## Suggested sequence

1. Stabilize API contracts and observability; select deployment and CI/CD foundations.
2. Migrate the frontend incrementally on `react_frontend_migration` while preserving current market, news, auth, and watchlist behavior.
3. Design community identity, portfolio privacy, and moderation/security rules before public profiles or user content.
4. Add relational domain models and migrations, then portfolio sharing and user discovery.
5. Add image/media storage and posts with moderation, upload limits, and access controls; consider video after operational needs are clear.
6. Expand instrument classes and analysis based on data-provider coverage and user demand; evaluate personalization with explicit metrics.

No step should be treated as a commitment to broker execution. Trading options and other instruments would require a separate product, provider, security, and regulatory review.
