from scraper.crawler.ratelimit import RateLimitTimeout
from scraper.rag.models.base import ModelError
from scraper.rag.retry import next_step


def test_a_failure_is_retried_until_attempts_run_out():
    assert next_step(1, 6, ModelError('x'))[0] == 'retry'
    assert next_step(6, 6, ModelError('x')) == ('dead', None)


def test_an_error_that_cannot_pass_goes_straight_to_dead_letters():
    assert next_step(1, 6, ModelError('bad key', retryable=False)) == ('dead', None)


def test_retry_after_is_respected():
    action, wait = next_step(2, 6, ModelError('429', retry_after=5.0))
    assert action == 'retry' and 5.0 <= wait <= 6.0


def test_rate_limit_wait_is_used():
    action, wait = next_step(1, 6, RateLimitTimeout('host', 3.0))
    assert action == 'retry' and 3.0 <= wait <= 4.0
