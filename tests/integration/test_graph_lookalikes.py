import json

import pytest

from scraper.common.config import get_settings
from scraper.common.db import pool
from scraper.graph import apply as graph_apply
from scraper.graph import lookalikes, store, traverse
from scraper.graph.merge import merge_nodes
from scraper.rag.models.base import Completion

DOC = '00000000-0000-0000-0000-000000000001'


@pytest.fixture(autouse=True)
def no_broker(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, 'rag_enabled', False)
    monkeypatch.setattr(settings, 'graph_enabled', False)
    monkeypatch.setattr(settings, 'chat_provider', 'fake')


class StubChat:
    model = 'stub'

    def __init__(self, reply: dict):
        self.reply, self.calls = json.dumps(reply), 0

    def complete(self, system, user, **kwargs):
        self.calls += 1
        self.user = user
        return Completion(self.reply, 100, 20)


def evidence(conn, *, node_id=None, edge_id=None, span='x', url='https://x.test/p', strength=None):
    store.add_evidence(
        conn,
        node_id=node_id,
        edge_id=edge_id,
        document_id=DOC,
        document_version=1,
        chunk_id=None,
        source_url=url,
        span=span,
        strength=strength,
    )


def scalar(sql, *args):
    with pool().connection() as conn:
        return conn.execute(sql, args).fetchone()['n']


def keyword_pair():
    """Two keyword nodes that mean the same thing, used by three packages, one of them by both."""
    with pool().connection() as conn:
        a = store.insert_node(
            conn, 'Keyword', 'command-line-tool', 'command-line-tool', 'commandlinetool', {}
        )
        b = store.insert_node(
            conn, 'Keyword', 'command-line-tools', 'command-line-tools', 'commandlinetools', {}
        )
        pkg = [
            store.insert_node(conn, 'Package', f'crates:{n}', n, n, {}) for n in ('p1', 'p2', 'p3')
        ]
        e1 = store.upsert_edge(conn, 'HAS_KEYWORD', pkg[0], a, {})
        e2 = store.upsert_edge(conn, 'HAS_KEYWORD', pkg[1], b, {})
        e3 = store.upsert_edge(conn, 'HAS_KEYWORD', pkg[2], a, {})
        e4 = store.upsert_edge(conn, 'HAS_KEYWORD', pkg[2], b, {})  # becomes a duplicate of e3
        evidence(conn, edge_id=e1, span='tool')
        evidence(conn, edge_id=e2, span='tools')
        evidence(conn, edge_id=e3, span='tool', url='https://x.test/p3')
        evidence(conn, edge_id=e4, span='tools', url='https://x.test/p3')
        evidence(conn, node_id=b, span='command-line-tools')
        store.add_alias(conn, b, 'cli tools')
    return a, b, pkg


def test_merging_moves_edges_and_evidence_without_doubling_and_keeps_the_old_spellings():
    a, b, pkg = keyword_pair()
    with pool().connection() as conn, conn.transaction():
        assert merge_nodes(conn, a, b, 'llm: same word') is True
    assert scalar('SELECT count(*) AS n FROM kg_node WHERE id = %s', b) == 0
    assert (
        scalar("SELECT count(*) AS n FROM kg_edge WHERE type = 'HAS_KEYWORD'") == 3
    )  # p3 has one edge
    assert scalar('SELECT count(*) AS n FROM kg_edge WHERE dst_id = %s', a) == 3
    assert (
        scalar(
            'SELECT count(*) AS n FROM kg_evidence v JOIN kg_edge e ON e.id = v.edge_id WHERE e.dst_id = %s',
            a,
        )
        == 4
    )  # the evidence of the doubled edge is kept
    assert scalar('SELECT count(*) AS n FROM kg_evidence WHERE node_id = %s', a) == 1
    with pool().connection() as conn:
        aliases = {
            r['alias'] for r in conn.execute('SELECT alias FROM kg_alias WHERE node_id = %s', (a,))
        }
        log = conn.execute(
            'SELECT rule, surface, source_url FROM kg_merge_log WHERE node_id = %s', (a,)
        ).fetchone()
    assert {'command-line-tools', 'cli tools'} <= aliases
    assert log['rule'] == 'llm' and log['source_url'] == 'llm: same word'


def test_nodes_of_different_types_or_missing_nodes_are_not_merged():
    with pool().connection() as conn, conn.transaction():
        k = store.insert_node(conn, 'Keyword', 'mit', 'MIT', 'mit', {})
        lic = store.insert_node(conn, 'License', 'mit', 'MIT', 'mit', {})
        assert merge_nodes(conn, k, lic, 'x') is False
        assert merge_nodes(conn, k, k, 'x') is False
        assert merge_nodes(conn, k, 999999, 'x') is False


def test_the_model_pass_merges_what_it_says_and_nothing_outside_its_group():
    a, b, _ = keyword_pair()
    with pool().connection() as conn:
        other = store.insert_node(conn, 'Keyword', 'parser', 'parser', 'parser', {})
    chat = StubChat(
        {'merges': [{'keep': a, 'merge': [b], 'reason': 'plural'}, {'keep': a, 'merge': [other]}]}
    )
    out = lookalikes.resolve_batch([[a, b]], chat=chat)
    assert out['merged'] == 1 and chat.calls == 1
    assert (
        'command-line-tools' in chat.user and 'used by' in chat.user
    )  # the model sees the use, not only the name
    assert (
        scalar('SELECT count(*) AS n FROM kg_node WHERE id = %s', other) == 1
    )  # not in the group: untouched
    assert scalar("SELECT count(*) AS n FROM model_usage WHERE task = 'lookalike'") == 1


def test_a_group_that_is_already_gone_is_skipped_and_a_repeat_costs_nothing():
    a, b, _ = keyword_pair()
    chat = StubChat({'merges': [{'keep': a, 'merge': [b], 'reason': 'plural'}]})
    lookalikes.resolve_batch([[a, b]], chat=chat)
    assert lookalikes.resolve_batch([[a, b]], chat=chat)['status'] == 'stale'  # b was deleted
    assert chat.calls == 1


def test_the_groups_found_come_from_names_the_rules_left_apart():
    keyword_pair()
    with pool().connection() as conn:
        assert lookalikes.find_groups(conn) == [
            sorted(
                r['id']
                for r in conn.execute("SELECT id FROM kg_node WHERE type = 'Keyword'").fetchall()
            )
        ]


def test_strength_is_stored_on_the_evidence_added_later_and_read_back_by_the_walk():
    ctx = {
        'site_key': 'crates',
        'document_id': DOC,
        'document_version': 1,
        'source_url': 'https://x.test/p',
    }
    edge = {'type': 'DEPENDS_ON', 'src': 'a', 'dst': 'b', 'props': {}, 'span': 'a needs b'}
    with pool().connection() as conn:
        ids = graph_apply.apply_extraction(
            conn, {'nodes': [], 'edges': [edge]}, ctx
        )  # a run without strength
        assert scalar_row(conn, 'SELECT max(strength) AS n FROM kg_evidence') is None
        graph_apply.apply_extraction(conn, {'nodes': [], 'edges': [{**edge, 'strength': 8}]}, ctx)
        sub = traverse.neighbors(conn, ids[('Package', 'a')], depth=1)
    assert sub['edges'][0]['strength'] == 8 and sub['edges'][0]['evidence'][0]['strength'] == 8
    assert scalar('SELECT count(*) AS n FROM kg_evidence') == 1  # the same quote is still one row


def scalar_row(conn, sql):
    return conn.execute(sql).fetchone()['n']
