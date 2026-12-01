from urllib.parse import urlsplit

from scraper.common.config import get_settings
from scraper.common.db import pool
from scraper.common.redis_client import redis_client
from scraper.crawler import process, publisher, state, storage
from scraper.crawler.fetch import HttpFetcher, PermanentRejection
from scraper.crawler.frontier import register_urls
from scraper.crawler.ratelimit import DomainRateLimiter
from scraper.crawler.robots import RobotsChecker, crawl_delay, is_allowed
from scraper.crawler.urlnorm import normalize_url

settings = get_settings()
_http = None
_browser = None


# Fetchers are created lazily and reused, so each worker process builds them only once.
def http_fetcher() -> HttpFetcher:
    global _http
    if _http is None:
        _http = HttpFetcher(settings.user_agent, settings.http_timeout_s)
    return _http


def browser_fetcher():
    global _browser
    if _browser is None:
        # Imported here so workers that only use plain HTTP never load Playwright.
        from scraper.crawler.fetch_browser import BrowserFetcher

        _browser = BrowserFetcher(settings.user_agent, settings.http_timeout_s)
    return _browser


# One job: check robots.txt, wait for the rate limit, fetch, store, then queue newly found links.
def run(crawl_id: str, url: str, depth: int, redelivered: bool) -> None:
    r = redis_client()
    with pool().connection() as conn:
        crawl = conn.execute('SELECT * FROM crawls WHERE id = %s', (crawl_id,)).fetchone()
        site = conn.execute('SELECT * FROM sites WHERE key = %s', (crawl['site_key'],)).fetchone()
    cfg, host = site['config'], urlsplit(url).hostname
    limiter = DomainRateLimiter(r)
    http = http_fetcher()

    # robots.txt goes through the same rate limiter, so it counts toward the site's request budget.
    def fetch_robots(robots_url: str) -> tuple[int, str]:
        limiter.acquire(host, float(site['rps']), max_wait_s=settings.rate_wait_max_s)
        res = http.fetch(robots_url)
        return res.status_code, res.text

    robots = RobotsChecker(r, fetch_robots, settings.user_agent, settings.robots_ttl_s)
    rules = robots.rules_for(url)
    if not is_allowed(rules, url, settings.user_agent):
        state.set_status(crawl_id, url, 'skipped_robots', 'disallowed by robots.txt')
        return
    rps = float(site['rps'])
    # Respect the site's Crawl-delay when it asks for a slower rate than the configured one.
    delay = crawl_delay(rules, settings.user_agent)
    if delay:
        rps = min(rps, 1.0 / delay)
    limiter.acquire(host, rps, max_wait_s=settings.rate_wait_max_s)

    page = storage.get_page(site['key'], url)
    # Incremental crawls send ETag / Last-Modified, so an unchanged page comes back as a cheap 304.
    conditional = crawl['mode'] == 'incremental' and page is not None
    if site['fetch_mode'] == 'browser':
        b = cfg.get('browser', {})
        result = browser_fetcher().fetch(
            url,
            b.get('wait_selector'),
            b.get('scroll', 0),
            b.get('wait_idle', False),
            b.get('api_marker'),
            b.get('api_allow', []),
        )
    else:
        result = http.fetch(
            url,
            page['etag'] if conditional else None,
            page['last_modified'] if conditional else None,
        )

    # Decide what the response means: unchanged, redirect, removed, permanent error, or a page to process.
    if result.status_code == 304:
        children = storage.touch_unchanged(page['id'])
        status = 'unchanged'
    elif 300 <= result.status_code < 400 and result.location:
        children = [normalize_url(result.location, base=url)]
        status = 'done'
    elif result.status_code in (404, 410):
        storage.mark_removed(site['key'], url)
        children, status = [], 'removed'
    elif result.status_code >= 400:
        raise PermanentRejection(f'HTTP {result.status_code}')
    else:
        children = process.process_page(crawl, site, url, result)
        status = 'done'

    # register_urls returns only URLs not seen before, so each URL is queued once per crawl.
    new_urls = register_urls(
        r, dict(crawl), cfg, children, depth + 1, republish_pending=redelivered
    )
    for new_url in new_urls:
        publisher.publish_url(crawl_id, new_url, depth + 1)
    # Marked last: if the worker dies before this line, the job is redelivered and safely repeated.
    state.set_status(crawl_id, url, status)
