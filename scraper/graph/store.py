from psycopg.types.json import Jsonb


def find_by_alias(conn, node_type: str, alias: str, key_prefix: str | None = None) -> dict | None:
    return conn.execute(
        'SELECT n.* FROM kg_alias a JOIN kg_node n ON n.id = a.node_id '
        'WHERE n.type = %s AND lower(a.alias) = lower(%s) '
        'AND (%s::text IS NULL OR starts_with(n.key, %s)) ORDER BY n.id LIMIT 1',
        (node_type, alias, key_prefix, key_prefix),
    ).fetchone()


def find_by_key(conn, node_type: str, key: str) -> dict | None:
    return conn.execute(
        'SELECT * FROM kg_node WHERE type = %s AND key = %s', (node_type, key)
    ).fetchone()


def find_by_squeezed(
    conn, node_type: str, squeezed: str, key_prefix: str | None = None
) -> dict | None:
    return conn.execute(
        'SELECT * FROM kg_node WHERE type = %s AND squeezed = %s '
        'AND (%s::text IS NULL OR starts_with(key, %s)) ORDER BY id LIMIT 1',
        (node_type, squeezed, key_prefix, key_prefix),
    ).fetchone()


def insert_node(conn, node_type: str, key: str, name: str, squeezed: str, props: dict) -> int:
    return conn.execute(
        'INSERT INTO kg_node (type, key, name, squeezed, props) VALUES (%s, %s, %s, %s, %s) '
        'ON CONFLICT (type, key) DO UPDATE SET props = kg_node.props || EXCLUDED.props RETURNING id',
        (node_type, key, name, squeezed, Jsonb(props)),
    ).fetchone()['id']


# Adds properties (a version, a description) to a node without losing the ones it already has.
def merge_props(conn, node_id: int, props: dict) -> None:
    if props:
        conn.execute(
            'UPDATE kg_node SET props = props || %s WHERE id = %s', (Jsonb(props), node_id)
        )


def add_alias(conn, node_id: int, alias: str) -> None:
    conn.execute(
        'INSERT INTO kg_alias (node_id, alias) VALUES (%s, %s) ON CONFLICT DO NOTHING',
        (node_id, alias),
    )


def log_merge(conn, node_id: int, surface: str, rule: str, source_url: str) -> None:
    conn.execute(
        'INSERT INTO kg_merge_log (node_id, surface, rule, source_url) VALUES (%s, %s, %s, %s)',
        (node_id, surface, rule, source_url),
    )


# The same (type, src, dst, props) is one edge, so extracting a page twice adds no duplicate.
def upsert_edge(conn, edge_type: str, src_id: int, dst_id: int, props: dict) -> int:
    return conn.execute(
        'INSERT INTO kg_edge (type, src_id, dst_id, props) VALUES (%s, %s, %s, %s) '
        'ON CONFLICT (type, src_id, dst_id, props) DO UPDATE SET type = EXCLUDED.type RETURNING id',
        (edge_type, src_id, dst_id, Jsonb(props)),
    ).fetchone()['id']


# Exactly one of node_id and edge_id. The unique indexes make a repeat a no-op.
def add_evidence(
    conn,
    *,
    node_id: int | None = None,
    edge_id: int | None = None,
    document_id,
    document_version: int,
    chunk_id: int | None,
    source_url: str,
    span: str,
    strength: int | None = None,
) -> None:
    # A repeat of the same evidence changes nothing, except that it can add the strength a first run lacked.
    conflict = (
        'ON CONFLICT (edge_id, document_id, document_version, md5(span)) WHERE edge_id IS NOT NULL '
        'DO UPDATE SET strength = coalesce(EXCLUDED.strength, kg_evidence.strength)'
        if edge_id is not None
        else 'ON CONFLICT DO NOTHING'
    )
    conn.execute(
        'INSERT INTO kg_evidence '
        '(node_id, edge_id, document_id, document_version, chunk_id, source_url, span, strength) '
        f'VALUES (%s, %s, %s, %s, %s, %s, %s, %s) {conflict}',
        (node_id, edge_id, document_id, document_version, chunk_id, source_url, span, strength),
    )
