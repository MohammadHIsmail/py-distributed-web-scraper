import hashlib

from psycopg.types.json import Jsonb

from scraper.common.db import pool
from scraper.crawler.urlnorm import url_hash


# All SQL for pages, fetches, links and document versions lives here. Functions that take `conn`
# run inside the caller's transaction; the others open their own connection.
def get_page(site_key: str, url: str):
    with pool().connection() as conn:
        return conn.execute(
            'SELECT * FROM pages WHERE site_key = %s AND url_hash = %s', (site_key, url_hash(url))
        ).fetchone()


def save_fetch(
    conn, crawl_id: str, site_key: str, url: str, result, html: str, links: list[dict]
) -> tuple[int, int]:
    # Upsert the page: crawling the same URL again updates one row (and revives a removed page).
    page_id = conn.execute(
        'INSERT INTO pages (site_key, url, url_hash, etag, last_modified) VALUES (%s, %s, %s, %s, %s) '
        'ON CONFLICT (site_key, url_hash) DO UPDATE SET etag = EXCLUDED.etag, '
        "last_modified = EXCLUDED.last_modified, last_seen_at = now(), status = 'active', removed_at = NULL "
        'RETURNING id',
        (
            site_key,
            url,
            url_hash(url),
            result.headers.get('etag'),
            result.headers.get('last-modified'),
        ),
    ).fetchone()['id']
    # One fetch row per (crawl, page): a redelivered job overwrites it instead of duplicating it.
    fetch_id = conn.execute(
        'INSERT INTO fetches (page_id, crawl_id, status_code, final_url, headers, html, html_sha256, duration_ms) '
        'VALUES (%s, %s, %s, %s, %s, %s, %s, %s) '
        'ON CONFLICT (crawl_id, page_id) DO UPDATE SET fetched_at = now(), '
        'status_code = EXCLUDED.status_code, final_url = EXCLUDED.final_url, headers = EXCLUDED.headers, '
        'html = EXCLUDED.html, html_sha256 = EXCLUDED.html_sha256, duration_ms = EXCLUDED.duration_ms '
        'RETURNING id',
        (
            page_id,
            crawl_id,
            result.status_code,
            result.final_url,
            Jsonb(result.headers),
            html,
            hashlib.sha256(html.encode()).hexdigest(),
            result.duration_ms,
        ),
    ).fetchone()['id']
    # Replace this fetch's links, so a retry never leaves duplicates.
    conn.execute('DELETE FROM links WHERE fetch_id = %s', (fetch_id,))
    with conn.cursor() as cur:
        cur.executemany(
            'INSERT INTO links (fetch_id, position, source_page_id, target_url, target_url_hash, link_text) '
            'VALUES (%s, %s, %s, %s, %s, %s)',
            [
                (
                    fetch_id,
                    i,
                    page_id,
                    link['target_url'],
                    url_hash(link['target_url']),
                    link['link_text'],
                )
                for i, link in enumerate(links)
            ],
        )
    return page_id, fetch_id


# Creates the document row once (its id comes from site + URL) and locks it, so two workers
# cannot add versions to the same document at the same time.
def ensure_document(conn, doc_id, page_id: int, site_key: str, url: str) -> None:
    conn.execute(
        'INSERT INTO documents (id, page_id, site_key, url) VALUES (%s, %s, %s, %s) ON CONFLICT (id) DO NOTHING',
        (doc_id, page_id, site_key, url),
    )
    conn.execute('SELECT id FROM documents WHERE id = %s FOR UPDATE', (doc_id,))


def latest_version(conn, doc_id):
    return conn.execute(
        'SELECT version_number, content_hash FROM document_versions WHERE document_id = %s '
        'ORDER BY version_number DESC LIMIT 1',
        (doc_id,),
    ).fetchone()


# Stores a new version with its content blocks and points the document at it. Old versions are kept.
def add_version(
    conn, doc_id, number: int, cleaned, crawl_id: str, fetch_id: int, crawled_at
) -> int:
    version_id = conn.execute(
        'INSERT INTO document_versions (document_id, version_number, title, content_hash, crawl_id, '
        'fetch_id, crawled_at, fields, body_text) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id',
        (
            doc_id,
            number,
            cleaned.title,
            cleaned.content_hash,
            crawl_id,
            fetch_id,
            crawled_at,
            Jsonb(cleaned.fields),
            cleaned.body_text,
        ),
    ).fetchone()['id']
    with conn.cursor() as cur:
        cur.executemany(
            'INSERT INTO content_blocks (version_id, position, type, level, text, data) '
            'VALUES (%s, %s, %s, %s, %s, %s)',
            [
                (version_id, i, b['type'], b['level'], b['text'], Jsonb(b['data']))
                for i, b in enumerate(cleaned.blocks)
            ],
        )
    conn.execute(
        "UPDATE documents SET current_version_id = %s, status = 'active' WHERE id = %s",
        (version_id, doc_id),
    )
    return version_id


def keep_active(conn, doc_id) -> None:
    conn.execute("UPDATE documents SET status = 'active' WHERE id = %s", (doc_id,))


# The page was fetched but nothing changed: record that it was seen and return the links of the
# previous fetch, so the crawl can keep following them.
def touch_unchanged(page_id: int) -> list[str]:
    with pool().connection() as conn:
        conn.execute('UPDATE pages SET last_seen_at = now() WHERE id = %s', (page_id,))
        rows = conn.execute(
            'SELECT DISTINCT target_url FROM links WHERE fetch_id = '
            '(SELECT id FROM fetches WHERE page_id = %s ORDER BY fetched_at DESC LIMIT 1)',
            (page_id,),
        ).fetchall()
    return [r['target_url'] for r in rows]


# The page is gone from the site: keep all history and only change the status.
def mark_removed(site_key: str, url: str) -> None:
    with pool().connection() as conn:
        conn.execute(
            "UPDATE pages SET status = 'removed', removed_at = now() WHERE site_key = %s AND url_hash = %s",
            (site_key, url_hash(url)),
        )
        conn.execute(
            "UPDATE documents SET status = 'removed' WHERE site_key = %s AND url = %s",
            (site_key, url),
        )
