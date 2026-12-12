import pytest

from scraper.common.config import get_settings
from scraper.common.db import pool
from scraper.graph.evidence_chunks import chunks_behind


@pytest.fixture(autouse=True)
def no_broker(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, 'rag_enabled', False)
    monkeypatch.setattr(settings, 'graph_enabled', False)
    monkeypatch.setattr(settings, 'chat_provider', 'fake')


def test_chunks_behind_the_facts_skip_known_and_stale_chunks(indexed_version):
    version_id = indexed_version({'name': 'demo'})
    with pool().connection() as conn:
        ids = [
            r['id']
            for r in conn.execute(
                'SELECT id FROM chunks WHERE document_version_id = %s ORDER BY position',
                (version_id,),
            ).fetchall()
        ]
        facts = [{'chunk_ids': [ids[0]]}, {'chunk_ids': [ids[0], ids[-1]]}]
        found = chunks_behind(conn, facts, set(), 5)
        assert [c['id'] for c in found] == list(dict.fromkeys([ids[0], ids[-1]]))
        assert {'url', 'text', 'heading_path', 'fetched_at'} <= set(found[0])
        assert chunks_behind(conn, facts, {ids[0]}, 5) == [c for c in found if c['id'] != ids[0]]
        assert chunks_behind(conn, facts, set(), 0) == []
        assert chunks_behind(conn, [{'chunk_ids': [999999]}], set(), 5) == []
