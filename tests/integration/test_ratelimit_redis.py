import time

from scraper.common.redis_client import redis_client
from scraper.crawler.ratelimit import DomainRateLimiter


# At 5 requests per second the first call is immediate and the next five wait about 0.2 s each.
def test_the_bucket_spaces_requests_by_the_rate():
    limiter = DomainRateLimiter(redis_client())
    start = time.monotonic()
    for _ in range(6):
        limiter.acquire('rate.test', 5.0)
    assert time.monotonic() - start >= 0.9  # the first is immediate, then five waits of about 0.2 s


# Two limiter objects (like two workers) on the same host must share one bucket through Redis.
def test_two_limiters_share_one_bucket():
    a, b = DomainRateLimiter(redis_client()), DomainRateLimiter(redis_client())
    start = time.monotonic()
    for limiter in (a, b, a, b, a, b):
        limiter.acquire('shared.test', 5.0)
    assert time.monotonic() - start >= 0.9


# A pause (set after a 429 or 503) must hold acquire() back even when the rate alone would allow it.
def test_a_pause_blocks_every_worker_for_that_host():
    limiter = DomainRateLimiter(redis_client())
    limiter.pause('paused.test', 0.5)
    start = time.monotonic()
    limiter.acquire('paused.test', 100.0)
    assert time.monotonic() - start >= 0.4


# Each host has its own bucket, so a slow site never delays another one.
def test_different_hosts_do_not_share_a_bucket():
    limiter = DomainRateLimiter(redis_client())
    limiter.acquire('one.test', 1.0)
    start = time.monotonic()
    limiter.acquire('two.test', 1.0)
    assert time.monotonic() - start < 0.5
