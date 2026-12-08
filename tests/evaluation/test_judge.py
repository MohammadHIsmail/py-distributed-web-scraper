import json
import os

import pytest

from scraper.evaluation.judge import judge_answer
from scraper.rag.models.fake import FakeChat


@pytest.fixture(autouse=True)
def repo_root(monkeypatch):
    monkeypatch.chdir(os.path.join(os.path.dirname(__file__), '..', '..'))


def test_verdict_is_read_from_the_reply():
    chat = FakeChat([json.dumps({'verdict': 'Partial', 'reason': 'one item missing'})])
    out = judge_answer(chat, 'q', 'a, b', 'a')
    assert out['verdict'] == 'partial' and out['reason'] == 'one item missing'
    assert 'Expected answer: a, b' in chat.calls[0]['user']


def test_unreadable_or_unknown_replies_are_unjudged():
    assert judge_answer(FakeChat(['nope']), 'q', 'a', 'b')['verdict'] == 'unjudged'
    assert judge_answer(FakeChat(['{"verdict": "maybe"}']), 'q', 'a', 'b')['verdict'] == 'unjudged'
