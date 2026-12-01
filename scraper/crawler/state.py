from scraper.common.db import pool
from scraper.crawler.urlnorm import url_hash


# Claims a job and counts the attempt in a single UPDATE. Returns the attempt number, or None when
# the URL already finished, so a duplicate or redelivered message does nothing.
def begin(crawl_id: str, url: str) -> int | None:
    with pool().connection() as conn:
        row = conn.execute(
            "UPDATE crawl_urls SET status = 'in_progress', attempts = attempts + 1, updated_at = now() "
            "WHERE crawl_id = %s AND url_hash = %s AND status IN ('pending', 'in_progress') "
            'RETURNING attempts',
            (crawl_id, url_hash(url)),
        ).fetchone()
    return row['attempts'] if row else None


# A job given back because its site's rate limit was busy: undo the attempt that begin() counted, so
# waiting for a turn never uses up the attempts meant for real failures.
def release(crawl_id: str, url: str) -> None:
    with pool().connection() as conn:
        conn.execute(
            "UPDATE crawl_urls SET status = 'pending', attempts = greatest(attempts - 1, 0), "
            'updated_at = now() '
            "WHERE crawl_id = %s AND url_hash = %s AND status IN ('pending', 'in_progress')",
            (crawl_id, url_hash(url)),
        )


def set_status(crawl_id: str, url: str, status: str, error: str | None = None) -> None:
    with pool().connection() as conn:
        conn.execute(
            'UPDATE crawl_urls SET status = %s, last_error = coalesce(%s, last_error), updated_at = now() '
            'WHERE crawl_id = %s AND url_hash = %s',
            (status, error, crawl_id, url_hash(url)),
        )


# A failed attempt goes back to 'pending', so the crawl is not completed while retries remain.
def record_failure(crawl_id: str, url: str, error: str) -> None:
    set_status(crawl_id, url, 'pending', error)


# After the last attempt the job is parked in dead_letter_jobs, where the UI can list and retry it.
# ON CONFLICT keeps one row per URL if the same job fails again.
def dead_letter(crawl_id: str, url: str, depth: int, attempts: int, error: str) -> None:
    with pool().connection() as conn:
        site_key = conn.execute(
            'SELECT site_key FROM crawls WHERE id = %s', (crawl_id,)
        ).fetchone()['site_key']
        conn.execute(
            'INSERT INTO dead_letter_jobs (crawl_id, site_key, url, url_hash, depth, attempts, last_error) '
            'VALUES (%s, %s, %s, %s, %s, %s, %s) '
            'ON CONFLICT (crawl_id, url_hash) DO UPDATE SET attempts = EXCLUDED.attempts, '
            "last_error = EXCLUDED.last_error, status = 'open', failed_at = now()",
            (crawl_id, site_key, url, url_hash(url), depth, attempts, error),
        )
        conn.execute(
            "UPDATE crawl_urls SET status = 'dead', last_error = %s, updated_at = now() "
            'WHERE crawl_id = %s AND url_hash = %s',
            (error, crawl_id, url_hash(url)),
        )


# Called after every job: the crawl completes when no URL is pending or in progress.
# The status = 'running' condition means a crawl that is not running is never marked completed.
def after_job(crawl_id: str) -> None:
    with pool().connection() as conn:
        open_jobs = conn.execute(
            "SELECT count(*) AS n FROM crawl_urls WHERE crawl_id = %s AND status IN ('pending', 'in_progress')",
            (crawl_id,),
        ).fetchone()['n']
        if open_jobs == 0:
            conn.execute(
                "UPDATE crawls SET status = 'completed', finished_at = now() "
                "WHERE id = %s AND status = 'running'",
                (crawl_id,),
            )
