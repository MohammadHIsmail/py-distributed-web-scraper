from types import SimpleNamespace

import pytest

from scraper.crawler import ratelimit
from scraper.crawler.ratelimit import DomainRateLimiter, RateLimitTimeout


# Stands in for Redis: pttl answers the pause key, and the token bucket script answers the queued waits.
class FakeRedis:
    def __init__(self, paused_ms=-2, waits=()):
        self.paused_ms = paused_ms
        self.waits = list(waits)

    def pttl(self, key):
        return self.paused_ms

    def register_script(self, source):
        return lambda keys, args: str(self.waits.pop(0) if self.waits else 0)


# A clock that only moves when the code sleeps, so the tests run instantly.
@pytest.fixture
def clock(monkeypatch):
    now = [0.0]
    sleeps = []

    def sleep(seconds):
        sleeps.append(seconds)
        now[0] += seconds

    monkeypatch.setattr(ratelimit, 'time', SimpleNamespace(monotonic=lambda: now[0], sleep=sleep))
    return sleeps


def test_a_short_wait_is_slept_out(clock):
    limiter = DomainRateLimiter(FakeRedis(waits=[0.5, 0]))
    limiter.acquire('t.test', 1.0, max_wait_s=2.0)
    assert len(clock) == 1
    assert 0.5 <= clock[0] < 0.6


def test_a_long_pause_gives_the_job_back_at_once(clock):
    limiter = DomainRateLimiter(FakeRedis(paused_ms=5000))
    with pytest.raises(RateLimitTimeout) as caught:
        limiter.acquire('t.test', 1.0, max_wait_s=2.0)
    assert caught.value.wait == 5.0
    assert clock == []  # the worker did not sleep: it is free to take another job


def test_a_busy_bucket_gives_up_once_the_wait_limit_is_reached(clock):
    limiter = DomainRateLimiter(FakeRedis(waits=[0.9] * 5))
    with pytest.raises(RateLimitTimeout) as caught:
        limiter.acquire('t.test', 1.0, max_wait_s=2.0)
    assert caught.value.wait == 0.9
    assert len(clock) == 2  # it slept twice (about 1.8 s), the third wait would pass the limit
