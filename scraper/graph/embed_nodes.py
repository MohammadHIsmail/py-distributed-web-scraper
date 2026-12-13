import argparse

from scraper.common.config import get_settings
from scraper.common.db import pool
from scraper.graph.cards import cards
from scraper.rag import cache
from scraper.rag.indexer import batches
from scraper.rag.models.factory import get_embedder
from scraper.rag.usage import cost_usd, record_usage

TODO = """
SELECT id FROM kg_node WHERE type <> 'Registry' AND (%(every)s OR embedding IS NULL) ORDER BY id LIMIT %(limit)s
"""


# Embeds the card of every node that has no vector yet (a Registry node is a hub, never a starting point).
# The vectors are what the graph walk uses to find its starting nodes by meaning. The embedding cache is the
# same one the indexer uses, so running this twice costs nothing the second time.
# With yes=False it only counts the nodes and estimates the cost.
def run(*, yes: bool, every: bool = False, limit: int = 1_000_000) -> dict:
    s = get_settings()
    embedder = get_embedder()
    with pool().connection() as conn:
        ids = [r['id'] for r in conn.execute(TODO, {'every': every, 'limit': limit}).fetchall()]
        text = cards(conn, ids)
        keys = {i: cache.text_key(embedder.model, s.embed_dim, text[i]) for i in ids}
        cached = cache.get_many(conn, list(set(keys.values())))
    fresh_texts = {k: text[i] for i, k in keys.items() if k not in cached}
    tokens_guess = sum(len(t) for t in fresh_texts.values()) // 4
    summary = {
        'nodes': len(ids),
        'to_embed': len(fresh_texts),
        'tokens_guess': tokens_guess,
        'usd_guess': cost_usd(embedder.model, tokens_guess, 0),
        'model': embedder.model,
    }
    if not yes:
        return summary
    fresh: dict[str, list[float]] = {}
    tokens = 0
    for part in batches(list(fresh_texts.items()), s.embed_batch):
        vectors, used = embedder.embed([t for _, t in part])
        tokens += used
        fresh.update({k: v for (k, _), v in zip(part, vectors, strict=True)})
    every_vector = {**cached, **fresh}
    with pool().connection() as conn, conn.transaction():
        if fresh:
            cache.put_many(conn, embedder.model, fresh)
            record_usage(conn, 'embed_node', embedder.model, tokens, 0)
        with conn.cursor() as cur:
            cur.executemany(
                'UPDATE kg_node SET embedding = %s::vector WHERE id = %s',
                [(cache.to_literal(every_vector[keys[i]]), i) for i in ids],
            )
    return {**summary, 'embedded': len(ids), 'tokens': tokens}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--yes', action='store_true', help='really call the embedding model')
    parser.add_argument(
        '--all', action='store_true', help='embed every node again, not only new ones'
    )
    parser.add_argument('--limit', type=int, default=1_000_000)
    args = parser.parse_args()
    out = run(yes=args.yes, every=args.all, limit=args.limit)
    print(
        f'{out["nodes"]} nodes, {out["to_embed"]} cards not in the embedding cache '
        f'(about {out["tokens_guess"]} tokens, about {out["usd_guess"]:.4f} USD with {out["model"]})'
    )
    if args.yes:
        print(f'embedded {out["embedded"]} nodes, {out["tokens"]} new tokens')
    else:
        print('nothing was sent; add --yes to embed')


if __name__ == '__main__':
    main()
