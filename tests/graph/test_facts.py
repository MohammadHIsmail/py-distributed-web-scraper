from scraper.graph.facts import (
    MAX_MERGED,
    fact_sources,
    fact_view,
    merge_subgraphs,
    push_back,
    slim,
    source_urls,
)


def node(i, kind, name, depth, key=None):
    return {'id': i, 'type': kind, 'name': name, 'key': key or name, 'depth': depth, 'props': {}}


def edge(i, kind, src, dst, url, span, props=None):
    ev = [{'url': url, 'span': span, 'chunk_id': 1}] if url else []
    return {'id': i, 'type': kind, 'src': src, 'dst': dst, 'props': props or {}, 'evidence': ev}


SUB = {
    'nodes': [
        node(1, 'Package', 'wget', 0, 'homebrew:wget'),
        node(2, 'Package', 'openssl', 1, 'homebrew:openssl'),
        node(3, 'License', 'Apache-2.0', 2),
    ],
    'edges': [
        edge(11, 'LICENSED_UNDER', 2, 3, 'https://b.test/openssl', 'Apache-2.0'),
        edge(
            10, 'DEPENDS_ON', 1, 2, 'https://b.test/wget', 'requires openssl', {'kind': 'runtime'}
        ),
        edge(12, 'HAS_KEYWORD', 1, 3, None, 'x'),
    ],
    'truncated': False,
}


def test_facts_are_sentences_with_evidence_nearest_first_and_only_with_evidence():
    facts = fact_sources(SUB)
    assert [f['id'] for f in facts] == [
        'edge:10',
        'edge:11',
    ]  # depth 0 before depth 1; edge 12 has no evidence
    assert facts[0]['text'] == (
        'wget (homebrew) depends on openssl (homebrew) (runtime dependency). '
        'Evidence on the page: "requires openssl"'
    )
    assert facts[1]['text'].startswith('openssl (homebrew) is licensed under Apache-2.0.')


def test_limit_and_view_and_urls():
    assert len(fact_sources(SUB, limit=1)) == 1
    facts = fact_sources(SUB)
    assert fact_view(3, facts[0])['number'] == 3
    chunk = {'id': 5, 'url': 'https://c.test/x', 'text': 't'}
    assert source_urls([*facts, chunk]) == [
        'https://b.test/wget',
        'https://b.test/openssl',
        'https://c.test/x',
    ]


def test_merge_keeps_smallest_depth_and_slim_drops_evidence():
    other = {
        'nodes': [node(2, 'Package', 'openssl', 0, 'homebrew:openssl')],
        'edges': [],
        'truncated': True,
    }
    merged = merge_subgraphs([SUB, other])
    assert (
        next(n for n in merged['nodes'] if n['id'] == 2)['depth'] == 0
        and merged['truncated'] is True
    )
    assert 'evidence' not in slim(merged)['edges'][0] and 'key' not in slim(merged)['nodes'][0]


def test_edges_of_a_rare_seed_come_before_edges_of_a_hub_seed():
    nodes = [node(1, 'License', 'MIT', 0), node(2, 'License', 'Unlicense', 0)]
    nodes += [node(10 + i, 'Package', f'app{i}', 1, f'fdroid:app{i}') for i in range(60)]
    nodes.append(node(100, 'Package', 'memchr', 1, 'crates:memchr'))
    edges = [
        edge(i + 1, 'LICENSED_UNDER', 10 + i, 1, f'https://f.test/{i}', 'MIT') for i in range(60)
    ]
    edges.append(edge(500, 'LICENSED_UNDER', 100, 2, 'https://c.test/memchr', 'Unlicense'))
    facts = fact_sources({'nodes': nodes, 'edges': edges, 'truncated': False})
    assert facts[0]['id'] == 'edge:500'
    assert len(facts) == 25


