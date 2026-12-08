from scraper.rag.card import card
from scraper.rag.chunking import chunk_version

FIELDS = {
    'name': 'Homebrew Formulae',
    'license': 'MIT',
    'keywords': ['buffers', 'io'],
    'categories': ['Data structures'],
    'dependencies': [f'dep{i}' for i in range(40)],
    'description': 'x' * 400,
}


def version(fields, site='crates', url='https://crates.io/crates/bytes'):
    return {
        'version_id': 7,
        'title': 'bytes v1.12.2',
        'site_key': site,
        'url': url,
        'fields': fields,
        'blocks': [
            {'type': 'heading', 'level': 1, 'text': 'bytes v1.12.2', 'data': {}},
            {'type': 'paragraph', 'text': 'Types and traits for working with bytes.', 'data': {}},
        ],
    }


def test_the_card_is_the_first_chunk():
    chunks = chunk_version(version(FIELDS))
    first = chunks[0]
    assert first.position == 0 and first.heading_path == ('bytes',)
    assert first.text.startswith('bytes\nKind: Rust crate\nLicense: MIT\nKeywords: buffers, io\n')
    assert 'Homebrew Formulae' not in first.text  # the name comes from the URL
    assert 'dep29' in first.text and 'dep30' not in first.text
    assert 'x' * 300 in first.text and 'x' * 301 not in first.text
    assert 'Types and traits' in chunks[1].text


def test_positions_and_keys_stay_unique():
    chunks = chunk_version(version(FIELDS))
    assert [c.position for c in chunks] == list(range(len(chunks)))
    assert len({c.chunk_key for c in chunks}) == len(chunks)


def test_no_fields_no_card():
    with_card = chunk_version(version(FIELDS))
    without = chunk_version(version(None))
    assert len(without) == len(with_card) - 1
    assert without[0].heading_path == ('bytes v1.12.2',)


def test_pages_that_are_not_packages_get_no_card():
    assert card(version(FIELDS, url='https://crates.io/crates?page=2&per_page=50')) is None
    assert card(version({'name': 'x'})) is None  # nothing but a name: no card


def test_kind_words_follow_the_site():
    brew = card(
        version(
            {'license': 'GPL-3.0-or-later'}, 'homebrew', 'https://formulae.brew.sh/formula/a2ps'
        )
    )
    assert brew == ('a2ps', ['Kind: Homebrew formula', 'License: GPL-3.0-or-later'])
    app = card(
        version({'license': 'MIT License'}, 'fdroid', 'https://f-droid.org/en/packages/bim.app/')
    )
    assert app[0] == 'bim.app' and app[1][0] == 'Kind: F-Droid app'
