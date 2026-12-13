# v2.0.0: Phase 2, RAG and GraphRAG

Track 1 (GraphRAG) on top of the Phase 1 crawler.

- Cited answers over the crawled pages: keyword and vector search fused by rank, numbered sources, and every claim checked against the retrieved text. A question the pages cannot answer is refused.
- Two chunking profiles compared, a fields card for every package page, and optional query rewrite, name match and re-ranking.
- Evaluation: 30 questions in five categories, a judge model checked by hand (10 of 10 answers agreed), and comparisons of every option.
- Knowledge graph: ontology, extraction from page fields and from the text with a quote as evidence, entity resolution, pruning when a page changes, a walk from the nodes a question names, and `LINKS_TO` edges from the crawl's link table.
- Strength (1 to 10) on every relation the model finds, shown with the fact, and a model pass over look-alike keywords, categories and licenses (`python -m scraper.graph.lookalikes`), migration 006. The extraction prompt changed, so the graph is rebuilt once.
- GraphRAG handbook (Session 18): node cards embedded as starting nodes (`GRAPH_VECTOR_SEEDS`, off by default: it scored lower), the chunks behind each fact sent with it (`GRAPH_EVIDENCE_CHUNKS`), communities with model-written reports and a global search for broad questions (`GLOBAL_SEARCH_ENABLED`, off by default), migrations 006 to 008. See `docs/phase2/handbook-alignment.md`.
- Better retrieval for graph answers: facts that share one quote are told as one, and the facts of a package the question names come first (Recall@5 85% to 92% on the 30 questions, with the same answers).
- UI: the Ask page with a RAG / GraphRAG switch and cited sources, and the Graph page with the evidence of each edge.
- Demo kit: `scripts/demo_dump.ps1`, `scripts/demo_restore.ps1`, `.env.demo` and `scripts/demo_check.py`. The database dump is not part of this release: it is handed in with the submission.

With `RAG_ENABLED` and `GRAPH_ENABLED` off, crawling, the API and the UI work as in Phase 1. The one change that is always on is rule-based and uses no model: the cleaner now adds derived package fields (name, license, keywords, categories, dependencies, repository) to each package page, and they are part of its content hash. Documents: `docs/phase2/`.
