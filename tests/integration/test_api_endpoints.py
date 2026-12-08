import pytest
from fastapi.testclient import TestClient

from scraper.api.deps import current_user
from scraper.api.main import app
from scraper.common.db import pool
from scraper.crawler import process, storage

from .helpers import fetched, page_html

URL = 'http://t.test/docs/index.html'
client = TestClient(app)


@pytest.fixture(autouse=True)
def logged_in_as_admin():
    # Every test in this file acts as an admin, so the tests focus on data, not permissions.
    app.dependency_overrides[current_user] = lambda: {'id': 1, 'email': 'a@x.test', 'role': 'admin'}
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def stored(crawl, site):
    # Stores version 1 and then an edited version 2 of the same page, so the tests can check history.
    process.process_page(crawl, site, URL, fetched(page_html('static_page.html'), URL))
    process.process_page(crawl, site, URL, fetched(page_html('static_page_edited.html'), URL))
    with pool().connection() as conn:
        return conn.execute('SELECT id, page_id FROM documents').fetchone()


# The list shows each document's current version (2), and a site filter with no match returns nothing.
def test_documents_can_be_listed_and_filtered_by_site(stored):
    body = client.get('/documents', params={'site': 't'}).json()
    assert body['total'] == 1 and body['items'][0]['version_number'] == 2
    assert client.get('/documents', params={'site': 'other'}).json()['total'] == 0


# A document has what the UI draws: ordered content blocks and the links found on the page.
def test_a_document_has_structured_blocks_and_links(stored):
    doc = client.get('/documents/' + str(stored['id'])).json()
    assert [b['type'] for b in doc['current']['blocks']][:3] == ['heading', 'paragraph', 'heading']
    assert len(doc['links']) >= 1


# The history lists newest first, and an older version can still be fetched by its number.
def test_the_version_history_lists_both_versions(stored):
    versions = client.get(f'/documents/{stored["id"]}/versions').json()
    assert [v['version_number'] for v in versions] == [2, 1]
    assert client.get(f'/documents/{stored["id"]}/versions/1').json()['version_number'] == 1


# The raw page is stored with its fetch details, although the UI normally shows the cleaned content.
def test_raw_html_and_fetch_details_are_available(stored):
    raw = client.get(f'/pages/{stored["page_id"]}/raw').json()
    assert raw['status_code'] == 200 and '<html' in raw['html'].lower()


# The snippet marks matches with the bracket character U+27E6, and the site filter must narrow the results.
def test_search_returns_highlighted_snippets_and_respects_the_site_filter(stored):
    hits = client.get('/search', params={'q': 'options'}).json()
    assert len(hits) == 1 and chr(0x27E6) in hits[0]['snippet']
    assert client.get('/search', params={'q': 'options', 'site': 'other'}).json() == []


# The stored fields are searchable too: a license that is not in the page text (crates.io) still finds the
# page, and the snippet shows it.
def test_search_finds_a_license_that_only_the_stored_fields_hold(stored):
    with pool().connection() as conn:
        conn.execute(
            'UPDATE document_versions SET fields = %s::jsonb WHERE id = (SELECT current_version_id FROM documents)',
            ['{"license": "Unlicense OR MIT"}'],
        )
    hits = client.get('/search', params={'q': 'unlicense'}).json()
    assert len(hits) == 1 and chr(0x27E6) + 'Unlicense' in hits[0]['snippet']


# Removed documents leave the default list but stay available with status=removed.
def test_removed_documents_are_listed_separately(stored):
    storage.mark_removed('t', URL)
    assert client.get('/documents', params={'site': 't'}).json()['total'] == 0
    assert client.get('/documents', params={'site': 't', 'status': 'removed'}).json()['total'] == 1


# One done URL and one pending URL: total is 2 and finished is 1.
def test_a_crawl_reports_its_progress(crawl):
    with pool().connection() as conn:
        conn.execute(
            'INSERT INTO crawl_urls (crawl_id, url_hash, url, depth, status) VALUES '
            "(%s, 'h1', 'http://t.test/a', 0, 'done'), (%s, 'h2', 'http://t.test/b', 0, 'pending')",
            (crawl['id'], crawl['id']),
        )
    body = client.get('/crawls/' + crawl['id']).json()
    assert body['total'] == 2 and body['finished'] == 1


# A well-formed id that matches no crawl gives 404, not a server error.
def test_an_unknown_crawl_is_404():
    assert client.get('/crawls/00000000-0000-0000-0000-000000000000').status_code == 404
