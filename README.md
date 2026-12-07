# Distributed Web Scraper (Phase 1)

A distributed crawler: a React UI and FastAPI API on top of RabbitMQ/Celery workers, PostgreSQL and Redis. It crawls three sites: Homebrew (static HTML), crates.io (JavaScript, rendered with Playwright) and F-Droid (500+ paginated pages).

## Architecture
See docs/architecture.md (Mermaid diagrams render on GitHub).

## Requirements
Docker with Compose v2.

## Quick start
1. Copy .env.example to .env and replace every placeholder:
   - POSTGRES_PASSWORD, RABBITMQ_DEFAULT_PASS, JWT_SECRET, ADMIN_PASSWORD and VIEWER_PASSWORD get your own values.
   - The passwords inside DATABASE_URL and AMQP_URL must be the same as POSTGRES_PASSWORD and RABBITMQ_DEFAULT_PASS.
   - USER_AGENT and CONTACT_EMAIL should name you, so a site owner can reach you.
   - The database and RabbitMQ passwords are read only when their data is first created. To change them later, run docker compose down -v (this deletes all data) and start again.
2. docker compose up --build
3. Open http://localhost:8080 and sign in with the admin or viewer account from .env (both are created from environment variables by the migrate service).

## Scaling workers
docker compose up -d --scale worker=4 --no-recreate
Check the active worker count on the dashboard. --no-recreate only adds the missing workers and leaves the running containers alone, so it is safe during a crawl. To go back down, run the same command with a smaller number.

More workers do not mean a faster crawl on every site. Each site has a shared rate limit (rps in config/sites.yml, for example 1 request per second for Homebrew and F-Droid and 0.4 for crates.io), and all workers share it, so a site never receives more requests than its limit. Extra workers help only while a job takes longer than the gap between requests, for example a page that Playwright takes several seconds to render. Beyond that they wait for the limiter. A worker waits at most RATE_WAIT_MAX_S seconds (default 2) for its turn on a site, then puts the job back and takes a job of another site, so one busy site does not hold all the workers.

## Recovery
- RabbitMQ and Redis keep their data on volumes (rabbitmqdata, redisdata), like PostgreSQL (pgdata). A replaced container (docker compose up --force-recreate) keeps the queue and the set of seen URLs, and a crawl in progress carries on. docker compose down -v removes the volumes and all data.
- If the queued jobs of a running crawl are lost anyway, put them back from PostgreSQL: python scripts/ctl.py requeue <crawl_id> [seconds]. It republishes the pending and in-progress URLs that have not been updated for that many seconds (default 300). URLs updated more recently are skipped, so if some are left after the first run, run it again a little later. A URL that is queued twice is harmless, because every write is idempotent.
- After updating from a version without these volumes, the first docker compose up recreates rabbitmq and redis. Do this while no crawl is running.

## Useful addresses
UI http://localhost:8080 | API docs http://localhost:8080/api/docs | RabbitMQ http://localhost:15672

## Crawls, tests and benchmark
- Start a crawl from the UI, or: python scripts/ctl.py start <site_key> [incremental]
- Follow a crawl: python scripts/ctl.py wait <crawl_id>
- Lint and tests: ruff check . ; ruff format --check . ; pytest --disable-socket
- Integration tests: start postgres and redis with docker-compose.test.yml, then pytest -m integration
- End-to-end smoke test (fresh database): python scripts/smoke_test.py
- Benchmark: python scripts/benchmark.py ; results in docs/benchmark/

## Benchmark results
Local run on the `bench` test site (624 pages: 24 listing pages and 600 items, 300 ms response delay, 3 runs per setting, per-site limit of 8 requests/s).

| Workers | Seconds | Pages/min | Speedup | Efficiency |
|--------:|--------:|----------:|--------:|-----------:|
| 1 | 205.7 | 182.0 | 1.00 | 1.00 |
| 2 | 104.1 | 359.9 | 1.98 | 0.99 |
| 4 | 90.6 | 413.1 | 2.27 | 0.57 |

Scaling is almost perfectly linear from 1 to 2 workers (speedup 1.98). At 4 workers it flattens: 413 pages/min is about 6.9 requests/s, close to the shared per-site limit of 8 requests/s (480 pages/min), so extra workers wait for rate-limiter tokens instead of fetching. This is the intended behavior: the limit protects the target site, and it is shared by all workers. Chart: docs/benchmark/benchmark.png. Autoscaler scale-up and scale-down log: docs/benchmark/autoscaler-log.txt. A 150-document-per-site sample of the crawled data is in data/sample_export.jsonl.

## Compliance
Summary: robots.txt is honored, a descriptive User-Agent with contact is sent, rates are limited per site, no logins or CAPTCHAs are bypassed. Details and evidence: docs/compliance/

## Phase 2: RAG and GraphRAG

**Track: 1 (GraphRAG).** Declared on <date of this PR>.

Phase 2 is switched on with `RAG_ENABLED=true` and `GRAPH_ENABLED=true`. See `docs/phase2/decisions.md`.

### How to run Part A (RAG)

1. In `.env` set `RAG_ENABLED=true` and the model settings: `EMBED_PROVIDER`, `EMBED_API_KEY`, `EMBED_MODEL`, `CHAT_PROVIDER`, `CHAT_API_KEY`, `CHAT_MODEL`, `EXTRACT_MODEL` and `MODEL_PRICES`. `.env` is never committed.
2. Start the services: `docker compose up -d --build embedder qa-worker api worker`.
3. Index the pages that are already crawled: `docker compose exec worker python -m scraper.rag.reindex`.
4. Open http://localhost:8080/ask and ask a question. Each claim links to the page and the quote that supports it.

Why pgvector and not a separate vector database: `docs/phase2/vector-store.md`.