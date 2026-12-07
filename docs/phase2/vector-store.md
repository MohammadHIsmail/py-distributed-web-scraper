# Vector store: pgvector, compared with Qdrant

**Choice:** pgvector, inside the existing PostgreSQL.

**Why**
- One transaction replaces a document's chunks, so a page update can never leave old and new chunks mixed.
- The same SQL query filters by site, joins to the current version and ranks by vector distance.
- The database dump (a deliverable) contains the vectors too. A second store would need its own backup.
- At this size (a few thousand to tens of thousands of chunks) an HNSW index in Postgres is fast.
- HNSW rather than IVFFlat: HNSW needs no training step and no `lists` setting, and keeps good recall as rows are added. IVFFlat builds faster and is smaller, but it must be tuned and rebuilt as the data grows. Both are approximate (they can miss a close vector), which is one reason the search also runs a keyword search and fuses the two.
- 1024 dimensions: text-embedding-3-small returns 1536 numbers by default; the `dimensions` option shortens them, which cuts storage and search time with little loss of quality at this size. The same model and dimension embed the pages and the questions, because the embedding cache key includes both.
- Distance and score: pgvector's `<=>` returns cosine distance (lower is closer). The `score` shown by the API is a rank-fusion score (higher is better), not a distance, so the two are never compared.

**Alternative considered:** Qdrant.
- It scales further and has richer filtering and quantization.
- It would be a second service to run, secure and back up, and every re-index would write to two stores, with a consistency problem if one write fails.

**When to switch:** millions of chunks, or vector search load that slows the main database.