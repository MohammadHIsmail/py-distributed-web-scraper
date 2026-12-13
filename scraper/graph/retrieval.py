import re

from scraper.graph import traverse
from scraper.graph.facts import merge_subgraphs, push_back
from scraper.rag.cache import to_literal

GRAPH_DEPTH = 2
MAX_SEEDS = 6
# A node linked to more nodes than this is a hub; the graph walk does not pass through one either.
HUB_DEGREE = 50


# Every name a question could be using: single words and runs of two or three words, written
# with spaces and with hyphens ('command line tool', 'command-line-tool'), all lowercase.
def phrases(question: str) -> list[str]:
    words = re.findall(r'[a-z0-9][a-z0-9_.+-]*', question.casefold())
    found: list[str] = []
    for size in (1, 2, 3, 4):
        for start in range(len(words) - size + 1):
            run = words[start : start + size]
            text = ' '.join(run)
            if size == 1 and len(text) < 3:
                continue
            variants = [text] if size == 1 else [text, '-'.join(run)]
            # A full stop that ends the sentence sticks to the last word ('2.0.'): try it without too.
            variants += [v.rstrip('.') for v in variants if v.endswith('.')]
            found.extend(variants)
    return list(dict.fromkeys(found))[:150]


LEXICAL = """
SELECT n.id, n.type,
       (SELECT count(*) FROM kg_edge e WHERE e.src_id = n.id OR e.dst_id = n.id) AS degree
FROM kg_node n
WHERE n.type <> 'Registry'
  AND (lower(n.name) = ANY(%(names)s)
       OR EXISTS (SELECT 1 FROM kg_alias a WHERE a.node_id = n.id AND lower(a.alias) = ANY(%(names)s))
       -- Long names are matched as text inside the question, so they do not depend on the number of words.
       OR (length(n.name) >= 20 AND position(lower(n.name) IN %(question)s) > 0)
       OR EXISTS (SELECT 1 FROM kg_alias a
                  WHERE a.node_id = n.id AND length(a.alias) >= 20
                    AND position(lower(a.alias) IN %(question)s) > 0))
ORDER BY (n.type = 'Package') DESC, degree DESC, n.id
LIMIT %(limit)s
"""
# The nodes whose card is closest in meaning to the question (Session 18, local search: the starting nodes).
NEAREST = """
SELECT n.id, n.type,
       (SELECT count(*) FROM kg_edge e WHERE e.src_id = n.id OR e.dst_id = n.id) AS degree
FROM kg_node n
WHERE n.embedding IS NOT NULL AND n.type <> 'Registry'
ORDER BY n.embedding <=> %(vec)s::vector, n.id
LIMIT %(limit)s
"""
FROM_CHUNKS = """
SELECT n.id FROM kg_evidence v JOIN kg_node n ON n.id = v.node_id
WHERE v.chunk_id = ANY(%(chunks)s) AND n.type = 'Package'
UNION
SELECT e.src_id FROM kg_evidence v JOIN kg_edge e ON e.id = v.edge_id WHERE v.chunk_id = ANY(%(chunks)s)
LIMIT %(limit)s
"""


# Where the graph walk starts, in two lists: the nodes the question names, then the packages the retrieved
# chunks are about.
# With `vector_seeds` and the question's vector, the nodes closest in meaning are added after those (at most
# `vector_seeds` more), so a question that does not use a node's exact name can still reach it. A hub found by
# meaning is dropped when a package is among the starting nodes, as for names.
def seed_groups(
    conn,
    question: str,
    chunks: list[dict],
    limit: int = MAX_SEEDS,
    qvec: list[float] | None = None,
    vector_seeds: int = 0,
) -> tuple[list[int], list[int]]:
    rows = conn.execute(
        LEXICAL, {'names': phrases(question), 'question': question.casefold(), 'limit': limit}
    ).fetchall()
    near = []
    if qvec is not None and vector_seeds > 0:
        near = conn.execute(NEAREST, {'vec': to_literal(qvec), 'limit': vector_seeds}).fetchall()
    if any(r['type'] == 'Package' for r in [*rows, *near]):
        # The question names a package: a hub it also mentions ('Homebrew formula') must not take over.
        rows = [r for r in rows if r['type'] == 'Package' or r['degree'] <= HUB_DEGREE]
        near = [r for r in near if r['type'] == 'Package' or r['degree'] <= HUB_DEGREE]
    named = [r['id'] for r in rows]
    found = list(named)
    ids = [c['id'] for c in chunks if isinstance(c['id'], int)]
    if ids:
        found += [
            r['id'] for r in conn.execute(FROM_CHUNKS, {'chunks': ids, 'limit': limit}).fetchall()
        ]
    found = list(dict.fromkeys(found))[:limit]
    named = [i for i in named if i in found]
    rest = [i for i in dict.fromkeys(found + [r['id'] for r in near]) if i not in named]
    return named, rest


# All the starting nodes in one list, the ones the question names first.
def seeds(
    conn,
    question: str,
    chunks: list[dict],
    limit: int = MAX_SEEDS,
    qvec: list[float] | None = None,
    vector_seeds: int = 0,
) -> list[int]:
    named, rest = seed_groups(conn, question, chunks, limit, qvec, vector_seeds)
    return named + rest


# The part of the graph around a question: a walk of `depth` steps from every seed, joined into one subgraph.
# A seed the question does not name starts one step farther away, so with 'what does adios2 depend on' the
# facts of adios2 come before those of the packages that only share the words 'depend on' (Session 18).
def subgraph_for(
    conn,
    question: str,
    chunks: list[dict],
    depth: int = GRAPH_DEPTH,
    qvec: list[float] | None = None,
    vector_seeds: int = 0,
) -> dict:
    named, rest = seed_groups(conn, question, chunks, qvec=qvec, vector_seeds=vector_seeds)
    parts = [traverse.neighbors(conn, seed, depth=depth) for seed in named]
    parts += [push_back(traverse.neighbors(conn, seed, depth=depth)) for seed in rest]
    return merge_subgraphs(parts) if parts else {'nodes': [], 'edges': [], 'truncated': False}
