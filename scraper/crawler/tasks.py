import json
import random
import socket
import threading
import time
from urllib.parse import urlsplit

import psycopg
from celery.signals import worker_ready
from psycopg_pool import PoolTimeout

from scraper.common.config import get_settings
from scraper.common.redis_client import redis_client
from scraper.crawler import pipeline, state
from scraper.crawler.backoff import backoff_delay
from scraper.crawler.celery_app import app
from scraper.crawler.fetch import PermanentRejection
from scraper.crawler.ratelimit import DomainRateLimiter, RateLimitTimeout

settings = get_settings()

# Errors that mean 'PostgreSQL could not be reached' (a restart, a dropped connection, an exhausted pool),
# as opposed to a problem with the page itself.
DB_UNAVAILABLE = (psycopg.OperationalError, PoolTimeout)
# How many times a job is put back on the queue when the database is down at its start. The waits grow
# from 5 s to 60 s, so this covers a database outage of about five minutes.
DB_RETRIES = 8


# One Celery task per URL. Celery's own retry limit is off (max_retries=None) because retries are
# limited by our attempt counter in the database, which survives worker restarts.
@app.task(bind=True, name='crawl.process_url', max_retries=None)
def process_url(self, crawl_id: str, url: str, depth: int) -> None:
    try:
        _process(self, crawl_id, url, depth)
    except DB_UNAVAILABLE as exc:
        # The database was unreachable, at the start of the job or while it was running (the failure
        # handling needs the database too). Put the job back on the queue instead of losing it: Celery
        # acknowledges a task that fails with an unexpected error, and the URL would stay 'in_progress'
        # for ever. The next try claims the URL again, because begin() accepts 'in_progress' rows.
        raise self.retry(
            countdown=min(60, 5 * 2**self.request.retries), exc=exc, max_retries=DB_RETRIES
        ) from exc


def _process(self, crawl_id: str, url: str, depth: int) -> None:
    # RabbitMQ flags a job as redelivered when its previous worker died before acknowledging it.
    redelivered = bool((self.request.delivery_info or {}).get('redelivered'))
    # begin() counts this attempt in PostgreSQL and returns None if the URL already finished.
    attempts = state.begin(crawl_id, url)
    if attempts is None:  # already finished earlier: duplicate or redelivered job
        state.after_job(crawl_id)
        return
    if attempts > settings.max_attempts:  # e.g. the job keeps killing its worker
        state.dead_letter(crawl_id, url, depth, attempts, 'exceeded attempts (worker crash loop?)')
        state.after_job(crawl_id)
        return
    try:
        pipeline.run(crawl_id, url, depth, redelivered)
    except PermanentRejection as exc:  # a 403, a schema failure: retrying cannot help
        state.set_status(crawl_id, url, 'rejected', str(exc))
    except DB_UNAVAILABLE:
        # Not the page's fault, so it does not count as a failed attempt; process_url puts the job back.
        raise
    except RateLimitTimeout as exc:
        # The site's rate limit is busy for longer than a worker should wait. Give the job back so this
        # worker can take a URL of another site, and try this one again a little later. Waiting for a
        # turn is not a failed attempt, so the attempt counted by begin() is undone.
        state.release(crawl_id, url)
        delay = min(30.0, max(1.0, exc.wait)) + random.uniform(0, 1)
        raise self.retry(countdown=delay, exc=exc) from exc
    # Any other error is retried with exponential backoff until max_attempts, then dead-lettered.
    except Exception as exc:
        message = f'{type(exc).__name__}: {exc}'
        state.record_failure(crawl_id, url, message)
        if attempts >= settings.max_attempts:
            state.dead_letter(crawl_id, url, depth, attempts, message)
            state.after_job(crawl_id)
            return
        # A 429/503 can carry Retry-After: pause the whole domain, not just this one URL.
        retry_after = getattr(exc, 'retry_after', None)
        if retry_after:
            DomainRateLimiter(redis_client()).pause(urlsplit(url).hostname, retry_after)
        delay = backoff_delay(
            attempts, settings.backoff_base_s, settings.backoff_cap_s, retry_after
        )
        raise self.retry(countdown=delay, exc=exc) from exc
    state.after_job(crawl_id)


# Each worker refreshes a Redis key that expires after 30 s, so the UI can list live workers.
@worker_ready.connect
def start_heartbeat(**_kwargs) -> None:
    name = socket.gethostname()

    def beat() -> None:
        r = redis_client()
        while True:
            r.set(f'worker:{name}', json.dumps({'name': name, 'at': time.time()}), ex=30)
            time.sleep(10)

    threading.Thread(target=beat, daemon=True).start()
