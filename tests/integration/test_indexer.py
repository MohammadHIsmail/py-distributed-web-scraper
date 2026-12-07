from scraper.common.db import pool
from scraper.crawler import process
from scraper.rag import indexer
from scraper.rag.models.fake import FakeEmbedder

from .helpers import fetched, page_html

URL = 'http://t.test/docs/index.html'


class Counting(FakeEmbedder):
    calls = 0

    def embed(self, texts):
        Counting.calls += len(texts)
        return super().embed(texts)


def versions():
    with pool().connection() as conn:
        return [
            r['id'] for r in conn.execute('SELECT id FROM document_versions ORDER BY id').fetchall()
        ]


def test_second_run_uses_the_cache_and_old_version_is_stale(crawl, site, monkeypatch):
    monkeypatch.setattr(indexer, 'get_embedder', lambda: Counting())
    Counting.calls = 0
    process.process_page(crawl, site, URL, fetched(page_html('static_page.html'), URL))
    (v1,) = versions()
    first = indexer.index_version(v1)
    assert first['status'] == 'indexed' and first['chunks'] > 0 and Counting.calls > 0
    before = Counting.calls
    second = indexer.index_version(v1)
    assert second['embedded'] == 0 and Counting.calls == before  # all from the cache
    process.process_page(crawl, site, URL, fetched(page_html('static_page_edited.html'), URL))
    assert indexer.index_version(v1)['status'] == 'stale'
    assert indexer.index_version(versions()[-1])['dropped'] > 0


def test_missing_version_is_not_an_error():
    assert indexer.index_version(999999) == {'status': 'missing'}
