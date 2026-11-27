from pathlib import Path

from scraper.crawler.clean import clean_html

# Sample pages live in tests/fixtures/html, so the tests run offline and always see the same HTML.
FIX = Path(__file__).parent / 'fixtures' / 'html'
BASE = 'https://docs.example.org/docs/index.html'
# Same shape as a site's selectors in sites.yaml: main-content area, title and one labelled field.
SELECTORS = {'main': 'main', 'title': 'h1', 'fields': {'license': {'label': 'License'}}}


def clean(name: str):
    return clean_html((FIX / name).read_text(), SELECTORS, BASE)


def test_structure_is_kept_as_blocks():
    result = clean('static_page.html')
    assert [b['type'] for b in result.blocks] == [
        'heading',
        'paragraph',
        'heading',
        'list',
        'table',
        'paragraph',
    ]
    assert result.blocks[0]['level'] == 1 and result.blocks[0]['text'] == 'Sorting Lists'
    assert result.blocks[3]['data']['items'] == ['reverse', 'key']
    assert result.blocks[4]['data'] == {
        'headers': ['Name', 'Default'],
        'rows': [['reverse', 'False']],
    }


# Ads, navigation, footer and scripts must not leak into the stored text.
def test_boilerplate_is_removed():
    text = clean('static_page.html').body_text
    for junk in ('Buy now', 'Copyright', 'Home', 'tracker', 'track()'):
        assert junk not in text


# Relative links are resolved against the page URL and then normalized.
def test_links_are_normalized_and_resolved():
    targets = [link['target_url'] for link in clean('static_page.html').links]
    assert targets == [
        'https://docs.example.org/docs/sort.html',
        'https://docs.example.org/other/page.html',
    ]


def test_labeled_field_is_extracted():
    assert clean('static_page.html').fields == {'license': 'MIT'}


# A page that needs JavaScript has no static content; the browser fetch mode exists for such sites.
def test_javascript_shell_has_no_blocks():
    assert clean('js_shell.html').blocks == []
