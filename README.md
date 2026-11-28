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
Local run on the `bench` test site (26 pages, 500 ms response delay, 3 runs per setting, per-site limit of 8 requests/s).

| Workers | Seconds | Pages/min | Speedup | Efficiency |
|--------:|--------:|----------:|--------:|-----------:|
| 1 | 16.3 | 95.6 | 1.00 | 1.00 |
| 2 | 8.2 | 189.2 | 1.99 | 1.00 |
| 4 | 6.2 | 250.0 | 2.63 | 0.66 |

Scaling is close to linear up to 2 workers. At 4 workers efficiency drops to 0.66: the shared per-site limit of 8 requests/s caps throughput, and the runs are short (26 pages), so start-up time is a large share of the total. Chart: docs/benchmark/benchmark.png. Autoscaler scale-up and scale-down log: docs/benchmark/autoscaler-log.txt. A 150-document-per-site sample of the crawled data is in data/sample_export.jsonl.

## Compliance
Summary: robots.txt is honored, a descriptive User-Agent with contact is sent, rates are limited per site, no logins or CAPTCHAs are bypassed. Details and evidence: docs/compliance/