def test_ordinary_nodes_keep_the_order_of_their_edge_ids():
    nodes = [
        node(1, 'Package', 'serde', 0, 'crates:serde'),
        node(2, 'Package', 'itoa', 0, 'crates:itoa'),
    ]
    nodes += [node(3, 'License', 'MIT', 1), node(4, 'License', 'Apache-2.0', 1)]
    edges = [
        edge(1, 'LICENSED_UNDER', 1, 3, 'https://c.test/serde', 'MIT'),
        edge(2, 'LICENSED_UNDER', 1, 4, 'https://c.test/serde', 'Apache-2.0'),
        edge(3, 'LICENSED_UNDER', 2, 3, 'https://c.test/itoa', 'MIT'),
    ]
    facts = fact_sources({'nodes': nodes, 'edges': edges, 'truncated': False})
    assert [f['id'] for f in facts] == ['edge:1', 'edge:2', 'edge:3']


def test_a_links_to_edge_reads_links_to():
    sub = {
        'nodes': [
            node(1, 'Package', 'wget', 0, 'homebrew:wget'),
            node(2, 'Package', 'openssl', 1, 'homebrew:openssl'),
        ],
        'edges': [edge(20, 'LINKS_TO', 1, 2, 'https://b.test/wget', 'openssl')],
        'truncated': False,
    }
    assert fact_sources(sub)[0]['text'].startswith('wget (homebrew) links to openssl (homebrew).')


def test_the_facts_of_a_hub_are_spread_over_its_registries():
    nodes = [node(1, 'License', 'MIT', 0)]
    nodes += [node(10 + i, 'Package', f'a{i}', 1, f'fdroid:a{i}') for i in range(60)]
    nodes += [node(100 + i, 'Package', f'c{i}', 1, f'crates:c{i}') for i in range(3)]
    edges = [
        edge(i + 1, 'LICENSED_UNDER', 10 + i, 1, f'https://f.test/{i}', 'MIT') for i in range(60)
    ]
    edges += [
        edge(200 + i, 'LICENSED_UNDER', 100 + i, 1, f'https://c.test/{i}', 'MIT') for i in range(3)
    ]
    facts = fact_sources({'nodes': nodes, 'edges': edges, 'truncated': False})
    assert [f['url'].split('/')[2] for f in facts[:6]] == ['f.test', 'c.test'] * 3
    assert len(facts) == 25


def test_a_fact_the_model_rated_shows_its_strength_and_a_field_fact_does_not():
    nodes = [
        {'id': 1, 'type': 'Package', 'key': 'homebrew:wget', 'name': 'wget', 'depth': 0},
        {'id': 2, 'type': 'Package', 'key': 'homebrew:openssl', 'name': 'openssl', 'depth': 1},
        {'id': 3, 'type': 'License', 'key': 'gpl-3.0', 'name': 'GPL-3.0', 'depth': 1},
    ]
    proof = [{'url': 'https://x.test/wget', 'span': 'requires openssl', 'chunk_id': 5}]
    edges = [
        {
            'id': 10,
            'type': 'DEPENDS_ON',
            'src': 1,
            'dst': 2,
            'props': {},
            'evidence': proof,
            'strength': 8,
        },
        {'id': 11, 'type': 'LICENSED_UNDER', 'src': 1, 'dst': 3, 'props': {}, 'evidence': proof},
    ]
    facts = fact_sources({'nodes': nodes, 'edges': edges, 'truncated': False})
    by_edge = {f['edge_id']: f for f in facts}
    assert 'rated how clearly the page states this 8/10' in by_edge[10]['text']
    assert by_edge[10]['strength'] == 8 and fact_view(1, by_edge[10])['strength'] == 8
    assert 'rated' not in by_edge[11]['text'] and by_edge[11]['strength'] is None
    assert by_edge[10]['chunk_ids'] == [5]
    slimmed = slim({'nodes': nodes, 'edges': edges, 'truncated': False})['edges']
    assert slimmed[0]['strength'] == 8 and 'strength' not in slimmed[1]


def field_nodes(count):
    nodes = [node(1, 'Package', 'adios2', 0, 'homebrew:adios2')]
    nodes += [node(10 + i, 'Package', f'dep{i}', 1, f'homebrew:dep{i}') for i in range(count)]
    return nodes


LINE = 'Depends on: dep0, dep1, dep2'


