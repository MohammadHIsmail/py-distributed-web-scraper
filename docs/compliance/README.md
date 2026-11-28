# Compliance

This project crawls three public sites at low rates, honors their robots.txt files, identifies itself on every request, and keeps the data it stores to what the assignment needs.

## Per-site sheets

| Site | Sheet | robots.txt snapshot | Terms evidence |
| --- | --- | --- | --- |
| Homebrew (static HTML) | [homebrew.md](homebrew.md) | [homebrew-robots-2026-11-28.txt](homebrew-robots-2026-11-28.txt) | see the sheet |
| crates.io (JavaScript) | [crates.md](crates.md) | [crates-robots-2026-11-28.txt](crates-robots-2026-11-28.txt) | usage policies and data access policy PDFs in this folder |
| F-Droid (paginated) | [fdroid.md](fdroid.md) | [fdroid-robots-2026-11-28.txt](fdroid-robots-2026-11-28.txt) | About and Docs PDFs in this folder; [instructor's answer](fdroid-instructor-answer.md) |

## How the code enforces it

- robots.txt is fetched per host, cached in Redis, and checked before every page request. A successful file is followed. A 4xx response (file not found) means no restrictions, following the standard convention. A 5xx response or a network error is treated as "everything disallowed", and that failure is cached for only 5 minutes so a temporary outage does not block a site for long. Disallowed URLs are recorded as `skipped_robots`.
- The robots.txt request itself goes through the same per-domain rate limiter as page requests.
- A `Crawl-delay` in robots.txt lowers the rate. The per-domain token bucket is stored in Redis and shared by every worker, so adding workers does not raise a site's request rate.
- A 429 or 503 response that carries `Retry-After` pauses the whole host, not only the one URL. Other retries use exponential backoff with jitter, limited by `MAX_ATTEMPTS`.
- Scope limits keep crawls small and on topic: a URL is only queued if its host is in `allowed_hosts`, its path matches `url_include` and does not match `url_exclude`, it is within `max_depth`, and the crawl has not reached `max_pages`.
- Every request carries a descriptive User-Agent with a contact address: plain HTTP requests (including robots.txt) set it as a default header, and the browser used for the JavaScript site is created with the same User-Agent, so it is also sent on the page's own API requests.
- A response with a client error other than 404, 410 or 429 (for example a 403) is recorded as `rejected` and is never retried or bypassed, and a page that fails schema validation is rejected instead of stored. There are no logins, no proxies and no User-Agent rotation.
- The browser blocks images, media and fonts, and for crates.io it blocks every background API call except the one that carries the crate data.
- The local test server and saved HTML files are used for development, tests, failure demonstrations and the benchmark, so the real sites only see the crawls needed for the demo and the sample export.

## Data handling

- Only what the assignment needs is stored and exported, and the sample export is kept to the required size.
- The source URL is kept with every document as attribution.
- If a site owner asks us to stop, crawling that site stops immediately and its data is deleted on request.
- Scraped data and raw HTML are not published. The repository contains code, configuration, small test fixtures and one small sample export.
- F-Droid data is used for coursework and retrieval only, never to train or fine-tune a model (see the F-Droid sheet).

## Re-checking

Policies change. Before a real crawl, fetch each robots.txt again and compare it with the saved snapshot. If a rule that affects us appears, stop and review that site.
