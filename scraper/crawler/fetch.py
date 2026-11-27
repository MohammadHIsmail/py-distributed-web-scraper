import time
from dataclasses import dataclass, field

import httpx

from scraper.crawler.backoff import parse_retry_after

TEXT_TYPES = ('text/', 'application/xml', 'application/xhtml', 'application/json')


# Temporary failures (timeouts, 429, 5xx): the task retries these with backoff.
class RetryableError(Exception):
    def __init__(self, message: str, retry_after: float | None = None):
        super().__init__(message)
        self.retry_after = retry_after


# Failures that retrying cannot fix (a 403, an invalid page): the job is marked rejected.
class PermanentRejection(Exception):
    pass


# Everything the later stages need from a response, so they never touch httpx directly.
@dataclass
class FetchResult:
    url: str
    final_url: str
    status_code: int
    text: str = ''
    content: bytes = b''
    content_type: str = ''
    headers: dict = field(default_factory=dict)
    duration_ms: int = 0
    location: str | None = None


class HttpFetcher:
    def __init__(self, user_agent: str, timeout_s: float):
        self.client = httpx.Client(
            headers={
                'User-Agent': user_agent,
                'Accept': 'text/html,application/xhtml+xml,text/plain;q=0.9',
            },
            timeout=timeout_s,
            # Redirects are not followed here: the pipeline queues the target as its own URL, so the robots check
            # and the rate limit apply to it as well.
            follow_redirects=False,
        )

    def fetch(
        self, url: str, etag: str | None = None, last_modified: str | None = None
    ) -> FetchResult:
        # Conditional request: the server answers 304 with no body when the page has not changed.
        headers = {}
        if etag:
            headers['If-None-Match'] = etag
        if last_modified:
            headers['If-Modified-Since'] = last_modified
        start = time.monotonic()
        try:
            resp = self.client.get(url, headers=headers)
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            raise RetryableError(f'{type(exc).__name__}: {exc}') from exc
        elapsed = int((time.monotonic() - start) * 1000)
        # Rate-limited or overloaded answers are retried later; Retry-After feeds the backoff and the domain pause.
        if resp.status_code in (429, 502, 503, 504):
            raise RetryableError(
                f'HTTP {resp.status_code}',
                retry_after=parse_retry_after(resp.headers.get('Retry-After')),
            )
        content_type = resp.headers.get('content-type', '')
        return FetchResult(
            url=url,
            final_url=str(resp.url),
            status_code=resp.status_code,
            # Only text-like responses are decoded; binary bodies keep just the raw bytes.
            text=resp.text if content_type.startswith(TEXT_TYPES) else '',
            content=resp.content,
            content_type=content_type,
            headers={k.lower(): v for k, v in resp.headers.items()},
            duration_ms=elapsed,
            location=resp.headers.get('location'),
        )