def test_edges_that_share_one_quote_are_told_as_one_fact():
    edges = [edge(20 + i, 'DEPENDS_ON', 1, 10 + i, 'https://b.test/adios2', LINE) for i in range(3)]
    facts = fact_sources({'nodes': field_nodes(3), 'edges': edges, 'truncated': False})
    assert len(facts) == 1
    fact = facts[0]
    assert fact['edge_id'] == 20 and fact['edge_ids'] == [20, 21, 22]
    # every relation keeps its own sentence, so a claim can still quote any one of them
    for i in range(3):
        assert f'adios2 (homebrew) depends on dep{i} (homebrew).' in fact['text']
    assert fact['text'].count(LINE) == 1
    assert fact['text'].endswith(f'Evidence on the page: "{LINE}"')
    assert fact_view(4, fact)['edge_ids'] == [20, 21, 22]


def test_a_different_quote_kind_or_source_node_is_not_merged():
    edges = [
        edge(20, 'DEPENDS_ON', 1, 10, 'https://b.test/adios2', LINE),
        edge(21, 'DEPENDS_ON', 1, 11, 'https://b.test/adios2', LINE, {'kind': 'build'}),
        edge(22, 'DEPENDS_ON', 1, 12, 'https://b.test/adios2', 'another line'),
    ]
    facts = fact_sources({'nodes': field_nodes(3), 'edges': edges, 'truncated': False})
    assert [f['edge_ids'] for f in facts] == [[20], [21], [22]]


def test_a_merged_fact_takes_one_place_of_the_limit_and_is_cut_at_the_maximum():
    count = MAX_MERGED + 5
    edges = [
        edge(20 + i, 'DEPENDS_ON', 1, 10 + i, 'https://b.test/adios2', LINE) for i in range(count)
    ]
    sub = {'nodes': field_nodes(count), 'edges': edges, 'truncated': False}
    facts = fact_sources(sub)
    assert [len(f['edge_ids']) for f in facts] == [MAX_MERGED, 5]
    assert len(fact_sources(sub, limit=1)) == 1


def test_the_facts_of_a_named_package_come_before_those_of_a_package_found_only_in_the_chunks():
    named = {
        'nodes': [
            node(1, 'Package', 'adios2', 0, 'homebrew:adios2'),
            node(3, 'License', 'Apache', 1),
        ],
        'edges': [edge(20, 'LICENSED_UNDER', 1, 3, 'https://b.test/adios2', 'License: Apache-2.0')],
        'truncated': False,
    }
    other = {
        'nodes': [node(2, 'Package', 'adapterremoval', 0, 'homebrew:adapterremoval')],
        'edges': [edge(5, 'DEPENDS_ON', 2, 4, 'https://b.test/adapterremoval', 'Depends on: x')],
        'truncated': False,
    }
    other['nodes'].append(node(4, 'Package', 'x', 1, 'homebrew:x'))
    # without the push, the lower edge id of the other package puts it first
    plain = fact_sources(merge_subgraphs([named, other]))
    assert plain[0]['id'] == 'edge:5'
    pushed = fact_sources(merge_subgraphs([named, push_back(other)]))
    assert [f['id'] for f in pushed] == ['edge:20', 'edge:5']


def test_push_back_moves_every_node_and_leaves_the_original_alone():
    part = {
        'nodes': [node(1, 'Package', 'a', 0), node(2, 'Package', 'b', 1)],
        'edges': [],
        'truncated': True,
    }
    moved = push_back(part)
    assert [n['depth'] for n in moved['nodes']] == [1, 2] and moved['truncated'] is True
    assert [n['depth'] for n in part['nodes']] == [0, 1]


def test_a_node_the_named_walk_also_reaches_keeps_its_smaller_depth_after_the_push():
    zstd = [node(7, 'Package', 'zstd', 1, 'homebrew:zstd')]
    named = {'nodes': zstd, 'edges': [], 'truncated': False}
    own_node = [node(7, 'Package', 'zstd', 0, 'homebrew:zstd')]
    own = {'nodes': own_node, 'edges': [], 'truncated': False}
    other = push_back(own)
    assert merge_subgraphs([other, named])['nodes'][0]['depth'] == 1
