import json

import pytest

from scraper.common.config import get_settings
from scraper.common.db import pool
from scraper.graph import extractor
from scraper.rag.models.base import Completion


@pytest.fixture(autouse=True)
def no_broker(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, 'rag_enabled', False)  # process_page must not queue indexing
    monkeypatch.setattr(settings, 'graph_enabled', False)
    monkeypatch.setattr(
        settings, 'chat_provider', 'fake'
    )  # extract_version must not queue chunk jobs


class StubChat:
    model = 'stub'

    def __init__(self, reply: dict):
        self.reply, self.calls = json.dumps(reply), 0

    def complete(self, system, user, **kwargs):
        self.calls += 1
        return Completion(self.reply, 100, 20)


def scalar(sql, *args):
    with pool().connection() as conn:
        return conn.execute(sql, args).fetchone()['n']


def test_fields_pass_writes_graph_with_evidence_and_is_repeatable(indexed_version):
    version_id = indexed_version({'name': 'wget', 'license': 'MIT', 'dependencies': ['openssl']})
    for _ in range(2):  # the second run must add nothing
        assert extractor.extract_version(version_id)['status'] == 'extracted'
    # AVAILABLE_ON, LICENSED_UNDER, DEPENDS_ON
    assert scalar('SELECT count(*) AS n FROM kg_edge') == 3
    assert (
        scalar(
            'SELECT count(*) AS n FROM kg_edge e WHERE NOT EXISTS '
            '(SELECT 1 FROM kg_evidence v WHERE v.edge_id = e.id)'
        )
        == 0
    )


def test_model_pass_keeps_valid_items_logs_the_rest_and_uses_the_cache(indexed_version):
    version_id = indexed_version({})
    with pool().connection() as conn:
        chunk = conn.execute(
            'SELECT id, text FROM chunks WHERE document_version_id = %s '
            'ORDER BY length(text) DESC LIMIT 1',
            (version_id,),
        ).fetchone()
    quote = chunk['text'][:30].strip()  # a real quote from the chunk
    reply = {
        'edges': [
            {'type': 'HAS_KEYWORD', 'from': 'demo', 'to': 'sample', 'span': quote},
            {'type': 'LOVES', 'from': 'demo', 'to': 'sample', 'span': quote},
            {
                'type': 'HAS_KEYWORD',
                'from': 'demo',
                'to': 'sample',
                'span': 'words that are not on the page',
            },
        ]
    }
    chat = StubChat(reply)
    first = extractor.extract_chunk(chunk['id'], chat)
    assert (first['edges'], first['rejected'], first['cached']) == (1, 2, False)
    second = extractor.extract_chunk(chunk['id'], chat)
    assert (
        second['cached'] is True and chat.calls == 1
    )  # same text, model and prompt: not paid twice
    assert (
        scalar('SELECT count(*) AS n FROM kg_rejected') == 4
    )  # 2 per run: the reply is validated each time
