# Distributed Web Scraper (Phase 1)

A distributed crawler: a React UI and FastAPI API on top of RabbitMQ/Celery workers, PostgreSQL and Redis. It crawls three sites: Homebrew (static HTML), crates.io (JavaScript, rendered with Playwright) and F-Droid (500+ paginated pages).

## Architecture
See docs/architecture.md (Mermaid diagrams render on GitHub).

## Requirements
Docker with Compose v2.

## Quick start
1. Copy .env.example to .env and edit the placeholders.
2. docker compose up --build
3. Open http://localhost:8080 and sign in with the admin or viewer account from .env (both are created from environment variables by the migrate service).

## Scaling workers
docker compose up -d --scale worker=4
Check the active worker count on the dashboard.

## Useful addresses
UI http://localhost:8080 | API docs http://localhost:8080/api/docs | RabbitMQ http://localhost:15672

## Crawls, tests and benchmark
- Start a crawl from the UI, or: python scripts/ctl.py start <site_key>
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