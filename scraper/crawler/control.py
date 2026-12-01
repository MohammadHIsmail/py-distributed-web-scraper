import uuid

from scraper.common.db import pool
from scraper.common.redis_client import redis_client
from scraper.crawler import publisher
from scraper.crawler.frontier import register_urls
from scraper.crawler.urlnorm import normalize_url


# Creates the crawl row and queues its seed URLs. The API calls this when someone starts a crawl.
def start_crawl(site_key: str, mode: str, created_by: int | None = None) -> str:
    crawl_id = str(uuid.uuid4())
    with pool().connection() as conn:
        site = conn.execute('SELECT * FROM sites WHERE key = %s', (site_key,)).fetchone()
        if site is None:
            raise ValueError(f'unknown site {site_key}')
        cfg = site['config']
        max_depth, max_pages = cfg.get('max_depth', 3), cfg.get('max_pages', 500)
        conn.execute(
            'INSERT INTO crawls (id, site_key, mode, max_depth, max_pages, created_by) '
            'VALUES (%s, %s, %s, %s, %s, %s)',
            (crawl_id, site_key, mode, max_depth, max_pages, created_by),
        )
        seeds = [normalize_url(s) for s in cfg['seeds']]
        if mode == 'incremental':
            # re-check every known active page, so changed and vanished pages are noticed
            rows = conn.execute(
                "SELECT url FROM pages WHERE site_key = %s AND status = 'active'", (site_key,)
            ).fetchall()
            seeds += [r['url'] for r in rows]
    # The crawl row is committed before anything is published, so a worker never sees an unknown crawl.
    crawl = {'id': crawl_id, 'max_depth': max_depth, 'max_pages': max_pages}
    for url in register_urls(redis_client(), crawl, cfg, seeds, depth=0):
        publisher.publish_url(crawl_id, url, 0)
    return crawl_id


# Re-queues a dead-lettered job once. The status = 'open' condition makes a double click a no-op.
def retry_dead_letter(dlq_id: int, user_id: int) -> bool:
    with pool().connection() as conn:
        row = conn.execute(
            "UPDATE dead_letter_jobs SET status = 'retried', retried_at = now(), retried_by = %s "
            "WHERE id = %s AND status = 'open' RETURNING crawl_id, url, url_hash, depth",
            (user_id, dlq_id),
        ).fetchone()
        if row is None:
            return False
        conn.execute(
            "UPDATE crawl_urls SET status = 'pending', attempts = 0, updated_at = now() "
            'WHERE crawl_id = %s AND url_hash = %s',
            (row['crawl_id'], row['url_hash']),
        )
        conn.execute(
            "UPDATE crawls SET status = 'running', finished_at = NULL "
            "WHERE id = %s AND status = 'completed'",
            (row['crawl_id'],),
        )
    # Published after the transaction commits, for the same reason as in start_crawl.
    publisher.publish_url(str(row['crawl_id']), row['url'], row['depth'])
    return True


# Re-publishes the jobs of a running crawl whose messages may be gone, for example after the broker was replaced
# with an empty queue. A URL is stale when it is still pending or in progress and no worker touched it for
# stale_after_s seconds, so jobs that are running or waiting for a retry are left alone. Touching updated_at here
# stops a second call from queuing the same URLs again. Returns None for an unknown crawl. A job whose message
# still exists would run twice: that is safe because the writes are idempotent, and it costs one extra fetch.
def requeue_stale(crawl_id: str, stale_after_s: int = 300) -> int | None:
    with pool().connection() as conn:
        if conn.execute('SELECT 1 FROM crawls WHERE id = %s', (crawl_id,)).fetchone() is None:
            return None
        rows = conn.execute(
            'UPDATE crawl_urls u SET updated_at = now() FROM crawls c '
            "WHERE u.crawl_id = c.id AND c.id = %s AND c.status = 'running' "
            "AND u.status IN ('pending', 'in_progress') "
            "AND u.updated_at < now() - %s::int * interval '1 second' "
            'RETURNING u.url, u.depth',
            (crawl_id, stale_after_s),
        ).fetchall()
    # Published after the transaction commits, for the same reason as in start_crawl.
    for row in rows:
        publisher.publish_url(crawl_id, row['url'], row['depth'])
    return len(rows)
