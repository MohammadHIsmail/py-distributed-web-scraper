import argparse
import hashlib

from psycopg.types.json import Jsonb

from scraper.common.db import pool
from scraper.graph.lookalike_clusters import find_clusters, parse_merges
from scraper.graph.merge import merge_nodes
from scraper.rag import prompts
from scraper.rag.models.factory import get_chat
from scraper.rag.usage import cost_usd, record_usage

# a Package name has its registry in the key: never merged this way
TYPES = ['Keyword', 'Category', 'License']
# groups in one model call: the table of entries is sent in batches, not one call per pair
BATCH = 15
OUTPUT_TOKENS = 200

NODES = 'SELECT id, type, squeezed FROM kg_node WHERE type = ANY(%s) ORDER BY id'
DETAIL = """
SELECT n.id, n.type, n.name,
       (SELECT count(*) FROM kg_edge e WHERE e.dst_id = n.id) AS used_by,
       coalesce((SELECT array_agg(p.name ORDER BY p.id)
                 FROM (SELECT s.id, s.name FROM kg_edge e JOIN kg_node s ON s.id = e.src_id
                       WHERE e.dst_id = n.id ORDER BY s.id LIMIT 3) p), '{}') AS examples
FROM kg_node n WHERE n.id = ANY(%s)
"""


def find_groups(conn) -> list[list[int]]:
    return find_clusters([dict(r) for r in conn.execute(NODES, (TYPES,)).fetchall()])


# The groups as the model reads them: type, name, how many packages use the name, and a few of them.
def groups_text(conn, groups: list[list[int]]) -> str:
    rows = {r['id']: r for r in conn.execute(DETAIL, ([i for g in groups for i in g],)).fetchall()}
    out = []
    for number, group in enumerate(groups, 1):
        out.append(f'Group {number}')
        for i in group:
            r = rows[i]
            used = f'used by {r["used_by"]} packages' + (
                f', for example {", ".join(r["examples"])}' if r['examples'] else ''
            )
            out.append(f'- id {i} | {r["type"]} | "{r["name"]}" | {used}')
        out.append('')
    return '\n'.join(out)


# Queued job: one model call for a batch of groups. Merges the entries the model says are the same thing,
# after checking that every id is from the same group. `chat` can be passed in by tests.
def resolve_batch(groups: list[list[int]], chat=None) -> dict:
    with pool().connection() as conn:  # read only
        present = {
            r['id']
            for r in conn.execute(
                'SELECT id FROM kg_node WHERE id = ANY(%s)', ([i for g in groups for i in g],)
            ).fetchall()
        }
        live = [g for g in groups if all(i in present for i in g)]
        if not live:
            return {'status': 'stale', 'merged': 0}  # an earlier merge or a prune removed them
        chat = chat or get_chat('extract')
        system = prompts.load('lookalike_system')
        user = prompts.load('lookalike_user').replace('{groups}', groups_text(conn, live))
        key = hashlib.sha256(f'{chat.model}|{system}|{user}'.encode()).hexdigest()
        hit = conn.execute(
            'SELECT result FROM extraction_cache WHERE text_key = %s', (key,)
        ).fetchone()
    if hit:
        reply, tin, tout, tcached = hit['result']['text'], 0, 0, 0
    else:
        done = chat.complete(system, user, json_mode=True, temperature=0.0, max_tokens=800)
        reply, tin, tout, tcached = (
            done.text,
            done.input_tokens,
            done.output_tokens,
            done.cached_tokens,
        )
    merges = parse_merges(reply, live)
    merged = 0
    with pool().connection() as conn, conn.transaction():
        if not hit:
            conn.execute(
                'INSERT INTO extraction_cache (text_key, result) VALUES (%s, %s) ON CONFLICT DO NOTHING',
                (key, Jsonb({'text': reply})),
            )
            record_usage(conn, 'lookalike', chat.model, tin, tout, tcached)
        for item in merges:
            for drop in item['merge']:
                if merge_nodes(conn, item['keep'], drop, f'llm: {item["reason"]}'):
                    merged += 1
    return {'status': 'done', 'groups': len(live), 'merged': merged, 'cached': bool(hit)}


# Session 18, entity resolution, final resort: names the rules left apart but that look alike are sent to a
# model in batches, with how often each is used and by whom, and it says which are the same thing.
# Without --yes it only shows the number of groups and the estimated cost.
def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--max-usd', type=float, default=0.10)
    parser.add_argument('--yes', action='store_true', help='queue the model calls')
    args = parser.parse_args()
    chat = get_chat('extract')
    with pool().connection() as conn:
        groups = find_groups(conn)
        batches = [groups[i : i + BATCH] for i in range(0, len(groups), BATCH)]
        tokens_in = sum(
            (len(prompts.load('lookalike_system')) + len(groups_text(conn, b))) // 4
            for b in batches
        )
    estimate = cost_usd(chat.model, tokens_in, len(batches) * OUTPUT_TOKENS)
    print(
        f'{len(groups)} groups of look-alike names in {len(batches)} model calls: '
        f'about {tokens_in} input tokens, about {estimate:.4f} USD with {chat.model}'
    )
    if not args.yes:
        print('nothing was sent; add --yes to ask the model')
        return
    if estimate > args.max_usd:
        raise SystemExit(f'the estimate is above --max-usd {args.max_usd}; nothing was started')
    from scraper.crawler.celery_app import app

    for batch in batches:
        app.send_task('graph.resolve_lookalikes', args=[batch], queue='extract')
    print(f'queued {len(batches)} jobs')


if __name__ == '__main__':
    main()
