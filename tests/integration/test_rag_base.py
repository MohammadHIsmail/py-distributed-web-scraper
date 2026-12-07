from scraper.common.db import pool
from scraper.common.migrate import run_migrations
from scraper.rag import cache
from scraper.rag.models.fake import FakeEmbedder
from scraper.rag.usage import record_usage, total_cost


def test_cache_round_trip_and_usage_ledger():
    run_migrations()
    vec = FakeEmbedder(1024).embed(['cache me'])[0][0]
    key = cache.text_key('fake-embed', 1024, 'cache me')
    with pool().connection() as conn:
        conn.execute('DELETE FROM embedding_cache WHERE text_key = %s', (key,))
        cache.put_many(conn, 'fake-embed', {key: vec})
        cache.put_many(conn, 'fake-embed', {key: vec})  # a second insert must not fail
        got = cache.get_many(conn, [key, 'missing'])
        assert list(got) == [key] and len(got[key]) == 1024
        record_usage(conn, 'test', 'fake-embed', 10, 0)
        assert any(r['task'] == 'test' for r in total_cost(conn))
        conn.execute("DELETE FROM model_usage WHERE task = 'test'")
