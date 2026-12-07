from scraper.common.db import pool
from scraper.crawler import process
from scraper.rag import indexer
from scraper.rag.models.fake import FakeEmbedder
from scraper.rag.retrieval import retrieve

from .helpers import fetched, page_html

URL = 'http://t.test/docs/index.html'


def test_finds_the_chunk_filters_by_site_and_ignores_old_versions(crawl, site):
    process.process_page(crawl, site, URL, fetched(page_html('static_page.html'), URL))
    with pool().connection() as conn:
        v1 = conn.execute('SELECT id FROM document_versions').fetchone()['id']
    indexer.index_version(v1)
    with pool().connection() as conn:
        text = conn.execute('SELECT text FROM chunks ORDER BY position LIMIT 1').fetchone()['text']
        qvec = FakeEmbedder(1024).embed([text])[0][0]
        hits = retrieve(conn, text.split('\n')[-1], qvec)
        assert hits and hits[0]['text'] == text and hits[0]['document_version'] == 1
        assert retrieve(conn, text, qvec, site='t')
        assert retrieve(conn, text, qvec, site='other') == []
    # the page changes; version 2 is NOT indexed yet, and the old chunks must already be gone from results
    process.process_page(crawl, site, URL, fetched(page_html('static_page_edited.html'), URL))
    with pool().connection() as conn:
        assert retrieve(conn, text, qvec) == []
