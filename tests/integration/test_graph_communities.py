import json

import pytest

from scraper.common.config import get_settings
from scraper.common.db import pool
from scraper.graph import community_reports, store
from scraper.graph.build_communities import find_groups
from scraper.rag.models.base import Completion, InvalidResponse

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
        self.last_user = user
        return Completion(self.reply, 100, 20)


def package(conn, registry, name, description=''):
    return store.insert_node(
        conn,
        'Package',
        f'{registry}:{name}',
        name,
        name,
        {'description': description} if description else {},
    )


def link(conn, kind, a, b):
    eid = store.upsert_edge(conn, kind, a, b, {})
    store.add_evidence(
        conn,
        edge_id=eid,
        document_id=DOC,
        document_version=1,
        chunk_id=None,
        source_url='https://x.test/e',
        span='x',
    )
    return eid


def triangle():
    with pool().connection() as conn:
        a = package(conn, 'crates', 'a', 'first crate')
        b = package(conn, 'crates', 'b', 'second crate')
        c = package(conn, 'crates', 'c', 'third crate')
        cat = store.insert_node(conn, 'Category', 'cli', 'CLI', 'cli', {})
        for node in (a, b, c):
            link(conn, 'IN_CATEGORY', node, cat)
            store.add_evidence(
                conn,
                node_id=node,
                document_id=DOC,
                document_version=1,
                chunk_id=None,
                source_url=f'https://x.test/{node}',
                span='x',
            )
        link(conn, 'DEPENDS_ON', a, b)
        link(conn, 'DEPENDS_ON', b, c)
        lone = package(conn, 'crates', 'lone')
        link(conn, 'LINKS_TO', lone, a)  # links between pages never make a community
    return [a, b, c, cat], lone


def test_communities_group_connected_nodes_and_leave_out_page_links():
    members, lone = triangle()
    with pool().connection() as conn:
        groups = find_groups(conn, 3)
    assert groups == [sorted(members)]
    assert lone not in groups[0]


def make_community(members):
    with pool().connection() as conn:
        cid = conn.execute(
            'INSERT INTO kg_community (size) VALUES (%s) RETURNING id', (len(members),)
        ).fetchone()['id']
        for node in members:
            conn.execute(
                'INSERT INTO kg_community_member (community_id, node_id) VALUES (%s, %s)',
                (cid, node),
            )
    return cid


REPORT = {
    'title': 'Small command line crates',
    'summary': 'Three crates in the CLI category.',
    'findings': ['a depends on b', 'b depends on c'],
}


def test_a_report_is_written_once_cached_and_cites_the_pages_of_its_packages():
    members, _ = triangle()
    cid = make_community(members)
    chat = StubChat(REPORT)
    assert community_reports.write_report(cid, chat=chat)['status'] == 'written'
    assert 'first crate' in chat.last_user  # the report is written from the cards
    assert community_reports.write_report(cid, chat=chat)['cached'] is True
    assert chat.calls == 1
    with pool().connection() as conn:
        row = conn.execute('SELECT * FROM kg_community WHERE id = %s', (cid,)).fetchone()
        usage = conn.execute(
            "SELECT count(*) AS n FROM model_usage WHERE task = 'community_report'"
        ).fetchone()
    assert row['title'] == REPORT['title'] and row['findings'] == REPORT['findings']
    assert len(row['urls']) == 3 and usage['n'] == 1


def test_a_report_without_findings_is_refused_so_the_job_is_retried():
    members, _ = triangle()
    cid = make_community(members)
    with pytest.raises(InvalidResponse):
        community_reports.write_report(cid, chat=StubChat({'title': 't', 'summary': 's'}))


def test_a_community_that_was_rebuilt_since_the_job_was_queued_is_skipped():
    assert community_reports.write_report(12345, chat=StubChat(REPORT))['status'] == 'missing'
