import json
import os

import pytest

from scraper.rag.models.fake import FakeChat
from scraper.rag.rerank import reorder, rerank


@pytest.fixture(autouse=True)
def repo_root(monkeypatch):
    monkeypatch.chdir(os.path.join(os.path.dirname(__file__), '..', '..'))


CHUNKS = [{'id': i, 'text': f'chunk {i}'} for i in (1, 2, 3)]


def test_reorder_ignores_bad_numbers_and_keeps_forgotten_ones():
    assert reorder([3, 3, 9, 'x', 1], 3) == [2, 0, 1]
    assert reorder([], 3) == [0, 1, 2]


def test_model_ranking_is_applied_and_cut():
    chat = FakeChat([json.dumps({'ranking': [3, 1, 2]})])
    out, _, _ = rerank('q', CHUNKS, chat, keep=2)
    assert [c['id'] for c in out] == [3, 1]


def test_garbage_reply_keeps_the_original_order():
    out, _, _ = rerank('q', CHUNKS, FakeChat(['not json']), keep=3)
    assert [c['id'] for c in out] == [1, 2, 3]
    out, _, _ = rerank('q', CHUNKS, FakeChat(['{"ranking": "abc"}']), keep=3)
    assert [c['id'] for c in out] == [1, 2, 3]


def test_default_fake_reply_is_harmless_and_single_chunk_needs_no_call():
    assert [c['id'] for c in rerank('q', CHUNKS, FakeChat(), keep=3)[0]] == [1, 2, 3]
    chat = FakeChat()
    rerank('q', CHUNKS[:1], chat, keep=3)
    assert chat.calls == []
