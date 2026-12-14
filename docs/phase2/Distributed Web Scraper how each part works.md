# Distributed Web Scraper: how each part works (concepts, implementation, libraries)

Dec 13, 2026 · @Hassan

## At a glance

&#91;embedded content: system overview · 8 components, 1 database\]

A crawled page triggers embedding, which triggers graph extraction, each step through its own RabbitMQ queue (named in each box). The API only publishes question jobs and reads answers from PostgreSQL. Redis holds the rate limit and caches; every durable fact is in PostgreSQL. Only the question worker, the embedder and the extractor call the model provider.

## 1. Scraper

**Concept.** A scraper (crawler) downloads web pages and turns them into structured data. A distributed, polite one splits the work into small independent jobs (one per URL), obeys each site's rules, and never loses a page when a machine fails. Here there is no AI in extraction: fixed CSS selectors per site do the cleaning.

**Libraries.** `httpx` (HTTP client), Playwright (headless Chromium for JavaScript sites), BeautifulSoup4 with `lxml` (HTML parsing), Protego (robots.txt), Pydantic (validation), PyYAML (site settings), `pypdf` (declared for PDF attachments).

**Building blocks (all in `scraper/crawler/`)**

| Block | File | Job |
| --- | --- | --- |
| Site config | `config/sites.yml`, loaded into the `sites` table | Seeds, allowed hosts, include and exclude paths, depth, page limit, requests per second, fetch mode, CSS selectors |
| URL normaliser | `urlnorm.py` | One canonical form per URL (lower-case host, default port dropped, sorted query, tracking parameters and fragment removed), and a SHA-256 `url_hash` |
| robots checker | `robots.py` | Fetches and caches robots.txt in Redis, answers allowed or not, reads `Crawl-delay` |
| Fetchers | `fetch.py`, `fetch_browser.py` | `HttpFetcher` for static pages (conditional requests, no automatic redirects); `BrowserFetcher` renders a page and waits for a selector |
| Cleaner | `clean.py`, `common_fields.py` | Removes navigation, keeps headings, paragraphs, lists, tables and code as blocks, extracts links and fields (name, version, license, dependencies, keywords, categories, repository) |
| Schema | `schema.py` | A Pydantic `CleanDocument`; an invalid page is rejected and logged in `validation_rejections` |
| Storage | `storage.py`, `process.py` | Saves the raw fetch, the links, the document and numbered versions |
| Frontier | `frontier.py` | Keeps scope, depth and page limits, and decides which discovered links are new |

**How the flow starts and carries on.** A crawl is started from the API (or `scripts/ctl.py`). `control.start_crawl` creates a `crawls` row, normalises the seeds, and publishes one job per seed. A worker takes a job and runs `pipeline.run`: robots.txt check, rate-limit token, fetch, `process_page` (clean, validate, store, queue indexing), then `register_urls` for the page's links, which publishes new jobs. The crawl ends when no URL is pending or in progress. An incremental crawl does the same with all known pages as seeds, sending `ETag` and `Last-Modified` so unchanged pages cost a 304 and create no new version.

**What it relies on.** PostgreSQL (state and data), Redis (robots cache, seen set, rate limiter), RabbitMQ and Celery (jobs), Playwright's browser (only for crates.io).

**How it fits the project.** It produces the stored pages and versions that everything else uses: the embedder reads new versions to build chunks, the extractor reads chunks to build the graph. The three sites are Homebrew (static HTML, 1 request per second), crates.io (JavaScript, rendered with a browser, 0.4 per second) and F-Droid (paginated, 1 per second).

## 2. Workers

**Concept.** A worker is a long-running process that takes jobs from a queue and does them. Many identical workers share one queue, so adding workers adds throughput, and a crashed worker only delays the job it held. This is the "distributed" part of the project.

**Library.** Celery 5 (task framework), with `kombu` (message layer), RabbitMQ as broker, `psycopg` and `redis-py` for state. A worker is `celery -A scraper.crawler.celery_app worker -Q <queue>`.

