from urllib.parse import urlsplit

from scraper.common.db import pool
from scraper.crawler.urlnorm import url_hash


# Scope rules from config/sites.yml: allowed host, optional include and exclude path prefixes.
def in_scope(url: str, site_cfg: dict) -> bool:
    parts = urlsplit(url)
    if parts.hostname not in site_cfg.get('allowed_hosts', []):
        return False
    path = parts.path or '/'
    include = site_cfg.get('url_include') or []
    exclude = site_cfg.get('url_exclude') or []
    if include and not any(path.startswith(p) for p in include):
        return False
    return not any(path.startswith(p) for p in exclude)


# Filters one page's links down to the new, in-scope ones, records them in PostgreSQL (the source
# of truth) and in the Redis seen set (a fast pre-filter), and returns what must be published.
def register_urls(
    redis, crawl: dict, site_cfg: dict, urls: list[str], depth: int, republish_pending: bool = False
) -> list[str]:
    # Returns the URLs that must be published to the queue.
    if depth > crawl['max_depth']:
        return []
    # The seen set is a cheap duplicate check shared by every worker of this crawl.
    key = 'seen:' + str(crawl['id'])
    candidates: dict[str, str] = {}  # url hash -> url, in order, in scope only
    for url in urls:
        if in_scope(url, site_cfg):
            candidates.setdefault(url_hash(url), url)
    hashes = list(candidates)
    if hashes and not republish_pending:
        known = redis.smismember(key, hashes)  # one Redis round trip for the whole page
        # smismember returns one flag per hash, so the lengths always match. strict=True turns a
        # mismatch into an error instead of silently dropping the unchecked URLs.
        hashes = [h for h, seen in zip(hashes, known, strict=True) if not seen]
    if not hashes:
        return []
    publish: list[str] = []
    with pool().connection() as conn:
        used = conn.execute(
            'SELECT count(*) AS n FROM crawl_urls WHERE crawl_id = %s', (crawl['id'],)
        ).fetchone()['n']
        # Never register more URLs than the crawl's max_pages allows.
        room = max(crawl['max_pages'] - used, 0)
        new_hashes = hashes[:room]
        inserted: set[str] = set()
        if new_hashes:  # one INSERT for all new links of the page, not one per link
            rows = conn.execute(
                'INSERT INTO crawl_urls (crawl_id, url_hash, url, depth) '
                'SELECT %s::uuid, t.h, t.u, %s::int FROM unnest(%s::text[], %s::text[]) AS t(h, u) '
                'ON CONFLICT DO NOTHING RETURNING url_hash',
                (crawl['id'], depth, new_hashes, [candidates[h] for h in new_hashes]),
            ).fetchall()
            inserted = {r['url_hash'] for r in rows}
            publish += [candidates[h] for h in new_hashes if h in inserted]
            # Mark as seen only after the rows are saved, so a crash cannot lose a URL.
            redis.sadd(key, *new_hashes)
        if republish_pending:  # after a crash: children registered earlier but never published
            leftovers = [h for h in hashes if h not in inserted]
            if leftovers:
                rows = conn.execute(
                    "SELECT url_hash FROM crawl_urls WHERE crawl_id = %s AND status = 'pending' "
                    'AND url_hash = ANY(%s)',
                    (crawl['id'], leftovers),
                ).fetchall()
                pending = {r['url_hash'] for r in rows}
                publish += [candidates[h] for h in leftovers if h in pending]
    return publish
