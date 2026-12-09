import re

from scraper.graph import traverse
from scraper.graph.facts import merge_subgraphs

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
FROM_CHUNKS = """
SELECT n.id FROM kg_evidence v JOIN kg_node n ON n.id = v.node_id
WHERE v.chunk_id = ANY(%(chunks)s) AND n.type = 'Package'
UNION
SELECT e.src_id FROM kg_evidence v JOIN kg_edge e ON e.id = v.edge_id WHERE v.chunk_id = ANY(%(chunks)s)
LIMIT %(limit)s
"""


# Where the graph walk starts: nodes the question names, then the packages the retrieved chunks are about.
def seeds(conn, question: str, chunks: list[dict], limit: int = MAX_SEEDS) -> list[int]:
    rows = conn.execute(
        LEXICAL, {'names': phrases(question), 'question': question.casefold(), 'limit': limit}
    ).fetchall()
    if any(r['type'] == 'Package' for r in rows):
        # The question names a package: a hub it also mentions ('Homebrew formula') must not take over.
        rows = [r for r in rows if r['type'] == 'Package' or r['degree'] <= HUB_DEGREE]
    found = [r['id'] for r in rows]
    ids = [c['id'] for c in chunks if isinstance(c['id'], int)]
    if ids:
        found += [
            r['id'] for r in conn.execute(FROM_CHUNKS, {'chunks': ids, 'limit': limit}).fetchall()
        ]
    return list(dict.fromkeys(found))[:limit]


# The part of the graph around a question: a walk of `depth` steps from every seed, joined into one subgraph.
def subgraph_for(conn, question: str, chunks: list[dict], depth: int = GRAPH_DEPTH) -> dict:
    parts = [traverse.neighbors(conn, seed, depth=depth) for seed in seeds(conn, question, chunks)]
    return merge_subgraphs(parts) if parts else {'nodes': [], 'edges': [], 'truncated': False}
