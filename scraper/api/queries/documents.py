from uuid import UUID

from scraper.common.db import pool

# Shared by the count query and the page query, so total always matches the rows being paged.
# A NULL site means 'all sites'.
LIST_FILTER = 'd.status = %(status)s AND (%(site)s::text IS NULL OR d.site_key = %(site)s::text)'


# Returns the total as well as one page, so the UI can show how many pages exist.
def list_documents(site: str | None, status: str, limit: int, offset: int) -> dict:
    params = {'site': site, 'status': status, 'limit': limit, 'offset': offset}
    with pool().connection() as conn:
        # The f-strings only insert the constant LIST_FILTER; user input always goes through %(name)s parameters.
        total = conn.execute(
            f'SELECT count(*) AS n FROM documents d WHERE {LIST_FILTER}', params
        ).fetchone()['n']
        items = conn.execute(
            'SELECT d.id, d.site_key, d.url, d.status, d.page_id, v.title, v.version_number, v.crawled_at '
            f'FROM documents d LEFT JOIN document_versions v ON v.id = d.current_version_id WHERE {LIST_FILTER} '
            'ORDER BY d.url LIMIT %(limit)s OFFSET %(offset)s',
            params,
        ).fetchall()
    return {'items': items, 'total': total, 'limit': limit, 'offset': offset}


# A version with its ordered content blocks. The leading underscore marks a helper used only in this file.
def _version_with_blocks(conn, version_id: int) -> dict:
    version = conn.execute(
        'SELECT id, version_number, title, content_hash, crawl_id, crawled_at, fields FROM document_versions WHERE id = %s',
        (version_id,),
    ).fetchone()
    blocks = conn.execute(
        'SELECT position, type, level, text, data FROM content_blocks WHERE version_id = %s ORDER BY position',
        (version_id,),
    ).fetchall()
    return {**version, 'blocks': blocks}


# The current version with its blocks, plus the links found on the page when that version was stored.
def get_document(document_id: UUID) -> dict | None:
    with pool().connection() as conn:
        doc = conn.execute('SELECT * FROM documents WHERE id = %s', (document_id,)).fetchone()
        if doc is None or doc['current_version_id'] is None:
            return None
        current = _version_with_blocks(conn, doc['current_version_id'])
        links = conn.execute(
            'SELECT target_url, link_text FROM links WHERE fetch_id = (SELECT fetch_id FROM document_versions '
            'WHERE id = %s) ORDER BY position',
            (doc['current_version_id'],),
        ).fetchall()
    return {
        'id': doc['id'],
        'site': doc['site_key'],
        'url': doc['url'],
        'status': doc['status'],
        'page_id': doc['page_id'],
        'current': current,
        'links': links,
    }


# Newest version first. The content of one version is fetched separately with get_version.
def list_versions(document_id: UUID) -> list[dict]:
    with pool().connection() as conn:
        return conn.execute(
            'SELECT version_number, title, content_hash, crawl_id, crawled_at FROM document_versions '
            'WHERE document_id = %s ORDER BY version_number DESC',
            (document_id,),
        ).fetchall()


# Any past version by number: old versions are never edited or deleted.
def get_version(document_id: UUID, number: int) -> dict | None:
    with pool().connection() as conn:
        row = conn.execute(
            'SELECT id FROM document_versions WHERE document_id = %s AND version_number = %s',
            (document_id, number),
        ).fetchone()
        return _version_with_blocks(conn, row['id']) if row else None


# The latest stored raw HTML of a page, for the raw-HTML view in the UI.
def get_raw_page(page_id: int) -> dict | None:
    with pool().connection() as conn:
        return conn.execute(
            'SELECT p.id AS page_id, p.url, f.crawl_id, f.fetched_at, f.status_code, f.final_url, f.headers, '
            'f.duration_ms, f.html_sha256, f.html FROM pages p JOIN fetches f ON f.page_id = p.id '
            'WHERE p.id = %s ORDER BY f.fetched_at DESC LIMIT 1',
            (page_id,),
        ).fetchone()
