# Distributed Web Scraper (Phases 1 and 2)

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

**Track: 1 (GraphRAG).** Declared on 7 December 2026.

Phase 2 adds cited answers over the crawled pages (RAG) and a knowledge graph with evidence (GraphRAG). It is switched on with `RAG_ENABLED=true` and `GRAPH_ENABLED=true`; with both off the crawler, API and UI behave as in Phase 1, except that the cleaner always adds rule-based derived package fields (name, license, keywords, categories, dependencies, repository) to each page. The documents are in `docs/phase2/`: start with `architecture.md`, then `decisions.md` and `graphrag-comparison.md`.

### How to run Part A (RAG)

1. In `.env` set `RAG_ENABLED=true` and the model settings: `EMBED_PROVIDER`, `EMBED_API_KEY`, `EMBED_MODEL`, `CHAT_PROVIDER`, `CHAT_API_KEY`, `CHAT_MODEL`, `EXTRACT_MODEL` and `MODEL_PRICES`. `.env` is never committed.
2. Start the services: `docker compose up -d --build embedder qa-worker api worker`.
3. Index the pages that are already crawled: `docker compose exec worker python -m scraper.rag.reindex`.
4. Open http://localhost:8080/ask and ask a question. Each claim links to the page and the quote that supports it.

Why pgvector and not a separate vector database: `docs/phase2/vector-store.md`.

### How to run Part C (GraphRAG)

1. In `.env` set `GRAPH_ENABLED=true` next to `RAG_ENABLED=true`, then start the extractor: `docker compose up -d --build extractor qa-worker api worker`.
2. Build the graph for the pages that are already indexed: `docker compose run --rm --no-deps worker python -m scraper.graph.backfill`. This calls the extraction model for every passage that is not in the cache, so it costs money (about 1 USD for the 922 pages of this project: the last full rebuild cost 1.08 USD). Run it only when you mean to.
3. Add the links between package pages: `docker compose run --rm --no-deps worker python -m scraper.graph.link_edges`.
4. After an upgrade that changed the extraction prompt (strength scores), run step 2 again: every passage is asked again, so it costs about as much as the first build. Then merge look-alike keywords, categories and licenses: `docker compose run --rm --no-deps worker python -m scraper.graph.lookalikes` shows the estimate, add `--yes` to run it.
5. Optional: embed the node cards so a question can reach nodes by meaning. It matters only if you set `GRAPH_VECTOR_SEEDS` above 0; the default is 0, because 3 scored lower in the evaluation. `docker compose run --rm --no-deps worker python -m scraper.graph.embed_nodes` shows the estimate, add `--yes` to run it. Run it again after new pages are extracted.
6. Optional, for broad questions: `docker compose run --rm --no-deps worker python -m scraper.graph.build_communities` shows the number of communities and the estimated cost; add `--yes` to write the reports, then set `GLOBAL_SEARCH_ENABLED=true` and restart `qa-worker`. See `docs/phase2/handbook-alignment.md`.
7. Open http://localhost:8080/ask and choose GraphRAG, or http://localhost:8080/graph to see nodes, edges and the quote behind each edge.

### Evaluation

These commands run on the host, from the repository root, in a Python 3.12 environment with the project installed (`pip install -e ".[dev]"`); the containers do not have `eval/`. `python -m scraper.evaluation.run --label graph-A --mode graph --profile A` asks the 30 questions in `eval/questions.json` through the API and writes `eval/results/graph-A.json`. `python -m scraper.evaluation.compare` and `python -m scraper.evaluation.diff` compare runs, and `python -m scraper.evaluation.handcheck` makes the sheet for the hand check of the judge. Results: `eval/results/`, summary in `docs/phase2/graphrag-comparison.md`.

### Run the demo from a database dump

The crawled data, the vectors and the graph are in a database dump that is handed in with the submission (it is not in the repository). You need Docker with Compose v2 and, for the check in step 2, Python 3.12 with the project installed (`pip install -e ".[dev]"`). The two scripts are PowerShell scripts (Windows PowerShell 5.1 or `pwsh`); steps for another shell are below. With the dump in `data/demo.dump`:

1. `.\scripts\demo_restore.ps1 -Dump data\demo.dump` creates `.env` from `.env.demo` on the first run (use `.env.demo` here, not `.env.example`). Replace every `<...>` value: your own admin and viewer accounts (use e-mail addresses other than `admin@example.com` and `viewer@example.com`, because the restored database keeps the accounts of the machine that made the dump) and your OpenAI key. Also replace the `change-me` passwords and `JWT_SECRET` if the machine is reachable by others. Run the script again; it restores the database and starts the stack.
2. `python scripts/demo_check.py`, run from the repository root, reads the viewer account from `.env` (`API_URL` defaults to `http://localhost:8080/api`) and asks the questions in `eval/demo_questions.txt` in both modes and checks that every claim is cited. It makes a few model calls (a few cents).
3. Open http://localhost:8080/ask and http://localhost:8080/graph.

`scripts/demo_dump.ps1` makes the dump from a running system.

Without PowerShell, do what `demo_restore.ps1` does by hand: create `.env` from `.env.demo` and fill it, `docker compose up -d postgres redis rabbitmq`, `docker compose cp data/demo.dump postgres:/tmp/demo.dump`, `docker compose exec -T postgres pg_restore -U scraper -d scraper --clean --if-exists --no-owner /tmp/demo.dump` (warnings are normal on an empty database), then `docker compose up -d --build`.
