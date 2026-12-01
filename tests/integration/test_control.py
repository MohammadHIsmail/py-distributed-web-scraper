import pytest

from scraper.common.db import pool
from scraper.crawler import state
from scraper.crawler.control import requeue_stale, retry_dead_letter, start_crawl
from scraper.crawler.urlnorm import url_hash


# Inserts a crawl_urls row directly, so each test controls the state it starts from.
def add_url(crawl, url: str, status: str = 'pending') -> None:
    with pool().connection() as conn:
        conn.execute(
            'INSERT INTO crawl_urls (crawl_id, url_hash, url, depth, status) VALUES (%s, %s, %s, 0, %s)',
            (crawl['id'], url_hash(url), url, status),
        )


# 'published' is a fixture that records publish_url calls instead of talking to RabbitMQ.
def test_start_crawl_registers_and_publishes_the_seeds(site, published):
    crawl_id = start_crawl('t', 'full')
    assert published == [(crawl_id, 'http://t.test/items?page=1', 0)]
    with pool().connection() as conn:
        row = conn.execute(
            'SELECT status, max_pages FROM crawls WHERE id = %s', (crawl_id,)
        ).fetchone()
    assert row['status'] == 'running' and row['max_pages'] == 5


# An unknown site must fail before anything is created or queued.
def test_an_unknown_site_is_refused(published):
    with pytest.raises(ValueError):
        start_crawl('missing', 'full')
    assert published == []


# Incremental mode re-checks pages already stored, so the known page is queued again as a seed.
def test_an_incremental_crawl_rechecks_every_known_page(site, published):
    with pool().connection() as conn:
        conn.execute(
            "INSERT INTO pages (site_key, url, url_hash) VALUES ('t', 'http://t.test/known', %s)",
            (url_hash('http://t.test/known'),),
        )
    crawl_id = start_crawl('t', 'incremental')
    assert (crawl_id, 'http://t.test/known', 0) in published


# The second retry must return False: a dead-lettered job can be re-queued only once.
def test_dead_letter_retry_requeues_once_and_only_once(crawl, user, published):
    add_url(crawl, 'http://t.test/x', status='in_progress')
    state.dead_letter(crawl['id'], 'http://t.test/x', 0, 4, 'HTTP 503')
    with pool().connection() as conn:
        job_id = conn.execute('SELECT id FROM dead_letter_jobs').fetchone()['id']
        assert conn.execute('SELECT status FROM crawl_urls').fetchone()['status'] == 'dead'
    assert retry_dead_letter(job_id, user) is True
    assert retry_dead_letter(job_id, user) is False
    assert published == [(crawl['id'], 'http://t.test/x', 0)]
    with pool().connection() as conn:
        row = conn.execute('SELECT status, attempts FROM crawl_urls').fetchone()
    assert row['status'] == 'pending' and row['attempts'] == 0


# after_job runs after every job; the second call must not complete the crawl a second time.
def test_a_crawl_is_completed_exactly_once_when_nothing_is_left(crawl):
    add_url(crawl, 'http://t.test/x', status='done')
    state.after_job(crawl['id'])
    state.after_job(crawl['id'])
    with pool().connection() as conn:
        row = conn.execute('SELECT status, finished_at FROM crawls').fetchone()
    assert row['status'] == 'completed' and row['finished_at'] is not None


# One pending URL means the crawl is still running.
def test_a_crawl_with_pending_urls_is_not_completed(crawl):
    add_url(crawl, 'http://t.test/x', status='pending')
    state.after_job(crawl['id'])
    with pool().connection() as conn:
        assert conn.execute('SELECT status FROM crawls').fetchone()['status'] == 'running'


# Makes a URL look as if no worker touched it for the given number of seconds.
def age(crawl, url: str, seconds: int) -> None:
    with pool().connection() as conn:
        conn.execute(
            "UPDATE crawl_urls SET updated_at = now() - %s * interval '1 second' "
            'WHERE crawl_id = %s AND url_hash = %s',
            (seconds, crawl['id'], url_hash(url)),
        )


# Only unfinished URLs that nobody touched for a while are queued again, and a second call does not
# queue them twice (the first call touches them).
def test_requeue_publishes_only_stale_unfinished_urls(crawl, published):
    states = (('old', 'pending'), ('stuck', 'in_progress'), ('fresh', 'pending'), ('done', 'done'))
    for name, status in states:
        add_url(crawl, f'http://t.test/{name}', status=status)
    for name in ('old', 'stuck', 'done'):
        age(crawl, f'http://t.test/{name}', 900)
    assert requeue_stale(crawl['id'], 300) == 2
    assert sorted(published) == [
        (crawl['id'], 'http://t.test/old', 0),
        (crawl['id'], 'http://t.test/stuck', 0),
    ]
    published.clear()
    assert requeue_stale(crawl['id'], 300) == 0
    assert published == []


# An unknown crawl is reported as None (the API answers 404), and a finished crawl queues nothing.
def test_requeue_handles_unknown_and_finished_crawls(crawl, published):
    assert requeue_stale('00000000-0000-0000-0000-000000000000') is None
    add_url(crawl, 'http://t.test/x', status='pending')
    age(crawl, 'http://t.test/x', 900)
    with pool().connection() as conn:
        conn.execute("UPDATE crawls SET status = 'completed' WHERE id = %s", (crawl['id'],))
    assert requeue_stale(crawl['id'], 300) == 0
    assert published == []
