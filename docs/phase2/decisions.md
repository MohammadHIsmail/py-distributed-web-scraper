# Phase 2 decisions

| Decision | Choice | Why |
| --- | --- | --- |
| Track | Track 1: GraphRAG | The scraped data (licenses, dependencies, keywords, categories) is full of relations. |
| Models | Hosted: OpenAI embeddings and chat | Works on any borrowed laptop; no GPU needed. |
| Embeddings | text-embedding-3-small at 1024 dimensions | Cheap, good quality, fits vector(1024). |
| Vector store | pgvector in the existing Postgres | One database to back up, filter and join with. Alternative: Qdrant. |
| Fallback | Anthropic chat (Option B) | Needs one adapter file; see the plan document, section 7.2. |
| Tests | Deterministic fake provider | CI never calls a paid API. |