**Composition.** One image (`docker/worker.Dockerfile`, Playwright base) runs four services that differ only by queue and concurrency:

| Service | Queue | Does |
| --- | --- | --- |
| `worker` | `crawl` | Fetches and stores pages (one process per container, scaled with `--scale worker=N`) |
| `embedder` | `embed` | Chunks and embeds new page versions |
| `extractor` | `extract` | Builds the knowledge graph with the chat model |
| `qa-worker` | `qa` | Answers questions (RAG and GraphRAG) |

**How a job runs.** A task function such as `crawl.process_url` receives its arguments, claims the work in PostgreSQL, does it, and records the result. Key behaviours (`tasks.py`, `celery_app.py`):

- **Late acknowledgement:** the message is removed from the queue only after the job ends, so a killed worker's job is delivered again (`redelivered` flag).
- **Prefetch of 1:** a worker never holds jobs it is not running.
- **Retries:** Celery's own retry count is off; retries are limited by the attempt counter stored in PostgreSQL, which survives restarts.
- **Heartbeat:** each crawl worker writes `worker:<host>` to Redis every 10 s, which expires after 30 s, so the UI lists only live workers.
- **Graceful stop:** `stop_grace_period` lets a job finish when a container is stopped.
- **Autoscaling (bonus):** `scripts/autoscaler.py` reads the queue length and runs `docker compose up --scale worker=N` so that there is one worker per 50 queued jobs, between 1 and 8 (`autoscale.desired_workers`).

**What they rely on.** RabbitMQ for work, PostgreSQL for truth, Redis for the limiter and caches, the model provider for the `embed`, `extract` and `qa` workers.

**How they fit.** The `worker` makes the data; its output triggers the `embedder`, which triggers the `extractor`; the API triggers the `qa-worker`. The four never call each other directly: each only reads a queue and writes to the database or another queue. Workers are idempotent (section 7), so a repeated or redelivered job is harmless.

## 3. Queues

**Concept.** A queue is a waiting line between the part of the system that creates work and the parts that do it. The producer (the API, or a worker that found a link) writes a message and moves on; consumers (workers) take messages when they are free. This decouples the two, smooths bursts, lets work survive a crash, and lets you add consumers to go faster.

**Libraries and software.** RabbitMQ 3.13 (the broker, speaking AMQP), Celery with `kombu` (the Python side), and Redis for small shared state next to it.

**Composition.**

- Four durable queues, `crawl`, `embed`, `extract` and `qa`, declared in `celery_app.py` (the default queue is `crawl`).
- A message is JSON: for example `crawl.process_url(crawl_id, url, depth)`.
- `publisher.publish_url` is the only place that sends crawl jobs, so tests can replace one function.
- The broker publishes with confirmation (`confirm_publish`), has a 10-second heartbeat, and keeps its data on a volume with a fixed hostname, so queued jobs survive a restart or a recreated container.

**How the flow starts and grows.** Starting a crawl publishes the seed URLs. Each processed page publishes jobs for its new in-scope links (`frontier.register_urls` returns only unseen URLs, so a URL is queued once per crawl). So the queue grows as the site is discovered and shrinks as workers finish, and the crawl is complete when `crawl_urls` has nothing pending or in progress. Indexing then adds `embed` jobs, which add `extract` jobs (one per chunk), and every question adds one `qa` job.

**Limits applied.** `max_depth` and `max_pages` bound how many URLs are ever queued; prefetch of 1; at most 4 attempts per URL; backoff between attempts; a queue-wide rate limit per host through the limiter (section 5); and an autoscaler that wants one crawl worker per 50 queued jobs.

**What can go wrong, and the repair.** If the broker is replaced by an empty one, jobs are gone but their rows are still `pending` in PostgreSQL. `control.requeue_stale` finds rows that nobody touched for 5 minutes and publishes them again; a job that still existed would simply run twice, which is safe because of idempotency.

