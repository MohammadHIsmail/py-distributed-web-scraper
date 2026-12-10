from scraper.common.db import pool
from scraper.graph.apply import apply_extraction
from scraper.graph.resolve import link_same_project

DOC = '00000000-0000-0000-0000-000000000001'


def run(site, url, nodes=(), edges=()):
    ctx = {'site_key': site, 'document_id': DOC, 'document_version': 1, 'source_url': url}
    with pool().connection() as conn:
        return apply_extraction(conn, {'nodes': list(nodes), 'edges': list(edges)}, ctx)


def node(kind, name, span=None, props=None):
    return {
        'type': kind,
        'name': name,
        'props': props or {},
        'span': span or name,
        'chunk_id': None,
    }


def count(sql, *args):
    with pool().connection() as conn:
        return conn.execute(sql, args).fetchone()['n']


def test_mit_and_mit_license_are_one_node_and_the_merge_is_logged():
    run('homebrew', 'https://a.test/1', [node('License', 'MIT')])
    run('crates', 'https://b.test/2', [node('License', 'MIT License')])
    assert count("SELECT count(*) AS n FROM kg_node WHERE type = 'License'") == 1
    assert (
        count(
            "SELECT count(*) AS n FROM kg_merge_log WHERE rule = 'key' AND surface = 'MIT License'"
        )
        == 1
    )
    assert (
        count('SELECT count(*) AS n FROM kg_evidence WHERE node_id IS NOT NULL') == 2
    )  # one per page


def test_loose_rule_folds_plural_for_keywords_but_not_for_packages():
    run(
        'crates',
        'https://b.test/1',
        [node('Keyword', 'command-line tool'), node('Package', 'node')],
    )
    run(
        'crates',
        'https://b.test/2',
        [node('Keyword', 'Command line tools'), node('Package', 'nodes')],
    )
    assert count("SELECT count(*) AS n FROM kg_node WHERE type = 'Keyword'") == 1
    assert count("SELECT count(*) AS n FROM kg_node WHERE type = 'Package'") == 2
    assert count("SELECT count(*) AS n FROM kg_merge_log WHERE rule = 'loose'") == 1


def test_same_package_name_in_two_registries_stays_two_nodes():
    run('homebrew', 'https://a.test/1', [node('Package', 'openssl')])
    run('crates', 'https://b.test/1', [node('Package', 'openssl')])
    assert count("SELECT count(*) AS n FROM kg_node WHERE type = 'Package'") == 2


def test_edge_creates_endpoints_in_the_same_registry_and_running_twice_adds_nothing():
    edge = {
        'type': 'DEPENDS_ON',
        'src': 'wget',
        'dst': 'openssl',
        'props': {'kind': 'runtime'},
        'span': 'requires openssl',
        'chunk_id': None,
    }
    for _ in range(2):
        run('homebrew', 'https://a.test/wget', [node('Package', 'wget')], [edge])
    assert count("SELECT count(*) AS n FROM kg_node WHERE key = 'homebrew:openssl'") == 1
    assert count('SELECT count(*) AS n FROM kg_edge') == 1
    assert count('SELECT count(*) AS n FROM kg_evidence WHERE edge_id IS NOT NULL') == 1


def test_a_package_that_depends_on_itself_gets_no_edge():
    edge = {
        'type': 'DEPENDS_ON',
        'src': 'x',
        'dst': 'X',
        'props': {},
        'span': 'x',
        'chunk_id': None,
    }
    run('crates', 'https://b.test/x', [node('Package', 'x')], [edge])
    assert count('SELECT count(*) AS n FROM kg_edge') == 0


def test_same_project_link_exists_once_and_only_across_registries():
    a = run(
        'homebrew',
        'https://a.test/ripgrep',
        [node('Package', 'ripgrep', props={'repository': 'https://github.com/BurntSushi/ripgrep'})],
    )[('Package', 'ripgrep')]
    b = run(
        'crates',
        'https://b.test/ripgrep',
        [
            node(
                'Package',
                'RipGrep',
                props={'repository': 'https://github.com/BurntSushi/ripgrep.git'},
            )
        ],
    )[('Package', 'RipGrep')]
    ctx = {
        'site_key': 'crates',
        'document_id': DOC,
        'document_version': 1,
        'source_url': 'https://b.test/ripgrep',
    }
    with pool().connection() as conn:
        assert link_same_project(conn, b, 'RipGrep', ctx) == 1
        assert (
            link_same_project(conn, a, 'ripgrep', ctx) == 1
        )  # from the other side: still one edge
    assert count("SELECT count(*) AS n FROM kg_edge WHERE type = 'SAME_PROJECT_AS'") == 1
    assert (
        count('SELECT count(*) AS n FROM kg_evidence WHERE edge_id IS NOT NULL') == 2
    )  # one quote per side


def test_same_name_with_different_repositories_is_not_the_same_project():
    a = run(
        'crates',
        'https://b.test/tower',
        [node('Package', 'tower', props={'repository': 'https://github.com/tower-rs/tower'})],
    )[('Package', 'tower')]
    run(
        'fdroid',
        'https://f.test/tower',
        [node('Package', 'tower', props={'repository': 'https://github.com/someone/tower-app'})],
    )
    ctx = {
        'site_key': 'crates',
        'document_id': DOC,
        'document_version': 1,
        'source_url': 'https://b.test/tower',
    }
    with pool().connection() as conn:
        assert link_same_project(conn, a, 'tower', ctx) == 0
    assert count("SELECT count(*) AS n FROM kg_edge WHERE type = 'SAME_PROJECT_AS'") == 0


def test_a_missing_repository_gives_no_link():
    a = run(
        'crates',
        'https://b.test/x',
        [node('Package', 'x', props={'repository': 'https://github.com/o/x'})],
    )[('Package', 'x')]
    run('homebrew', 'https://a.test/x', [node('Package', 'x')])
    ctx = {
        'site_key': 'crates',
        'document_id': DOC,
        'document_version': 1,
        'source_url': 'https://b.test/x',
    }
    with pool().connection() as conn:
        assert link_same_project(conn, a, 'x', ctx) == 0
