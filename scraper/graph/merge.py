from scraper.graph import store

# The only columns moved by name below; never taken from outside.
COLUMNS = ('node_id', 'edge_id')


# Moves the evidence of one node or edge to another. A row the target already has (same page, version and
# quote) is dropped instead of moved, because the unique indexes allow one of each.
def move_evidence(conn, column: str, old: int, new: int) -> None:
    assert column in COLUMNS
    conn.execute(
        f'DELETE FROM kg_evidence v WHERE v.{column} = %s AND EXISTS ('
        f'SELECT 1 FROM kg_evidence w WHERE w.{column} = %s AND w.document_id = v.document_id '
        'AND w.document_version = v.document_version AND md5(w.span) = md5(v.span))',
        (old, new),
    )
    conn.execute(f'UPDATE kg_evidence SET {column} = %s WHERE {column} = %s', (new, old))


# Folds node `drop` into node `keep` (same type): its spellings become aliases of `keep`, its edges are re-made
# on `keep` (an edge that already exists is not doubled and the evidence of both is kept), and the node is
# deleted. The merge is written to kg_merge_log with the rule 'llm' and `note` in place of a page URL.
# Returns False when there is nothing to do (a node is gone, the types differ).
def merge_nodes(conn, keep: int, drop: int, note: str) -> bool:
    a = conn.execute('SELECT type FROM kg_node WHERE id = %s', (keep,)).fetchone()
    b = conn.execute('SELECT type, name FROM kg_node WHERE id = %s', (drop,)).fetchone()
    if keep == drop or a is None or b is None or a['type'] != b['type']:
        return False
    store.add_alias(conn, keep, b['name'])
    conn.execute(
        'INSERT INTO kg_alias (node_id, alias) SELECT %s, alias FROM kg_alias WHERE node_id = %s '
        'ON CONFLICT DO NOTHING',
        (keep, drop),
    )
    move_evidence(conn, 'node_id', drop, keep)
    edges = conn.execute(
        'SELECT id, type, src_id, dst_id, props FROM kg_edge WHERE src_id = %s OR dst_id = %s',
        (drop, drop),
    ).fetchall()
    for edge in edges:
        src = keep if edge['src_id'] == drop else edge['src_id']
        dst = keep if edge['dst_id'] == drop else edge['dst_id']
        if src == dst:
            continue  # the edge joined the two nodes: it disappears with the deleted node
        new = store.upsert_edge(conn, edge['type'], src, dst, edge['props'])
        move_evidence(conn, 'edge_id', edge['id'], new)
    conn.execute('UPDATE kg_merge_log SET node_id = %s WHERE node_id = %s', (keep, drop))
    store.log_merge(conn, keep, b['name'], 'llm', note)
    conn.execute(
        'DELETE FROM kg_node WHERE id = %s', (drop,)
    )  # cascades the rest of its edges and aliases
    return True
