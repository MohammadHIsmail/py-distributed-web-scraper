MAX_DEPTH = 3
EDGE_LIMIT = 500

# Walks the graph in both directions from one node, at most `depth` steps.
#  - path: the nodes already on this walk, so a cycle is never followed twice.
#  - hub cap: a node with more than `hub` edges (the MIT License, a registry) is shown but not walked
#    through, otherwise every question would reach the whole graph. The start node is always walked.
#  - edge types can be limited, and the number of nodes is capped.
#  - when the number of nodes is capped, each registry (or node type) keeps a share
WALK = """
WITH RECURSIVE walk(node_id, depth, path) AS (
    SELECT %(start)s::bigint, 0, ARRAY[%(start)s::bigint]
  UNION ALL
    SELECT CASE WHEN e.src_id = w.node_id THEN e.dst_id ELSE e.src_id END,
           w.depth + 1,
           w.path || CASE WHEN e.src_id = w.node_id THEN e.dst_id ELSE e.src_id END
    FROM walk w
    JOIN kg_edge e ON e.src_id = w.node_id OR e.dst_id = w.node_id
    WHERE w.depth < %(depth)s
      AND (%(types)s::text[] IS NULL OR e.type = ANY(%(types)s))
      AND NOT (CASE WHEN e.src_id = w.node_id THEN e.dst_id ELSE e.src_id END) = ANY(w.path)
      AND (w.depth = 0 OR
           (SELECT count(*) FROM kg_edge h WHERE h.src_id = w.node_id OR h.dst_id = w.node_id) <= %(hub)s)
)
SELECT id, type, key, name, props, depth
FROM (
    SELECT n.id, n.type, n.key, n.name, n.props, min(w.depth) AS depth,
           CASE WHEN n.type = 'Package' THEN split_part(n.key, ':', 1) ELSE n.type END AS kind
    FROM walk w JOIN kg_node n ON n.id = w.node_id
    GROUP BY n.id
) found
ORDER BY depth, row_number() OVER (PARTITION BY depth, kind ORDER BY id), id
LIMIT %(limit)s
"""

EDGES = """
SELECT e.id, e.type, e.src_id AS src, e.dst_id AS dst, e.props,
       (SELECT max(v.strength) FROM kg_evidence v WHERE v.edge_id = e.id) AS strength,
       coalesce((SELECT jsonb_agg(jsonb_build_object('url', v.source_url, 'span', v.span, 'chunk_id', v.chunk_id,
                                                     'strength', v.strength)
                                  ORDER BY v.id)
                 FROM kg_evidence v WHERE v.edge_id = e.id), '[]'::jsonb) AS evidence
FROM kg_edge e
WHERE e.src_id = ANY(%(ids)s) AND e.dst_id = ANY(%(ids)s)
  AND (%(types)s::text[] IS NULL OR e.type = ANY(%(types)s))
ORDER BY e.id LIMIT %(limit)s
"""


# Returns {'nodes': [...with their depth], 'edges': [...with their evidence], 'truncated': bool}.
# The edges are all edges between the nodes found, not only the ones the walk used.
def neighbors(
    conn,
    node_id: int,
    *,
    depth: int = 2,
    edge_types: list[str] | None = None,
    limit: int = 200,
    hub_degree: int = 50,
) -> dict:
    params = {
        'start': node_id,
        'depth': max(0, min(depth, MAX_DEPTH)),
        'types': edge_types or None,
        'hub': hub_degree,
        'limit': limit + 1,
    }
    rows = conn.execute(WALK, params).fetchall()
    truncated = len(rows) > limit
    rows = rows[:limit]
    if not rows:
        return {'nodes': [], 'edges': [], 'truncated': False}
    edges = conn.execute(
        EDGES, {'ids': [r['id'] for r in rows], 'types': edge_types or None, 'limit': EDGE_LIMIT}
    ).fetchall()
    return {
        'nodes': [dict(r) for r in rows],
        'edges': [dict(e) for e in edges],
        'truncated': truncated,
    }


# Nodes whose name or alias contains the text, best first: an exact name, then the most connected.
def search_nodes(conn, text: str, limit: int = 20) -> list[dict]:
    like = '%' + text.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
    rows = conn.execute(
        """
        SELECT n.id, n.type, n.key, n.name,
               (SELECT count(*) FROM kg_edge e WHERE e.src_id = n.id OR e.dst_id = n.id) AS degree
        FROM kg_node n
        WHERE n.name ILIKE %(like)s
           OR EXISTS (SELECT 1 FROM kg_alias a WHERE a.node_id = n.id AND a.alias ILIKE %(like)s)
        ORDER BY (lower(n.name) = lower(%(text)s)) DESC, degree DESC, n.id
        LIMIT %(limit)s
        """,
        {'like': like, 'text': text, 'limit': limit},
    ).fetchall()
    return [dict(r) for r in rows]


# One node with its other spellings and a few pieces of evidence. None if there is no such node.
def node_detail(conn, node_id: int) -> dict | None:
    node = conn.execute(
        'SELECT id, type, key, name, props FROM kg_node WHERE id = %s', (node_id,)
    ).fetchone()
    if node is None:
        return None
    aliases = conn.execute(
        'SELECT alias FROM kg_alias WHERE node_id = %s ORDER BY alias', (node_id,)
    ).fetchall()
    evidence = conn.execute(
        'SELECT source_url AS url, span, document_version FROM kg_evidence WHERE node_id = %s ORDER BY id LIMIT 20',
        (node_id,),
    ).fetchall()
    return {
        **node,
        'aliases': [a['alias'] for a in aliases],
        'evidence': [dict(e) for e in evidence],
    }


# All evidence of one edge: the page, the exact quote, and the version of the page it came from.
def edge_evidence(conn, edge_id: int) -> list[dict] | None:
    if conn.execute('SELECT 1 FROM kg_edge WHERE id = %s', (edge_id,)).fetchone() is None:
        return None
    rows = conn.execute(
        'SELECT source_url AS url, span, document_version, chunk_id FROM kg_evidence WHERE edge_id = %s ORDER BY id',
        (edge_id,),
    ).fetchall()
    return [dict(r) for r in rows]
