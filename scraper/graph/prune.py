import logging

log = logging.getLogger(__name__)


# Edges with no evidence go first. A node goes when it has no evidence and no edge left: a node that
# only an evidenced edge still reaches is kept, so a live edge never points at nothing.
def prune_orphans(conn) -> dict:
    edges = conn.execute(
        'DELETE FROM kg_edge e WHERE NOT EXISTS (SELECT 1 FROM kg_evidence v WHERE v.edge_id = e.id)'
    ).rowcount
    nodes = conn.execute(
        'DELETE FROM kg_node n WHERE NOT EXISTS (SELECT 1 FROM kg_evidence v WHERE v.node_id = n.id) '
        'AND NOT EXISTS (SELECT 1 FROM kg_edge e WHERE e.src_id = n.id OR e.dst_id = n.id)'
    ).rowcount
    return {'edges': edges, 'nodes': nodes}


# Called right after a new version of a document has been written to the graph.
def prune_document(conn, document_id, keep_version: int) -> dict:
    evidence = conn.execute(
        'DELETE FROM kg_evidence WHERE document_id = %s AND document_version <> %s',
        (document_id, keep_version),
    ).rowcount
    return {'evidence': evidence, **prune_orphans(conn)}


# Evidence of documents that were removed, or that no longer exist: run it after a crawl.
def prune_removed(conn) -> dict:
    evidence = conn.execute(
        'DELETE FROM kg_evidence e WHERE NOT EXISTS ('
        ' SELECT 1 FROM documents d JOIN document_versions v ON v.id = d.current_version_id'
        " WHERE d.id = e.document_id AND d.status = 'active' AND v.version_number = e.document_version)"
    ).rowcount
    return {'evidence': evidence, **prune_orphans(conn)}


def main() -> None:
    from scraper.common.db import pool

    with pool().connection() as conn:
        print(prune_removed(conn))


if __name__ == '__main__':
    main()
