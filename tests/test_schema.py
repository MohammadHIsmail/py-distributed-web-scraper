from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from scraper.crawler.schema import CleanDocument


# Builds a valid document and lets each test change one field, so a failure points at that field.
def make(**changes):
    values = {
        'id': uuid4(),
        'url': 'https://e.com/a',
        'site': 's',
        'title': 'T',
        'blocks': [{'type': 'paragraph', 'text': 'hello'}],
        'content_hash': 'a' * 64,
        'crawled_at': datetime.now(UTC),
        'version': 1,
    }
    values.update(changes)
    return CleanDocument(**values)


def test_valid_document_passes():
    assert make().title == 'T'


# Each test below breaks one rule of the contract: blocks needed, a 64-character hex hash, a heading level
# and an http(s) URL.
def test_empty_blocks_are_rejected():
    with pytest.raises(ValidationError):
        make(blocks=[])


def test_bad_hash_is_rejected():
    with pytest.raises(ValidationError):
        make(content_hash='xyz')


def test_heading_needs_a_level():
    with pytest.raises(ValidationError):
        make(blocks=[{'type': 'heading', 'text': 'x'}])


def test_non_http_url_is_rejected():
    with pytest.raises(ValidationError):
        make(url='ftp://e.com/a')
