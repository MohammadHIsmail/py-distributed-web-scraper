MAX_DEPTH = 3
EDGE_LIMIT = 500

# Walks the graph in both directions from one node, at most `depth` steps.
#  - path: the nodes already on this walk, so a cycle is never followed twice.
#  - hub cap: a node with more than `hub` edges (the MIT License, a registry) is shown but not walked
#    through, otherwise every question would reach the whole graph. The start node is always walked.
#  - edge types can be limited, and the number of nodes is capped.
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
SELECT n.id, n.type, n.key, n.name, n.props, min(w.depth) AS depth
FROM walk w JOIN kg_node n ON n.id = w.node_id
GROUP BY n.id ORDER BY min(w.depth), n.id LIMIT %(limit)s
"""

EDGES = """
SELECT e.id, e.type, e.src_id AS src, e.dst_id AS dst, e.props,
       coalesce((SELECT jsonb_agg(jsonb_build_object('url', v.source_url, 'span', v.span, 'chunk_id', v.chunk_id)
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
