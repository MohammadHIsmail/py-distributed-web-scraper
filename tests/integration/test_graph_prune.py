from scraper.common.db import pool
from scraper.graph.apply import apply_extraction
from scraper.graph.prune import prune_document, prune_removed

DOC = '00000000-0000-0000-0000-000000000001'


def node(name):
    return {'type': 'Package', 'name': name, 'props': {}, 'span': name, 'chunk_id': None}


def depends(dst):
    return {
        'type': 'DEPENDS_ON',
        'src': 'a',
        'dst': dst,
        'props': {},
        'span': f'needs {dst}',
        'chunk_id': None,
    }


def write(version, edges):
    ctx = {
        'site_key': 'crates',
        'document_id': DOC,
        'document_version': version,
        'source_url': 'https://x.test/a',
    }
    with pool().connection() as conn:
        apply_extraction(conn, {'nodes': [node('a')], 'edges': edges}, ctx)


def rows(sql):
    with pool().connection() as conn:
        return [list(r.values())[0] for r in conn.execute(sql).fetchall()]


def test_update_removes_what_the_new_version_no_longer_says_and_keeps_the_rest():
    write(1, [depends('b'), depends('c')])
    write(2, [depends('b')])  # version 2 dropped the dependency on c
    with pool().connection() as conn:
        out = prune_document(conn, DOC, 2)
    assert out['nodes'] == 1 and out['edges'] == 1  # node c and the edge a -> c
    assert sorted(rows('SELECT name FROM kg_node')) == ['a', 'b']
    assert rows('SELECT count(*) FROM kg_edge') == [1]
    assert set(rows('SELECT document_version FROM kg_evidence')) == {2}


def test_a_document_that_no_longer_exists_loses_all_its_facts():
    write(1, [depends('b')])
    with pool().connection() as conn:
        prune_removed(conn)  # DOC is not in the documents table
    assert rows('SELECT count(*) FROM kg_node') == [0] and rows('SELECT count(*) FROM kg_edge') == [
        0
    ]
