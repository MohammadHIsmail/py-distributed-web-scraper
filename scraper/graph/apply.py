from scraper.graph import store
from scraper.graph.normalize import clean
from scraper.graph.ontology import load
from scraper.graph.resolve import resolve_node


# Writes validated nodes and edges, each with its evidence row. `extraction` is {'nodes': [...], 'edges': [...]}
# with items shaped like the validated model output plus an optional 'chunk_id'. `ctx` says where the
# facts come from: site_key, document_id, document_version (the number), source_url.
# Returns {(type, name): node_id} so the caller can find the nodes it just wrote.
# Safe to run twice on the same input: nothing is duplicated.
def apply_extraction(conn, extraction: dict, ctx: dict) -> dict:
    ontology = load()
    ids: dict[tuple[str, str], int] = {}

    def node_id(node_type: str, name: str) -> int:
        key = (node_type, clean(name))
        if key not in ids:
            ids[key] = resolve_node(conn, node_type, name, ctx['site_key'], ctx['source_url'])
        return ids[key]

    def evidence(span: str, chunk_id: int | None, strength: int | None = None, **target) -> None:
        store.add_evidence(
            conn,
            document_id=ctx['document_id'],
            document_version=ctx['document_version'],
            chunk_id=chunk_id,
            source_url=ctx['source_url'],
            span=span,
            strength=strength,
            **target,
        )

    for item in extraction['nodes']:
        nid = node_id(item['type'], item['name'])
        store.merge_props(conn, nid, item.get('props') or {})
        evidence(item['span'], item.get('chunk_id'), node_id=nid)
    for item in extraction['edges']:
        spec = ontology.edge_types[item['type']]
        src, dst = node_id(spec['from'], item['src']), node_id(spec['to'], item['dst'])
        if src == dst:  # a package that lists itself
            continue
        eid = store.upsert_edge(conn, item['type'], src, dst, item.get('props') or {})
        evidence(item['span'], item.get('chunk_id'), item.get('strength'), edge_id=eid)
    return ids
