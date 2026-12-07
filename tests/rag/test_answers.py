import json
import os

import pytest

from scraper.rag.answer import answer_from_chunks
from scraper.rag.citations import REFUSAL_TEXT, AnswerFormatError, parse_answer, verify
from scraper.rag.models.base import InvalidResponse
from scraper.rag.models.fake import FakeChat

CHUNKS = [
    {'id': 11, 'url': 'https://a.test/1', 'text': 'wget is licensed under GPL-3.0-or-later.'},
    {'id': 12, 'url': 'https://b.test/2', 'text': 'Version  1.21 was released in 2021.'},
]


@pytest.fixture(autouse=True)
def repo_root(monkeypatch):
    monkeypatch.chdir(
        os.path.join(os.path.dirname(__file__), '..', '..')
    )  # prompts/ is found from here


def reply(claims, answered=True):
    return {'answered': answered, 'claims': claims}


def test_valid_citations_are_kept_with_their_url():
    cite = [{'source': 1, 'snippet': 'licensed under GPL-3.0'}]
    out = verify(reply([{'text': 'It is GPL.', 'citations': cite}]), CHUNKS)
    assert out['answered'] and out['answer'] == 'It is GPL.[1]'
    assert out['claims'][0]['citations'][0]['url'] == 'https://a.test/1'


def test_citation_to_unretrieved_chunk_is_removed_and_claim_dropped():
    out = verify(
        reply([{'text': 'x', 'citations': [{'source': 5, 'snippet': 'anything'}]}]), CHUNKS
    )
    assert not out['answered'] and out['answer'] == REFUSAL_TEXT and out['removed'] == 1


def test_invented_snippet_is_removed_but_other_citation_stays():
    cites = [{'source': 1, 'snippet': 'made up words'}, {'source': 2, 'snippet': 'version 1.21'}]
    out = verify(reply([{'text': 'Two facts.', 'citations': cites}]), CHUNKS)
    assert out['removed'] == 1 and out['answer'] == 'Two facts.[2]'


def test_model_saying_it_cannot_answer_is_a_refusal():
    assert verify({'answered': False, 'claims': []}, CHUNKS)['answer'] == REFUSAL_TEXT
    assert verify({}, CHUNKS)['answered'] is False


def test_parse_answer_handles_fences_and_garbage():
    assert parse_answer('```json\n{"answered": true}\n```') == {'answered': True}
    with pytest.raises(AnswerFormatError):
        parse_answer('no json here')
    with pytest.raises(AnswerFormatError):
        parse_answer('[1, 2]')


def test_default_fake_answer_is_cited():
    chunks = [{'id': 1, 'url': 'https://a.test/wget', 'text': 'wget > License\nGPL-3.0-or-later'}]
    out = answer_from_chunks('license?', chunks, FakeChat())
    assert out['answered'] and out['claims'][0]['citations'][0]['url'] == 'https://a.test/wget'


def test_no_chunks_refuses_without_calling_the_model():
    chat = FakeChat()
    assert answer_from_chunks('x', [], chat)['answered'] is False and chat.calls == []


def test_invented_citation_is_removed_and_answer_refused():
    bad = json.dumps(
        {
            'answered': True,
            'claims': [{'text': 't', 'citations': [{'source': 1, 'snippet': 'not there'}]}],
        }
    )
    assert answer_from_chunks('x', CHUNKS, FakeChat([bad]))['answered'] is False


def test_garbage_reply_is_an_invalid_response():
    with pytest.raises(InvalidResponse):
        answer_from_chunks('x', CHUNKS, FakeChat(['sorry, no JSON']))
