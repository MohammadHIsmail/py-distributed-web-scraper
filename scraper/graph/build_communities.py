import argparse

from psycopg.types.json import Jsonb

from scraper.common.db import pool
from scraper.graph import community_reports as reports
from scraper.graph.communities import detect
from scraper.graph.retrieval import HUB_DEGREE
from scraper.rag.models.factory import get_chat
from scraper.rag.usage import cost_usd

OUTPUT_TOKENS = 350  # a report is a title, a summary and a few findings

NODES = """
SELECT n.id FROM kg_node n
WHERE n.type <> 'Registry'
  AND (SELECT count(*) FROM kg_edge e
       WHERE (e.src_id = n.id OR e.dst_id = n.id) AND e.type <> 'LINKS_TO') <= %s
"""
EDGES = """
SELECT src_id, dst_id FROM kg_edge
WHERE type <> 'LINKS_TO' AND src_id = ANY(%(ids)s) AND dst_id = ANY(%(ids)s)
"""


def find_groups(conn, min_size: int) -> list[list[int]]:
    ids = [r['id'] for r in conn.execute(NODES, (HUB_DEGREE,)).fetchall()]
    pairs = [(r['src_id'], r['dst_id']) for r in conn.execute(EDGES, {'ids': ids}).fetchall()]
    return detect(ids, pairs, min_size=min_size)


# Session 18, steps 5 and 6: group the graph into communities (graph math, no model) and queue one
# report job per community. Hubs (the MIT license, a registry) and the links between pages are left out, or
# one giant group would swallow everything. Without --yes it only shows how many reports it would write and
# what they would cost; with --yes it refuses to start when the estimate is above --max-usd.
# A report that was written before for the same members is in the cache and costs nothing again.
def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--min-size', type=int, default=3)
    parser.add_argument('--max-communities', type=int, default=150)
    parser.add_argument('--max-usd', type=float, default=0.25)
    parser.add_argument(
        '--yes', action='store_true', help='store the communities and queue the reports'
    )
    args = parser.parse_args()
    chat = get_chat('extract')
    with pool().connection() as conn:
        groups = find_groups(conn, args.min_size)[: args.max_communities]
        tokens_in, fresh = 0, 0
        for group in groups:
            system, user = reports.report_prompt(conn, group)
            key = reports.cache_key(chat.model, system, user)
            if not conn.execute(
                'SELECT 1 FROM extraction_cache WHERE text_key = %s', (key,)
            ).fetchone():
                fresh += 1
                tokens_in += (len(system) + len(user)) // 4
    estimate = cost_usd(chat.model, tokens_in, fresh * OUTPUT_TOKENS)
    sizes = sorted((len(g) for g in groups), reverse=True)
    print(
        f'{len(groups)} communities (sizes {sizes[:8]}...), {fresh} reports not yet written: '
        f'about {tokens_in} input tokens, about {estimate:.3f} USD with {chat.model}'
    )
    if not args.yes:
        print('nothing was stored or sent; add --yes to write the reports')
        return
    if estimate > args.max_usd:
        raise SystemExit(f'the estimate is above --max-usd {args.max_usd}; nothing was started')
    with pool().connection() as conn, conn.transaction():
        conn.execute('DELETE FROM kg_community')
        ids = []
        for group in groups:
            degree = reports.degrees(conn, group)
            row = conn.execute(
                'INSERT INTO kg_community (size, urls) VALUES (%s, %s) RETURNING id',
                (len(group), Jsonb(reports.group_pages(conn, group, degree))),
            ).fetchone()
            with conn.cursor() as cur:
                cur.executemany(
                    'INSERT INTO kg_community_member (community_id, node_id) VALUES (%s, %s)',
                    [(row['id'], n) for n in group],
                )
            ids.append(row['id'])
    from scraper.crawler.celery_app import app

    for community_id in ids:
        app.send_task('graph.community_report', args=[community_id], queue='extract')
    print(f'queued {len(ids)} report jobs')


if __name__ == '__main__':
    main()
