# Presentation checklist

The course asks every presenter, and everyone who records a video instead, to be ready to explain nine things. This file maps each one to where the answer is.

| Topic | Answer in one sentence | Where it is |
| --- | --- | --- |
| Team and design choices | Individual project; Python, Celery on RabbitMQ, PostgreSQL with pgvector, Redis, React; GraphRAG as Part C | Phase 1 report section 5, `docs/phase2/decisions.md` |
| Crawler: discovery, fetching, deduplication | Frontier from allowed hosts and patterns, seen set in Redis, unique keys in PostgreSQL | Phase 1 report sections 2 and 4 |
| Multi-worker processing | Identical stateless workers share one rate limit; throughput doubles from 1 to 2 workers | Phase 1 report section 6, `docs/benchmark/` |
| Queues | Crawl, embed, extract and qa queues; late acknowledgement; dead-letter tables | `docs/phase2/architecture.md` |
| Failure handling | Retries with backoff, timeouts, dead letters, recovery after a worker or broker loss, jobs given back on a busy rate limit | Phase 1 report section 6, `docs/evidence/` |
| Chunking algorithm, size and overlap | Headings, paragraphs, lists and whole table rows; profile A targets about 300 tokens without overlap, profile B about 600 tokens with one unit of overlap; measured averages 210 and 343 tokens; the two tie on quality, so A was kept because it sends less text to the model | `docs/phase2/chunking-comparison.md` |
| Model selection and trade-offs | `text-embedding-3-small` at 1024 dimensions for embeddings and `gpt-6-luna` for answers, judging and extraction; cheapest of the current generation, answers take about 2 seconds | `docs/phase2/model-choice.md` |
| Retrieval mechanism | Each package page starts with a fields card (license, keywords, categories, dependencies); keyword search and vector search, each the best 30, fused by reciprocal rank; one search per site for comparison questions; optional query rewrite, name match and re-ranking. GraphRAG adds a walk of up to 3 steps from the nodes the question names (then the packages the chunks are about), facts written with their quote, and the chunks behind the quotes | `docs/phase2/architecture.md`, `docs/phase2/evaluation.md`, `docs/phase2/graphrag-comparison.md` |
| User interface | Ask page with a RAG / GraphRAG switch, cited sources with the crawl date and the quoted text, refusal shown as such; Graph page with evidence per edge | the running UI, `docs/phase2/graphrag-comparison.md` |
