# Queues indexing for every current version that has no chunks yet
import argparse

from scraper.common.config import get_settings
from scraper.common.db import pool
from scraper.rag.publish import enqueue_index


def pending_versions(conn, profile: str, everything: bool) -> list[int]:
    rows = conn.execute(
        "SELECT d.current_version_id AS id FROM documents d WHERE d.status = 'active' "
        'AND d.current_version_id IS NOT NULL AND (%s OR NOT EXISTS ('
        'SELECT 1 FROM chunks c WHERE c.document_version_id = d.current_version_id AND c.profile = %s)) '
        'ORDER BY d.current_version_id',
        (everything, profile),
    ).fetchall()
    return [r['id'] for r in rows]


def main() -> None:
    parser = argparse.ArgumentParser(description='Queue indexing jobs for current versions.')
    parser.add_argument(
        '--all', action='store_true', help='also re-queue versions that already have chunks'
    )
    parser.add_argument(
        '--profile',
        choices=['A', 'B'],
        default=None,
        help='chunking profile (default: CHUNK_PROFILE)',
    )
    args = parser.parse_args()
    profile = args.profile or get_settings().chunk_profile
    with pool().connection() as conn:
        ids = pending_versions(conn, profile, args.all)
    for version_id in ids:
        enqueue_index(version_id, profile)
    print(f'queued {len(ids)} versions')


if __name__ == '__main__':
    main()
