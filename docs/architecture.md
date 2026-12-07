# Architecture

## System overview

```text
  Browser (UI)  --->  nginx (ui) --/api--> FastAPI (api) ---> PostgreSQL
                                              |   |
                                              |   +----------> Redis (rate limiter, seen set, robots cache, heartbeats)
                                              v
                                         RabbitMQ (queue: crawl)
                                              |
                          +-------------------+-------------------+
                          v                   v                   v
                      worker 1            worker 2    ...     worker N   (identical, stateless containers)
                          |                   |                   |
                          +--> robots check --> Redis token bucket --> fetch (HTTP or Playwright)
                          +--> clean, validate, hash --> PostgreSQL (pages, fetches, versions, links)
                          +--> discovered links --> back to RabbitMQ
                          +--> target sites (Homebrew, crates.io, F-Droid) and the local test server
```

## Life of a crawl job

```mermaid
flowchart TD
  A[URL registered in seen set and crawl_urls pending] --> B[Message published to RabbitMQ]
  B --> C[Worker receives message]
  C --> D{Already finished or attempts over limit}
  D -- finished --> Z[Ack and stop]
  D -- over limit --> X[Dead-letter record then ack]
  D -- no --> E{Allowed by robots.txt}
  E -- no --> S[Mark skipped_robots then ack]
  E -- yes --> F[Wait for shared per-domain token]
  F --> G[Fetch with HTTP or Playwright]
  G --> H{Result}
  H -- 304 --> U[Mark unchanged, queue stored links]
  H -- 404 or 410 --> R[Mark page removed]
  H -- 429 503 timeout --> W[Backoff with jitter, honor Retry-After, retry]
  W --> C
  H -- 200 --> I[Clean, validate, hash, save version, save links]
  I --> J[Register and publish new links]
  J --> K[Mark done then ack]
  K --> L[Check if crawl finished]
```

## What happens when a worker dies

```mermaid
sequenceDiagram
  participant Q as RabbitMQ
  participant W1 as Worker 1
  participant W2 as Worker 2
  participant DB as PostgreSQL
  Q->>W1: deliver job for URL (unacked)
  W1->>DB: mark in_progress, attempts + 1
  W1->>W1: fetching page
  Note over W1: docker kill worker 1
  Q-->>Q: connection closed, requeue unacked message
  Q->>W2: redeliver same job
  W2->>DB: mark in_progress, attempts + 1
  W2->>DB: upsert page, fetch, version (idempotent)
  W2->>Q: publish new links
  W2->>DB: mark done
  W2->>Q: ack
```

## Phase 2, Part A: from a page to a cited answer

A new document version is committed, then `rag.index_version` is queued on the `embed` queue. The embedder splits the version into chunks, embeds the ones it has not seen (the cache is keyed by text and model), and replaces that document's rows in `chunks` in one transaction. A question sent to `/ask` becomes a `qa_requests` row and a job on the `qa` queue; the QA worker retrieves by keyword and vector, asks the chat model, removes every citation whose quote is not in the cited chunk, and stores the result. The API answers 200 when it is ready, or 202 and the client polls.
