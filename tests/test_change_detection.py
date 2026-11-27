from pathlib import Path

from scraper.crawler.clean import clean_html
from scraper.crawler.process import has_changed

FIX = Path(__file__).parent / 'fixtures' / 'html'
SEL = {'main': 'main', 'title': 'h1'}


def hash_of(name: str) -> str:
    return clean_html(
        (FIX / name).read_text(), SEL, 'https://docs.example.org/docs/index.html'
    ).content_hash


# These two tests protect the versioning rule: only a real content change may change the hash.
def test_cosmetic_changes_do_not_change_the_hash():
    assert hash_of('static_page.html') == hash_of('static_page_cosmetic.html')


def test_text_edit_changes_the_hash():
    assert hash_of('static_page.html') != hash_of('static_page_edited.html')


# A page with no earlier hash counts as changed; an identical hash does not.
def test_has_changed_rules():
    assert has_changed(None, 'a') is True
    assert has_changed('a', 'a') is False
    assert has_changed('a', 'b') is True
