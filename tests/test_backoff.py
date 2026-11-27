from datetime import UTC, datetime

from scraper.crawler.backoff import backoff_delay, parse_retry_after

# A fixed 'now' keeps the HTTP-date test deterministic.
NOW = datetime(2026, 11, 25, 12, 0, 0, tzinfo=UTC)


def test_numeric_retry_after():
    assert parse_retry_after('5') == 5.0


def test_http_date_retry_after():
    assert parse_retry_after('Wed, 25 Nov 2026 12:00:30 GMT', NOW) == 30.0


def test_garbage_retry_after_is_ignored():
    assert parse_retry_after('soon') is None


# The delay is random, so the check repeats 50 times for each of attempts 1 to 11.
def test_delay_never_exceeds_the_cap():
    assert all(backoff_delay(a, 2.0, 60.0) <= 60.0 for a in range(1, 12) for _ in range(50))


# A server's Retry-After overrides the exponential delay.
def test_retry_after_wins_when_present():
    assert backoff_delay(1, 2.0, 60.0, retry_after=10.0) >= 10.0
