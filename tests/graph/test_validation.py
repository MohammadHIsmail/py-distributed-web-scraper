from scraper.graph.normalize import (
    canonical_license,
    make_key,
    normalize_name,
    split_license,
    squeeze,
)
from scraper.graph.ontology import clean_strength, load, validate_extraction

CHUNK = 'wget requires openssl at runtime. It is licensed under the GPL-3.0 license.'
ONT = load()


def test_committed_ontology_loads_and_is_in_range():
    assert 4 <= len(ONT.node_types) <= 8 and 5 <= len(ONT.edge_types) <= 10
    for spec in ONT.edge_types.values():
        assert spec['from'] in ONT.node_types and spec['to'] in ONT.node_types


def test_valid_edge_is_accepted_and_creates_endpoint_nodes():
    raw = {
        'edges': [
            {
                'type': 'DEPENDS_ON',
                'from': 'wget',
                'to': 'openssl',
                'props': {'kind': 'runtime'},
                'span': 'requires openssl',
            }
        ]
    }
    out = validate_extraction(raw, CHUNK, ONT)
    assert out.rejected == [] and len(out.edges) == 1
    assert {(n['type'], n['name']) for n in out.nodes} == {
        ('Package', 'wget'),
        ('Package', 'openssl'),
    }


def test_rejections_have_reasons():
    raw = {
        'nodes': [{'type': 'Planet', 'name': 'Mars', 'span': 'wget'}],
        'edges': [
            {'type': 'FRIENDS_WITH', 'from': 'a', 'to': 'b', 'span': 'wget'},
            {'type': 'DEPENDS_ON', 'from': 'wget', 'to': 'zlib', 'span': 'requires zlib'},
            {
                'type': 'DEPENDS_ON',
                'from': 'wget',
                'to': 'openssl',
                'props': {'kind': 'sometimes'},
                'span': 'requires openssl',
            },
            {'type': 'DEPENDS_ON', 'from': '', 'to': 'openssl', 'span': 'requires openssl'},
        ],
    }
    out = validate_extraction(raw, CHUNK, ONT)
    reasons = [r['reason'] for r in out.rejected]
    assert out.edges == [] and out.nodes == []
    assert any('unknown node type' in r for r in reasons) and any(
        'unknown edge type' in r for r in reasons
    )
    assert any('span is not in the chunk' in r for r in reasons) and any(
        'not one of' in r for r in reasons
    )
    assert any('invalid edge' in r for r in reasons)


def test_non_object_reply_is_rejected():
    assert (
        validate_extraction(['x'], CHUNK, ONT).rejected[0]['reason'] == 'reply is not a JSON object'
    )


def test_license_normalization():
    assert canonical_license('MIT License') == 'MIT' == canonical_license('the mit licence')
    assert split_license('MIT OR Apache-2.0') == ['MIT', 'Apache-2.0']
    assert split_license('MIT/Apache-2.0') == ['MIT', 'Apache-2.0']
    assert split_license('(MIT AND MIT)') == ['MIT']
    assert split_license('GNU General Public License v3.0 or later') == ['GPL-3.0-or-later']
    assert split_license('Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT') == [
        'Apache-2.0',
        'MIT',
    ]
    assert split_license('GPL-3.0-only AND (GPL-3.0-only OR MIT)') == ['GPL-3.0-only', 'MIT']
    assert split_license('LicenseRef-Homebrew-cannot-represent') == []
    assert normalize_name('License', 'GPLv3') == 'gpl-3.0'
    assert normalize_name('License', 'Apache-2.0') != normalize_name('License', 'Apache-1.1')


def test_keys_and_squeeze():
    assert make_key('Package', 'Wget Formula', 'homebrew') == 'homebrew:wget'
    assert make_key('Package', 'serde_json', 'crates') == 'crates:serde-json'
    assert make_key('Keyword', ' Command-Line ') == 'command-line'
    assert squeeze('command-line tools') == squeeze('Command line tool') == 'commandlinetool'


def test_packages_keep_their_plural():
    assert squeeze('nodes', fold_plural=False) != squeeze('node', fold_plural=False)
    assert squeeze('Tools') == squeeze('tool')


def test_strength_is_kept_as_a_whole_number_from_1_to_10():
    assert [clean_strength(v) for v in (7, 7.4, '9', 0, 99, -3)] == [7, 7, 9, 1, 10, 1]
    assert [clean_strength(v) for v in (None, 'high', True, [], float('nan'))] == [None] * 5
    raw = {
        'edges': [
            {
                'type': 'DEPENDS_ON',
                'from': 'wget',
                'to': 'openssl',
                'strength': 8,
                'span': 'requires openssl',
            },
            {'type': 'DEPENDS_ON', 'from': 'wget', 'to': 'zlib', 'span': 'requires zlib'},
        ]
    }
    out = validate_extraction(raw, CHUNK + ' requires zlib', ONT)
    assert [e['strength'] for e in out.edges] == [
        8,
        None,
    ]  # a missing strength does not reject the edge
