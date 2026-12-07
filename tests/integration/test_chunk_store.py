from scraper.common.db import pool
from scraper.crawler import process
from scraper.rag import store
from scraper.rag.chunking import chunk_version
from scraper.rag.models.fake import FakeEmbedder

from .helpers import fetched, page_html

URL = 'http://t.test/docs/index.html'


def index(conn, version_id: int) -> None:
    version = store.load_version(conn, version_id)
    chunks = chunk_version(version)
    vectors, _ = FakeEmbedder(1024).embed([c.text for c in chunks])
    store.save_chunks(conn, version, 'A', chunks, vectors)
    store.drop_other_versions(conn, version['document_id'], version_id, 'A')


def test_reindexing_replaces_only_the_old_chunks(crawl, site):
    process.process_page(crawl, site, URL, fetched(page_html('static_page.html'), URL))
    with pool().connection() as conn:
        v1 = conn.execute('SELECT id FROM document_versions ORDER BY id').fetchone()['id']
        index(conn, v1)
        index(conn, v1)  # running twice must not duplicate
        n1 = conn.execute('SELECT count(*) AS n FROM chunks').fetchone()['n']
    assert n1 > 0
    process.process_page(crawl, site, URL, fetched(page_html('static_page_edited.html'), URL))
    with pool().connection() as conn:
        v2 = conn.execute('SELECT max(id) AS id FROM document_versions').fetchone()['id']
        index(conn, v2)
        rows = conn.execute('SELECT DISTINCT document_version FROM chunks').fetchall()
    assert [r['document_version'] for r in rows] == [2]
