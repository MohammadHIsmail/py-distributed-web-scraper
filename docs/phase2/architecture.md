# Phase 2 architecture: RAG and GraphRAG

Phase 2 sits on top of the Phase 1 crawler (`docs/architecture.md`) and adds to it through the settings `RAG_ENABLED` / `GRAPH_ENABLED`, apart from the derived package fields, which the cleaner always adds (rule-based, no model).

## Services and queues

```mermaid
flowchart LR
    UI[UI and API] -->|ask| QA[qa-worker]
    UI --> DB[(Postgres with pgvector)]
    CR[crawl workers] -->|new version| DB
    CR -->|embed queue| EM[embedder]
    EM --> DB
    EM -->|extract queue| EX[extractor]
    EX --> DB
    EX -->|community report jobs| DB
    QA --> DB
    QA --> M[Model server]
    EM --> M
    EX --> M
    CR --> W[target sites]
```

## Flow

```mermaid
sequenceDiagram
    autonumber
    participant W as Crawl worker
    participant DB as Postgres (pages, chunks, graph)
    participant E as embedder (queue embed)
    participant X as extractor (queue extract)
    participant M as Model server
    participant A as API
    participant Q as qa-worker (queue qa)
    W->>DB: save the new version of a page
    W-)E: rag.index_version, queued after the commit
    E->>DB: read the version, cut it into chunks
    E->>M: embed the chunks that are not in the cache
    E->>DB: save chunks and vectors
    E-)X: graph.extract_version
    X->>DB: facts from the page fields, drop facts of older versions
    X-)X: graph.extract_chunk for every chunk
    X->>M: ask for nodes and edges as JSON
    X->>DB: write only what fits the ontology, with evidence
    Note over A,Q: asking a question
    A->>DB: create the request
    A-)Q: rag.answer_request
    Q->>M: embed the question
    Q->>DB: keyword search and vector search, fused. In graph mode also a walk from the nodes the question names (and, if switched on, nodes close to it in meaning), and the chunks behind the facts
    Q->>M: answer from the numbered sources
    Q->>DB: check every citation, store the result
    A-->>A: wait for the result, or answer 202 and let the client poll
```

## Components

| Part | What it does | Where |
| --- | --- | --- |
| Fields | package name, license, keywords, categories, dependencies, repository from the cleaned page | `scraper/crawler/common_fields.py` |
| Models | one interface for embeddings and chat, a fake for tests, any OpenAI-compatible server | `scraper/rag/models/` |
| Chunking | headings, paragraphs, lists, table rows; two profiles (A, B); a fields card as the first chunk of each package page | `scraper/rag/chunking.py`, `card.py` |
| Index | embeddings with a cache, stored in `chunks` (pgvector, HNSW) | `scraper/rag/indexer.py` |
| Retrieval | keyword + vector, reciprocal rank fusion, per-site search for comparisons, optional name match | `scraper/rag/retrieval.py`, `fusion.py` |
| Answering | numbered sources, JSON claims, every citation checked against the retrieved text | `scraper/rag/answer.py`, `citations.py` |
| Graph | ontology, validation, entity resolution, evidence, pruning, walk, facts | `scraper/graph/`, `graph/ontology.yml` |
| Graph answering | seeds from the question (the nodes it names first, then the packages the retrieved chunks are about, then optionally the nearest node cards), a walk of up to 3 steps, facts written as sentences with their quote (facts that share one quote are told as one), placed before the chunks, then the chunks behind the quotes | `scraper/graph/retrieval.py`, `traverse.py`, `facts.py`, `evidence_chunks.py` |
| Node cards and vectors | a card per node built without a model, embedded into `kg_node.embedding` | `scraper/graph/node_text.py`, `cards.py`, `embed_nodes.py` |
| Communities and global search | Louvain groups, a queued report per group, map and reduce over the reports for broad questions (off by default) | `scraper/graph/communities.py`, `community_reports.py`, `build_communities.py`, `global_search.py` |
| Evaluation | 30 questions in 5 categories, judge, hand check, comparisons | `scraper/evaluation/`, `eval/` |
| UI | Ask page, Graph page | `ui/src/pages/` |

## Properties worth knowing

- A model output is never trusted: answers are cut down to the claims whose quotes are in the retrieved text; graph items are kept only if their type is in the ontology and their quote is in the chunk.
- Every graph node and edge has evidence (URL, version, quote). A fact lives as long as some evidence does; a changed or removed page takes its facts with it.
- Jobs retry with backoff and end in a dead-letter table instead of being lost. Model calls are cached by content: an extraction is keyed by the model, the prompt (with the ontology as the model sees it) and the passage, so the same passage is never paid for twice. A change to any of these makes the old entries unused.
- A node with more than 50 links (a license such as `MIT`, a category) is a hub: its facts come after those of ordinary nodes, and a hub is not walked from the middle of a walk. This keeps one popular node from filling the 25 facts the answer step receives.
- With both flags off, crawling, the API and the UI work as in Phase 1; only the derived package fields (rule-based) are always added to stored pages.

Decisions and their reasons: `docs/phase2/decisions.md`. Vector store: `docs/phase2/vector-store.md`. Evaluation: `docs/phase2/evaluation.md`. Graph ontology: `graph/ontology.md`. Graph comparison and the known limits: `docs/phase2/graphrag-comparison.md`.
