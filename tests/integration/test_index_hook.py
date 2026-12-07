from scraper.common.db import pool
from scraper.crawler import process
from scraper.rag.reindex import pending_versions

from .helpers import fetched, page_html

URL = 'http://t.test/docs/index.html'


def test_new_version_queues_one_job_when_rag_is_on(crawl, site, monkeypatch):
    queued = []
    monkeypatch.setattr(process, 'enqueue_index', queued.append)
    monkeypatch.setattr(process.get_settings(), 'rag_enabled', True)
    process.process_page(crawl, site, URL, fetched(page_html('static_page.html'), URL))
    process.process_page(crawl, site, URL, fetched(page_html('static_page.html'), URL))  # unchanged
    assert len(queued) == 1
    with pool().connection() as conn:
        assert pending_versions(conn, 'A', False) == queued


def test_nothing_is_queued_when_rag_is_off(crawl, site, monkeypatch):
    queued = []
    monkeypatch.setattr(process, 'enqueue_index', queued.append)
    monkeypatch.setattr(process.get_settings(), 'rag_enabled', False)
    process.process_page(crawl, site, URL, fetched(page_html('static_page.html'), URL))
    assert queued == []
