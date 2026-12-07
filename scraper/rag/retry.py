import logging

import psycopg
from psycopg.types.json import Jsonb
from psycopg_pool import PoolTimeout

from scraper.common.config import get_settings
from scraper.common.db import pool
from scraper.crawler.backoff import backoff_delay
from scraper.crawler.ratelimit import RateLimitTimeout
from scraper.rag.models.base import InvalidResponse, ModelError

log = logging.getLogger(__name__)
RETRYABLE = (ModelError, InvalidResponse, RateLimitTimeout, psycopg.OperationalError, PoolTimeout)


# Decides what to do after a failed attempt. Pure, so it is easy to test.
# Returns ('retry', seconds_to_wait) or ('dead', None).
def next_step(attempt: int, max_attempts: int, exc: Exception) -> tuple[str, float | None]:
    if getattr(exc, 'retryable', True) is False or attempt >= max_attempts:
        return 'dead', None
    wait = getattr(exc, 'retry_after', None) or getattr(exc, 'wait', None)
    return 'retry', backoff_delay(attempt, base=2.0, cap=120.0, retry_after=wait)


def dead_letter(queue: str, job: str, arg, error: str, attempts: int) -> None:
    with pool().connection() as conn:
        conn.execute(
            'INSERT INTO model_dead_letters (queue, job, arg, error, attempts) VALUES (%s, %s, %s, %s, %s)',
            (queue, job, Jsonb(arg), error[:2000], attempts),
        )


# Runs one job inside a Celery task (bind=True). A failure that can pass (rate limit, timeout, server
# error, a malformed reply, the database restarting) is retried with exponential backoff and jitter.
# When attempts run out, or the error cannot pass (a bad key), the job is written to
# model_dead_letters instead of being lost.
def run_job(task, queue: str, job: str, arg, fn, on_dead=None):
    attempt = task.request.retries + 1
    limit = get_settings().model_job_attempts
    try:
        return fn()
    except RETRYABLE as exc:
        action, wait = next_step(attempt, limit, exc)
        if action == 'retry':
            log.warning('%s %s failed (attempt %s): %s', job, arg, attempt, exc)
            raise task.retry(countdown=wait, exc=exc, max_retries=limit - 1) from exc
        dead_letter(queue, job, arg, f'{type(exc).__name__}: {exc}', attempt)
        if on_dead:
            on_dead(f'{type(exc).__name__}: {exc}')
        log.error('%s %s dead-lettered: %s', job, arg, exc)
        return None
