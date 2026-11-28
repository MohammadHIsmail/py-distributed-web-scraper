from uuid import UUID

from scraper.common.db import pool


# Only the columns the UI needs; the sites' crawl configuration stays on the server.
def list_sites() -> list[dict]:
    with pool().connection() as conn:
        return conn.execute(
            'SELECT key, name, base_url, fetch_mode, rps FROM sites ORDER BY key'
        ).fetchall()


# total and finished come from subqueries per crawl, so the UI can draw a progress bar for each one.
def list_crawls(limit: int, offset: int) -> list[dict]:
    with pool().connection() as conn:
        return conn.execute(
            'SELECT c.*, (SELECT count(*) FROM crawl_urls u WHERE u.crawl_id = c.id) AS total, '
            "(SELECT count(*) FROM crawl_urls u WHERE u.crawl_id = c.id AND u.status NOT IN ('pending', 'in_progress')) "
            'AS finished FROM crawls c ORDER BY c.created_at DESC LIMIT %s OFFSET %s',
            (limit, offset),
        ).fetchall()


# One crawl with its URL counts per status and its 20 most recent errors, for the detail page.
def get_crawl_detail(crawl_id: UUID) -> dict | None:
    with pool().connection() as conn:
        crawl = conn.execute('SELECT * FROM crawls WHERE id = %s', (crawl_id,)).fetchone()
        if crawl is None:
            return None
        counts = {
            r['status']: r['n']
            for r in conn.execute(
                'SELECT status, count(*) AS n FROM crawl_urls WHERE crawl_id = %s GROUP BY status',
                (crawl_id,),
            )
        }
        errors = conn.execute(
            'SELECT url, status, attempts, last_error, updated_at FROM crawl_urls '
            'WHERE crawl_id = %s AND last_error IS NOT NULL ORDER BY updated_at DESC LIMIT 20',
            (crawl_id,),
        ).fetchall()
    total = sum(counts.values())
    # Finished means no longer pending or in progress (done, unchanged, removed, rejected, dead, ...).
    finished = total - counts.get('pending', 0) - counts.get('in_progress', 0)
    return {**crawl, 'counts': counts, 'total': total, 'finished': finished, 'errors': errors}


# Filtered by status ('open' or 'retried'), newest failures first.
def list_dead_letters(status: str, limit: int, offset: int) -> list[dict]:
    with pool().connection() as conn:
        return conn.execute(
            'SELECT id, crawl_id, site_key, url, attempts, last_error, failed_at, status FROM dead_letter_jobs '
            'WHERE status = %s ORDER BY failed_at DESC LIMIT %s OFFSET %s',
            (status, limit, offset),
        ).fetchall()
