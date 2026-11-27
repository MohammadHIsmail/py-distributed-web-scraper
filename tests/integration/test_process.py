import pytest

from scraper.common.db import pool
from scraper.crawler import process, storage
from scraper.crawler.fetch import PermanentRejection

from .helpers import fetched, page_html

URL = 'http://t.test/docs/index.html'
# Row counts per table let each test prove what changed, and what did not.
TABLES = ('pages', 'fetches', 'documents', 'document_versions', 'content_blocks', 'links')


def counts() -> dict:
    with pool().connection() as conn:
        return {t: conn.execute(f'SELECT count(*) AS n FROM {t}').fetchone()['n'] for t in TABLES}


# Processes one fixture page as if the crawler had just fetched it.
def run(crawl, site, html_name: str):
    return process.process_page(crawl, site, URL, fetched(page_html(html_name), URL))


# A redelivered job must not duplicate rows or create a new version.
def test_processing_the_same_page_twice_changes_nothing(crawl, site):
    first = run(crawl, site, 'static_page.html')
    before = counts()
    second = run(crawl, site, 'static_page.html')
    assert counts() == before
    assert first == second
    assert before['document_versions'] == 1 and before['content_blocks'] == 6


# Old versions must survive an edit: version 1 keeps all of its content blocks.
def test_changed_content_creates_a_new_version_and_keeps_the_old_one(crawl, site):
    run(crawl, site, 'static_page.html')
    run(crawl, site, 'static_page_edited.html')
    with pool().connection() as conn:
        versions = conn.execute(
            'SELECT version_number FROM document_versions ORDER BY version_number'
        ).fetchall()
        old_blocks = conn.execute(
            'SELECT count(*) AS n FROM content_blocks b JOIN document_versions v ON v.id = b.version_id '
            'WHERE v.version_number = 1'
        ).fetchone()['n']
    assert [v['version_number'] for v in versions] == [1, 2]
    assert old_blocks == 6


# Changes that leave the cleaned content the same (spacing, ads) must not create a new version.
def test_cosmetic_change_creates_no_version(crawl, site):
    run(crawl, site, 'static_page.html')
    run(crawl, site, 'static_page_cosmetic.html')
    assert counts()['document_versions'] == 1


# A page with no usable content (a JavaScript shell) is rejected and logged, but its raw fetch is kept.
def test_an_invalid_document_is_rejected_logged_and_its_raw_page_kept(crawl, site):
    with pytest.raises(PermanentRejection):
        run(crawl, site, 'js_shell.html')
    with pool().connection() as conn:
        rejections = conn.execute('SELECT count(*) AS n FROM validation_rejections').fetchone()['n']
    after = counts()
    assert rejections == 1
    assert after['fetches'] == 1 and after['documents'] == 0


# Removal changes only the status: history stays, and the document is active again if the page returns.
def test_a_removed_page_keeps_its_history_and_can_return(crawl, site):
    run(crawl, site, 'static_page.html')
    storage.mark_removed('t', URL)
    with pool().connection() as conn:
        status = conn.execute('SELECT status FROM documents').fetchone()['status']
    assert status == 'removed' and counts()['document_versions'] == 1
    run(crawl, site, 'static_page.html')
    with pool().connection() as conn:
        assert conn.execute('SELECT status FROM documents').fetchone()['status'] == 'active'


# A 304 response has no body, so the crawler reuses the links stored from the previous fetch.
def test_unchanged_page_returns_its_stored_links(crawl, site):
    stored = run(crawl, site, 'static_page.html')
    page = storage.get_page('t', URL)
    assert sorted(storage.touch_unchanged(page['id'])) == sorted(stored)
