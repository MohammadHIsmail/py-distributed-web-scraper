from scraper.graph.node_text import RELATIONS, node_text

NODES = """
SELECT n.id, n.type, n.key, n.name, n.props,
       coalesce((SELECT array_agg(a.alias ORDER BY a.alias) FROM kg_alias a WHERE a.node_id = n.id),
                '{}') AS aliases
FROM kg_node n WHERE n.id = ANY(%s) ORDER BY n.id
"""
LINKS = """
SELECT e.src_id AS node_id, e.type, o.name
FROM kg_edge e JOIN kg_node o ON o.id = e.dst_id
WHERE e.src_id = ANY(%s) AND e.type = ANY(%s)
ORDER BY e.src_id, e.type, o.name
"""


# {node id: card text} for the given nodes.
def cards(conn, ids: list[int]) -> dict[int, str]:
    if not ids:
        return {}
    links: dict[int, dict[str, list[str]]] = {}
    for row in conn.execute(LINKS, (ids, [t for t, _ in RELATIONS])).fetchall():
        links.setdefault(row['node_id'], {}).setdefault(row['type'], []).append(row['name'])
    return {
        n['id']: node_text(dict(n), links.get(n['id'], {}))
        for n in conn.execute(NODES, (ids,)).fetchall()
    }
