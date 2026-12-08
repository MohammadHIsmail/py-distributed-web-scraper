import json
import os

import pytest

from scraper.rag.models.fake import FakeChat
from scraper.rag.rewrite import identifiers, rewrite


@pytest.fixture(autouse=True)
def repo_root(monkeypatch):
    monkeypatch.chdir(os.path.join(os.path.dirname(__file__), '..', '..'))


def reply(question):
    return FakeChat([json.dumps({'question': question})])


def test_identifiers_are_the_words_with_a_digit_or_a_symbol():
    assert identifiers('Is clap_derive 4.6 newer than openssl@3?') == {
        'clap_derive',
        '4.6',
        'openssl@3',
    }
    assert identifiers('what is the license?') == set()


def test_the_model_question_is_used_when_the_names_are_kept():
    out, tin, tout = rewrite(
        'a2ps license?', reply('What license does the Homebrew formula for a2ps use?')
    )
    assert out == 'What license does the Homebrew formula for a2ps use?'
    assert tin > 0 and tout > 0


def test_a_rewrite_that_loses_a_name_keeps_the_original():
    lost = reply('What license does the Homebrew formula for ps use?')
    assert rewrite('a2ps license?', lost)[0] == 'a2ps license?'


def test_unusable_replies_keep_the_original_question():
    for bad in ('not json', '{"question": 5}', '{"question": "  "}', '{"other": "x"}'):
        assert rewrite('a2ps license?', FakeChat([bad]))[0] == 'a2ps license?'
    assert rewrite('a2ps license?', reply('a2ps ' + 'x' * 500))[0] == 'a2ps license?'


def test_default_fake_reply_is_harmless():
    assert rewrite('a2ps license?', FakeChat())[0] == 'a2ps license?'
