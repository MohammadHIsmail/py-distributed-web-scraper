import argparse

from scraper.common.config import get_settings
from scraper.common.db import pool

SQL = """
SELECT DISTINCT c.document_version_id AS id
FROM chunks c JOIN documents d ON d.id = c.document_id AND d.current_version_id = c.document_version_id
WHERE c.profile = %s ORDER BY 1 LIMIT %s
"""


# Queues graph extraction for every document version that is already indexed. The indexer queues it for
# new versions by itself; this is for the pages crawled before GRAPH_ENABLED was switched on.
def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        '--limit', type=int, default=1_000_000, help='try with 20 first to see the cost'
    )
    args = parser.parse_args()
    with pool().connection() as conn:
        ids = [
            r['id']
            for r in conn.execute(SQL, (get_settings().chunk_profile, args.limit)).fetchall()
        ]
    from scraper.crawler.celery_app import app

    for version_id in ids:
        app.send_task('graph.extract_version', args=[version_id], queue='extract')
    print(f'queued {len(ids)} document versions')


if __name__ == '__main__':
    main()
