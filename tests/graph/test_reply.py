import pytest

from scraper.graph.ontology import load
from scraper.graph.reply import process_reply, render_ontology
from scraper.rag.citations import AnswerFormatError

ONT = load()
PASSAGE = 'wget > Dependencies\nwget needs openssl at runtime and cmake to build.'


def test_prompt_lists_the_ontology_but_not_code_only_relations():
    text = render_ontology(ONT)
    assert 'DEPENDS_ON: Package -> Package; property kind must be one of' in text
    assert 'SAME_PROJECT_AS' not in text and 'AVAILABLE_ON' not in text and '- License' in text
    assert 'LINKS_TO' not in text  # made from the links table; showing it changes every cache key


def test_fenced_reply_is_parsed_and_validated():
    reply = (
        '```json\n{"edges": [{"type": "DEPENDS_ON", "from": "wget", "to": "openssl", '
        '"props": {"kind": "runtime"}, "span": "needs openssl at runtime"}]}\n```'
    )
    out = process_reply(reply, PASSAGE, ONT)
    assert [e['dst'] for e in out.edges] == ['openssl'] and out.rejected == []


def test_code_only_relation_and_wrong_shapes_are_rejected_not_fatal():
    reply = (
        '{"nodes": "oops", "edges": [{"type": "AVAILABLE_ON", "from": "wget", "to": "x", "span": "wget"}, '
        '{"type": "DEPENDS_ON", "from": "wget", "to": "cmake", "props": {"kind": "build"}, '
        '"span": "cmake to build"}]}'
    )
    out = process_reply(reply, PASSAGE, ONT)
    assert [e['dst'] for e in out.edges] == ['cmake']
    assert 'created by code' in out.rejected[0]['reason']


def test_not_json_raises():
    with pytest.raises(AnswerFormatError):
        process_reply('sorry, no', PASSAGE, ONT)
