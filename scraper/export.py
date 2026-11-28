import json
import sys

from scraper.common.db import pool

DOCS = (
    'SELECT d.id, d.url, d.page_id, v.id AS version_id, v.version_number, v.title, v.content_hash, '
    'v.crawled_at, v.fields, v.fetch_id FROM documents d '
    'JOIN document_versions v ON v.id = d.current_version_id '
    "WHERE d.site_key = %s AND d.status = 'active' ORDER BY d.url LIMIT %s"
)


def export(per_site: int, site_keys: list[str], out=sys.stdout) -> None:
    with pool().connection() as conn:
        for site in site_keys:
            for doc in conn.execute(DOCS, (site, per_site)).fetchall():
                blocks = conn.execute(
                    'SELECT position, type, level, text, data FROM content_blocks '
                    'WHERE version_id = %s ORDER BY position',
                    (doc['version_id'],),
                ).fetchall()
                links = conn.execute(
                    'SELECT target_url, link_text FROM links WHERE fetch_id = %s ORDER BY position',
                    (doc['fetch_id'],),
                ).fetchall()
                versions = conn.execute(
                    'SELECT version_number, crawled_at, content_hash FROM document_versions '
                    'WHERE document_id = %s ORDER BY version_number',
                    (doc['id'],),
                ).fetchall()
                record = {
                    'id': doc['id'],
                    'site': site,
                    'url': doc['url'],
                    'title': doc['title'],
                    'version': doc['version_number'],
                    'content_hash': doc['content_hash'],
                    'crawled_at': doc['crawled_at'],
                    'fields': doc['fields'],
                    'blocks': blocks,
                    'links': links,
                }
                if len(versions) > 1:
                    record['versions'] = versions
                out.write(json.dumps(record, default=str) + '\n')


if __name__ == '__main__':
    export(int(sys.argv[1]), sys.argv[2:])
