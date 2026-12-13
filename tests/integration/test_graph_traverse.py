from scraper.common.db import pool
from scraper.graph import store, traverse
from scraper.graph.retrieval import phrases, seeds, subgraph_for

DOC = '00000000-0000-0000-0000-000000000001'


def build(*triples):
    ids: dict[str, int] = {}
    with pool().connection() as conn:

        def nid(name):
            if name not in ids:
                ids[name] = store.insert_node(conn, 'Package', f'crates:{name}', name, name, {})
            return ids[name]

        for kind, a, b in triples:
            eid = store.upsert_edge(conn, kind, nid(a), nid(b), {})
            store.add_evidence(
                conn,
                edge_id=eid,
                document_id=DOC,
                document_version=1,
                chunk_id=None,
                source_url=f'https://x.test/{a}',
                span=f'{a} {b}',
            )
    return ids


def walk(ids, start, **kwargs):
    with pool().connection() as conn:
        return traverse.neighbors(conn, ids[start], **kwargs)


def depths(sub):
    return {n['name']: n['depth'] for n in sub['nodes']}


CHAIN = [
    ('DEPENDS_ON', 'a', 'b'),
    ('DEPENDS_ON', 'b', 'c'),
    ('DEPENDS_ON', 'c', 'd'),
    ('DEPENDS_ON', 'd', 'e'),
]


def test_two_hops_reach_two_steps_in_both_directions_and_no_further():
    ids = build(*CHAIN)
    assert depths(walk(ids, 'a', depth=2)) == {'a': 0, 'b': 1, 'c': 2}
    assert depths(walk(ids, 'c', depth=1)) == {
        'c': 0,
        'b': 1,
        'd': 1,
    }  # edges are followed both ways
    assert set(depths(walk(ids, 'a', depth=99))) == {'a', 'b', 'c', 'd'}  # depth is capped at 3


def test_edges_come_with_evidence_and_only_between_the_nodes_found():
    ids = build(*CHAIN)
    sub = walk(ids, 'a', depth=1)
    assert len(sub['edges']) == 1
    assert sub['edges'][0]['evidence'][0] == {
        'url': 'https://x.test/a',
        'span': 'a b',
        'chunk_id': None,
        'strength': None,  # a page-field fact has no rating (P2-32b)
    }


def test_a_cycle_ends():
    ids = build(('DEPENDS_ON', 'a', 'b'), ('DEPENDS_ON', 'b', 'c'), ('DEPENDS_ON', 'c', 'a'))
    assert depths(walk(ids, 'a', depth=3)) == {'a': 0, 'b': 1, 'c': 1}


def test_hubs_are_shown_but_not_walked_through_and_the_node_cap_is_reported():
    ids = build(('DEPENDS_ON', 'a', 'h'), *[('DEPENDS_ON', 'h', f'l{i}') for i in range(60)])
    assert set(depths(walk(ids, 'a', depth=2, hub_degree=50))) == {'a', 'h'}
    assert len(walk(ids, 'h', depth=1)['nodes']) == 62  # the start node is always walked
    capped = walk(ids, 'h', depth=1, limit=10)
    assert len(capped['nodes']) == 10 and capped['truncated'] is True


def test_edge_type_filter():
    ids = build(('DEPENDS_ON', 'a', 'b'), ('HAS_KEYWORD', 'a', 'k'))
    assert set(depths(walk(ids, 'a', edge_types=['HAS_KEYWORD']))) == {'a', 'k'}


def test_subgraph_for_starts_from_names_in_the_question():
    build(('DEPENDS_ON', 'serde', 'itoa'), ('DEPENDS_ON', 'itoa', 'ryu'))
    with pool().connection() as conn:
        sub = subgraph_for(conn, 'what does serde depend on, and what does that need?', [])
    assert {'serde', 'itoa', 'ryu'} <= {n['name'] for n in sub['nodes']}


def test_one_and_two_letter_words_are_never_looked_up_as_names():
    assert 'a' not in phrases('what does a depend on')
    assert 'serde' in phrases('what does serde need')


def test_search_and_detail_and_edge_evidence():
    ids = build(('DEPENDS_ON', 'ripgrep', 'pcre2'))
    with pool().connection() as conn:
        store.add_alias(conn, ids['ripgrep'], 'rg')
        found = traverse.search_nodes(conn, 'rg')
        assert [n['name'] for n in found] == ['ripgrep']  # found through its alias
        assert traverse.search_nodes(conn, '%') == []  # a percent sign is text, not a wildcard
        detail = traverse.node_detail(conn, ids['ripgrep'])
        assert detail['aliases'] == ['rg'] and detail['evidence'] == []
        edge = conn.execute('SELECT id FROM kg_edge').fetchone()['id']
        assert traverse.edge_evidence(conn, edge)[0]['span'] == 'ripgrep pcre2'
        assert (
            traverse.node_detail(conn, 999999) is None
            and traverse.edge_evidence(conn, 999999) is None
        )


def test_a_registry_name_in_the_question_is_not_a_seed():
    ids = build(('AVAILABLE_ON', 'serde', 'homebrew'), ('AVAILABLE_ON', 'itoa', 'homebrew'))
    with pool().connection() as conn:
        conn.execute("UPDATE kg_node SET type = 'Registry' WHERE id = %s", (ids['homebrew'],))
        assert seeds(conn, 'which licenses do homebrew formulas use', []) == []
        assert seeds(conn, 'what is serde on homebrew', []) == [ids['serde']]


def test_a_hub_in_the_question_does_not_take_over_when_a_package_is_named():
    triples = [('IN_CATEGORY', f'pkg{i}', 'homebrew formula') for i in range(60)]
    triples.append(('IN_CATEGORY', 'acl2', 'homebrew formula'))
    ids = build(*triples)
    with pool().connection() as conn:
        conn.execute(
            "UPDATE kg_node SET type = 'Category' WHERE id = %s", (ids['homebrew formula'],)
        )
        assert seeds(conn, 'which license does the homebrew formula for acl2 use', []) == [
            ids['acl2']
        ]
        assert seeds(conn, 'list the homebrew formula packages', []) == [ids['homebrew formula']]


def test_a_four_word_name_is_found_even_with_a_full_stop_after_it():
    found = phrases('released under the Mozilla Public License 2.0.')
    assert 'mozilla public license 2.0' in found


def test_a_long_license_name_in_the_question_finds_its_node():
    with pool().connection() as conn:
        license_id = store.insert_node(
            conn, 'License', 'gpl-3.0-or-later', 'GPL-3.0-or-later', 'gpl30orlater', {}
        )
        store.add_alias(conn, license_id, 'GNU General Public License v3.0 or later')
        question = 'Which apps are released under the GNU General Public License v3.0 or later?'
        assert seeds(conn, question, []) == [license_id]


def test_a_cut_hub_keeps_a_share_from_each_registry():
    with pool().connection() as conn:
        hub = store.insert_node(conn, 'License', 'mit', 'MIT', 'mit', {})
        for site, number in (('fdroid', 30), ('crates', 30), ('homebrew', 3)):
            for i in range(number):
                pkg = store.insert_node(conn, 'Package', f'{site}:p{i}', f'p{i}', f'p{i}', {})
                store.upsert_edge(conn, 'LICENSED_UNDER', pkg, hub, {})
    with pool().connection() as conn:
        sub = traverse.neighbors(conn, hub, depth=1, limit=12)
    sites = {n['key'].split(':')[0] for n in sub['nodes'] if n['type'] == 'Package'}
    assert sites == {'fdroid', 'crates', 'homebrew'}