**How it fits.** Queues are the only link between the API, the crawler, the embedder, the extractor and the answerer. The queue holds the work; PostgreSQL holds the truth about it.

## 4. Dead-letter queue

**Concept.** Some jobs can never succeed: the page always errors, a model keeps returning broken JSON, a key is wrong. Retrying forever wastes work and hides the problem. A dead-letter queue parks such jobs after their last attempt, with the reason, so they are neither lost nor retried endlessly, and a person can inspect and re-run them.

**Implementation here.** There is no separate RabbitMQ dead-letter exchange. The dead letters are database tables, which are easier to list, search and retry from the UI, and they survive a broker reset:

| Table | For | Written by |
| --- | --- | --- |
| `dead_letter_jobs` | Crawl jobs (a URL) | `state.dead_letter` |
| `model_dead_letters` | Embed, extract and answer jobs (queue, job, argument, error, attempts) | `rag.retry.dead_letter` |

**Flow for a crawl job.**

1. Each failed attempt (timeout, 429, 5xx, any unexpected error) is recorded with `state.record_failure`, the URL goes back to `pending`, and the job is retried after exponential backoff with jitter (or the server's `Retry-After`).
2. When `attempts` reaches 4 (`max_attempts`), `state.dead_letter` inserts a row with the last error and marks the URL `dead`. One row per URL: a second failure updates it.
3. A job that kills its worker repeatedly is caught the same way: `begin` counts the attempt before any work, so `attempts > max` goes straight to the dead-letter table ("worker crash loop").
4. Permanent failures (a 403, a page that fails validation) are not retried: they become `rejected`, not dead letters.
5. The crawl still completes: dead and rejected URLs count as finished.
6. In the UI, an admin can list the dead letters and press retry. `control.retry_dead_letter` marks the row `retried` (a second click does nothing), resets the URL to `pending` with attempts 0, reopens a completed crawl, and publishes the job again.

**Flow for a model job.** `retry.run_job` retries errors that can pass (rate limit, timeout, server error, malformed reply, database restart) up to 6 times, and writes a row to `model_dead_letters` when attempts run out or the error is permanent (such as a bad key). A failed question also marks its `qa_requests` row failed, so the user sees an error and not an endless wait.

**What it relies on.** The attempt counter in PostgreSQL, the backoff function, and the admin role in the API.

**How it fits.** It is the last safety net of the queue: with retries and idempotency it gives the guarantee that every URL ends as done, unchanged, removed, skipped, rejected or dead, and none disappears. It was shown in the failure demo with a test-server URL that always fails (`/always-fail`).

## 5. Limiters

**Concept.** A limiter caps how fast something may happen. A crawler needs one so that many workers, together, never hit one website faster than that site allows. The method used is a **token bucket**: a bucket refills at a steady rate (tokens per second); each request takes one token; with no token you wait. It allows the chosen average rate and is easy to share.

**Library.** `redis-py` running a Lua script inside Redis 7.

**Implementation (`scraper/crawler/ratelimit.py`).**

- **One bucket per host,** stored in Redis as `rl:<host>` (tokens and a timestamp, expires after an hour). All workers in all containers use it, so the limit is global, not per worker.
- **A Lua script** does the refill and the take in one atomic step inside Redis, so two workers can never take the same token. It uses Redis's own clock, so workers with different clocks agree. It returns how many seconds to wait.
- **`DomainRateLimiter.acquire(host, rps)`** sleeps until a token is available (plus a little random jitter so waiting workers do not wake together).
- **Pause on 429 or 503.** `pause(host, seconds)` sets `pause:<host>` for the `Retry-After` time, and `acquire` waits that out first, so every worker stops, not only the one that was refused.
- **Short waits only.** If the wait would be longer than `rate_wait_max_s` (2 s), `acquire` raises `RateLimitTimeout`: the task gives the job back (`state.release` undoes the attempt) and retries 1 to 30 s later, so the worker can serve another site meanwhile.
- **Rates per site** come from `config/sites.yml`: Homebrew 1 request per second, F-Droid 1, crates.io 0.4. A site's `Crawl-delay` can make it slower. Fetching robots.txt takes a token too.

**Other limits in the project.**

| Limit | Where | Purpose |
| --- | --- | --- |
| `max_depth`, `max_pages` per crawl | `frontier.py` | Bounds the crawl size |
| Attempts per URL (4) | `tasks.py` | Stops endless retries |
| `Retry-After` cap (900 s) | `backoff.py` | A site cannot stall a worker for hours |
| Model call rate (`throttle`) | `rag/models/openai_compat.py` | At most N model calls per second per process |
| Hub limit (50 edges) and 25 facts | `graph/` | Keeps a question's graph walk and prompt small |

**How it fits.** The limiter is what makes the project compliant with each site's rules. Because it is shared, adding workers speeds the work up only until a site's limit is reached; with three sites at about 1 request per second the whole crawl is capped near 3 requests per second however many workers run, which the benchmark and the report explain.

## 6. Database

**Concept.** The database is where state is kept so that processes can be stateless and replaceable. Rule used here: PostgreSQL is the single source of truth for anything that must not be lost; Redis holds only fast, disposable helpers; RabbitMQ carries work, not data.

**Software and libraries.** PostgreSQL 16 (image `pgvector/pgvector:pg16`, which adds the `vector` type), `psycopg` 3 with `psycopg_pool` (connection pool of 1 to 5 per process, checked before each use so a database restart does not break the first request), plain SQL migrations, Redis 7 with `redis-py`.

**Composition (tables by purpose)**

| Purpose | Tables |
| --- | --- |
| Sites, users and crawls | `sites`, `users`, `crawls`, `crawl_urls` (one row per URL per crawl: status, attempts, last error) |
| Raw and cleaned content | `pages`, `fetches` (raw HTML and headers), `links`, `documents`, `document_versions` (numbered, never edited), `content_blocks`, `attachments` |
| Failures | `dead_letter_jobs`, `validation_rejections`, `model_dead_letters` |
| RAG | `chunks` (text, full-text column, vector), `embedding_cache`, `qa_requests` (a question, its options and its result), `model_usage` (tokens and cost per call) |
| GraphRAG | `kg_node`, `kg_edge`, `kg_evidence`, `kg_alias`, `kg_merge_log`, `kg_rejected`, `extraction_cache`, `kg_community`, `kg_community_member` |

**How it is used**

- **Migrations:** `scraper/common/migrate.py` applies `migrations/*.sql` in order, once each (recorded in `schema_migrations`), under an advisory lock so only one process migrates at a time. The `migrate` container runs it before the API and workers start.
- **Search:** a generated `tsvector` column with a GIN index gives full-text search; `pgvector` gives nearest-neighbour search on 1,024-dimension vectors; both live in the same table (`chunks`).
- **Versioning:** a document never changes in place; a changed page adds a new `document_versions` row, so history is kept.
- **Transactions:** the page is saved in two transactions (raw data, then document and version); a version and its content blocks are written together.
- **Locks:** `SELECT ... FOR UPDATE` on the document row stops two workers from adding versions to the same page at once.
- **Redis** holds the seen-URL set per crawl (a fast pre-filter), the rate-limiter buckets, the robots.txt cache and worker heartbeats. Losing Redis would not lose a URL; it only makes workers re-check links.

**How it fits.** Every other part reads or writes it: the scraper stores pages, the queue's job state lives in `crawl_urls`, the embedder fills `chunks`, the extractor fills the `kg_` tables, the API reads everything, and the UI shows it. Using one database for text, vectors and graph is the main design choice that keeps the system small.

## 7. Idempotency

**Concept.** An operation is idempotent if doing it twice gives the same result as doing it once. It matters because a queue with late acknowledgement delivers a job *at least once*: a crashed worker, a timeout or a manual retry makes the same job run again. If repeated runs are harmless, the system can retry freely and never needs "exactly once" delivery.

**Implementation.** No library: it is done by how the SQL and the keys are written. Where it appears:

| Place | How the repeat is made harmless |
| --- | --- |
| Claiming a job (`state.begin`) | One `UPDATE ... WHERE status IN ('pending','in_progress')`; if the URL already finished it returns nothing and the job exits. |
| One URL, one row per crawl | `crawl_urls` is unique on (crawl, URL hash), and links are inserted with `ON CONFLICT DO NOTHING`, so a URL is registered once even if found on many pages. |
| Seen set | Added to Redis only after the rows are saved, so a crash cannot mark a URL seen without storing it. After a redelivery, `republish_pending` re-sends children that were saved but never published. |
| Page and fetch | `pages` is an upsert on (site, URL hash); `fetches` is unique on (crawl, page), so a repeated job overwrites its fetch, and its links are deleted and re-inserted. |
| Document identity | The document id is a UUID5 of site and URL, so the same page always maps to the same document. |
| Versions | A new version is created only if the SHA-256 of the cleaned content differs from the latest; an unchanged page adds nothing. The document row is locked while checking. |
| Final status | The URL is marked done last. A worker that dies before that is redelivered and repeats the whole job safely. |
| Dead letters and retry | One dead-letter row per URL; a retry is allowed once (`status = 'open'`), so a double click does nothing. |
| Embeddings | Keyed by SHA-256 of model, size and text, with `ON CONFLICT DO NOTHING`; the indexer stops if a newer version exists ("stale"). |
| Graph | Nodes, edges and evidence have unique keys and are upserted; the extraction version and cache stop the same chunk from being paid for twice. |
| Questions | `The answer job` runs only when the request status is `queued`, and writes the result only `WHERE status = 'queued'`. |

**How it fits.** Idempotency is what makes the other parts safe together: at-least-once queues, retries with backoff, worker crashes, the dead-letter retry button and `requeue_stale` all rely on it. The cost of a repeat is at most one extra fetch, which the failure demos showed.

## 8. Docker

**Concept.** A container packages a program with its exact dependencies and runs it isolated from the host, so it behaves the same on any machine. Docker Compose describes a whole system of containers in one file and starts it with one command. For this project it gives: each component in its own container, one-command start, reproducible builds, and scaling workers with a flag.

**Tools.** Docker and Docker Compose v2, images from Docker Hub and Microsoft's registry, nginx (serves the UI), GitHub Actions (builds the images in CI).

**Composition (`docker-compose.yml`, project name `scraper`).**

| Service | Image or build | Role |
| --- | --- | --- |
| `postgres` | `pgvector/pgvector:pg16` | Database, data on the `pgdata` volume |
| `redis` | `redis:7` | Limiter, seen set, caches; append-only file on `redisdata` |
| `rabbitmq` | `rabbitmq:3.13-management` | Broker; fixed hostname and `rabbitmqdata` volume; management page on 15672 |
| `migrate` | `docker/api.Dockerfile` | Runs the migrations once, then exits |
| `api` | `docker/api.Dockerfile` | FastAPI app with uvicorn on 8000 |
| `worker`, `embedder`, `qa-worker`, `extractor` | `docker/worker.Dockerfile` | The four Celery worker types (section 2) |
| `testserver` | `docker/testserver.Dockerfile` | A local website with failures and slow pages for demos and tests, port 9000 |
| `ui` | `docker/ui.Dockerfile` | React app built and served by nginx on 8080, which also forwards `/api` to the API |

**How it starts and fits together.**

- Settings come from environment variables: every app service uses `env_file: .env` (secrets stay out of the repository; `.env.example` and `.env.demo` are templates).
- Start order is enforced with `depends_on` and health checks: Postgres, Redis and RabbitMQ must be healthy, and `migrate` must finish successfully before the API and workers start (`condition: service_completed_successfully`).
- `docker compose up --scale worker=4` works because `worker` has no fixed `container_name` and publishes no port, so copies do not collide.
- Two images, two jobs: the API image is `python:3.12-slim` with only the `api` dependencies and a non-root user; the worker image is the Playwright image (a browser included) with the `worker` dependencies. Both copy `migrations/`, `config/`, and the worker also `prompts/` and `graph/`.
- Compose files for other uses: `docker-compose.test.yml` (test PostgreSQL and Redis) and `docker-compose.ci.yml` (CI override).
- CI (`.github/workflows/ci.yml`) runs the linter (ruff), unit tests, builds all four images, checks `docker compose config`, and runs the integration tests against real services.

**Limits and trade-offs.** The worker image is large and its `pip install` layer is rebuilt whenever the code changes (see question 1 in the question list). Containers are stateless; everything that matters is on a volume (`pgdata`, `redisdata`, `rabbitmqdata`) or in the repository.

## 9. RAG (retrieval-augmented generation)

**Concept.** A language model does not know your crawled pages, and it can invent facts. RAG fixes both: first *retrieve* the few passages that are most relevant to a question, then ask the model to *generate* an answer using only those passages, and show where each statement came from. Two ideas carry it: **embeddings** (a list of numbers that places a text so that similar meanings are close, found by nearest-neighbour search) and **hybrid search** (combining that with ordinary keyword search, because exact names such as `a2ps` need keywords and fuzzy questions need meaning).

**Libraries and tools.** PostgreSQL full-text search and `pgvector` (cosine distance); `httpx` calling an OpenAI-compatible API (no vendor SDK) for the chat model (`gpt-6-luna`) and the embedding model (`text-embedding-3-small`, 1,024 dimensions); Celery workers; Pydantic and plain Python for validation.

**Composition (`scraper/rag/`).**

| Block | File | Job |
| --- | --- | --- |
| Chunker | `chunking.py` | Splits a page into pieces of about 300 tokens at structure boundaries (headings, paragraphs, list items, table rows, code lines), keeping the heading path; `card.py` adds a short card of the page's fields as one chunk |
| Embedding and cache | `indexer.py`, `cache.py`, `models/` | Embeds chunks in batches, cached by a hash of model and text |
| Store | `store.py` | Writes chunks of the current version only and drops the old ones |
| Hybrid retrieval | `retrieval.py`, `fusion.py` | Keyword list and vector list (30 each), merged by reciprocal rank fusion; per-site search for comparison questions |
| Optional helpers | `rewrite.py`, `rerank.py` | Rewrite a vague question; let the model reorder the top 20 |
| Answer and check | `answer.py`, `citations.py`, `prompts/answer_*.md` | The model answers in JSON as claims with source numbers and quotes; `verify` removes any claim whose source or quote is not real |
| Request flow | `qa_task.py`, `requests.py` | The queued job that runs all of the above and stores the result |
| Cost and retries | `usage.py`, `retry.py` | Records tokens and price per call; retries and dead letters |

**How the flow starts and carries on.**

1. *Offline:* a new page version is queued on `embed`; the embedder chunks, embeds and stores it.
2. *Online:* the UI or API posts a question; the API writes a `qa_requests` row and publishes a `qa` job.
3. The `qa-worker` embeds the question, runs hybrid retrieval, optionally rewrites and reranks, sends the numbered chunks to the model, verifies the citations and writes the result back to the row.
4. The UI polls the row and shows the answer with its sources. If nothing is retrieved, or no claim survives verification, the answer is a fixed refusal; the model is never trusted without the check.

**What it relies on.** The crawled and versioned pages (input), PostgreSQL with pgvector (index and search), the model provider (embeddings and answers), the `qa` queue (so a slow answer never blocks the API).

**How it fits.** RAG is the base of the project: it makes the crawled data answerable with citations, and it is the baseline GraphRAG is compared against (RAG 81% Recall@5 and 73% correct; GraphRAG 92% and 96%). GraphRAG reuses its chunks, its retrieval, its answer and citation check; it only adds graph facts to the material.

## 10. GraphRAG

**Concept.** Plain RAG treats pages as unrelated pieces of text, so it struggles with questions whose answer is spread over several pages ("which crates depend on X and what license do they use", "compare Homebrew and crates.io"). GraphRAG first turns the text into a **knowledge graph**: *nodes* (things: packages, licenses, keywords, categories, registries) and *edges* (relations: depends on, licensed under, in category). Every edge keeps the quote that proves it. At question time it finds the nodes the question is about, follows their edges a few steps, and gives those proven facts to the model together with the retrieved text. A second idea, **communities**, groups densely linked nodes and summarises each group, for broad questions about the whole data.

**Libraries and tools.** No graph library: PostgreSQL tables and recursive SQL for the graph, `pgvector` for node embeddings, plain Python for entity resolution and community detection (a Louvain-style modularity method), `httpx` to the same OpenAI-compatible model API for extraction, look-alike merging and community reports, PyYAML for the ontology.

**Composition (`scraper/graph/`).**

| Block | Files | Job |
| --- | --- | --- |
| Ontology | `graph/ontology.yml` and `.md`, `ontology.py` | The allowed node and edge types and the identity and merge rules |
| Extraction | `from_fields.py`, `extractor.py`, `reply.py`, `prompts/extract_*.md` | Facts from page fields (no model), then facts from each chunk by the model; a fact is kept only if its quote is really in the chunk |
| Normalisation and resolution | `normalize.py`, `resolve.py`, `lookalikes.py`, `merge.py`, `merge_check.py` | Same-thing detection and merging (see question 7 of the question list) |
| Storage | `apply.py`, `store.py` | Upserts nodes, edges and evidence in the `kg_` tables |
| Local search | `retrieval.py`, `traverse.py`, `facts.py`, `evidence_chunks.py` | Starting nodes, graph walk, facts and the chunks behind them |
| Global search | `communities.py`, `build_communities.py`, `community_reports.py`, `global_search.py` | Communities, reports, and the map step for broad questions (off by default) |
| Quality tools | `audit.py`, `merge_check.py`, `prune.py`, `link_edges.py` | Checks and clean-up |

**How the flow starts and carries on.**

1. *Build (offline).* When a page version is indexed, `graph.extract_version` runs on the `extract` queue: facts from fields, then one `graph.extract_chunk` job per chunk. Each result is validated, nodes are resolved (merged when the same), and the graph tables are written with evidence. Communities and reports are built afterwards.
2. *Ask (online).* The same `qa-worker` retrieves chunks as in RAG, then (`mode=graph`) picks seeds: nodes named in the question and the packages behind the retrieved chunks, walks 2 steps (not through hubs of more than 50 edges), turns the subgraph into at most 25 facts, adds the chunks those facts came from, and puts facts first, then chunks.
3. The same answer function and citation check produce the answer; a fact is cited like a page, with its quote and URL.

**What it relies on.** RAG's chunks and retrieval, the crawled pages (for evidence), the model (extraction and reports), and PostgreSQL for graph, vectors and joins.

**How it fits.** GraphRAG sits on top of RAG and shares its infrastructure: it reads the chunks the embedder made, runs on the `extract` and `qa` queues, and answers through the same checked path. Switching `mode` between `rag` and `graph` per question is how the two were compared on the same 30 questions. Result: Recall@5 81% to 92%, correct answers 73% to 96%, at about 4.29 USD total cost, most of it extraction. Known limits (rare facts crowded out by hubs, wrong link fields, extraction mistakes) are in the Phase 2 report.
