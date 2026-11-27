from scraper.common.db import pool
from scraper.common.redis_client import redis_client
from scraper.crawler.frontier import register_urls

# Contains a duplicate and an out-of-scope host (other.test), which register_urls must filter out.
URLS = ['http://t.test/a', 'http://t.test/a', 'http://other.test/b', 'http://t.test/c']


def test_duplicates_and_out_of_scope_urls_are_dropped(site, crawl):
    first = register_urls(redis_client(), crawl, site['config'], URLS, depth=1)
    assert first == ['http://t.test/a', 'http://t.test/c']
    assert register_urls(redis_client(), crawl, site['config'], URLS, depth=1) == []


# The test site allows 5 pages, so only 5 of these 8 new URLs may be registered.
def test_the_page_limit_is_respected(site, crawl):
    urls = [f'http://t.test/p{i}' for i in range(8)]
    assert len(register_urls(redis_client(), crawl, site['config'], urls, depth=1)) == 5


# Depth 3 is past the test site's max_depth of 2, so nothing is registered.
def test_urls_deeper_than_the_depth_limit_are_ignored(site, crawl):
    assert register_urls(redis_client(), crawl, site['config'], ['http://t.test/a'], depth=3) == []


# After a crash the job runs again: children that were registered but never published must be published
# again, without creating a second crawl_urls row.
def test_a_redelivered_job_republishes_children_that_were_never_published(site, crawl):
    register_urls(redis_client(), crawl, site['config'], ['http://t.test/a'], depth=1)
    again = register_urls(
        redis_client(), crawl, site['config'], ['http://t.test/a'], depth=1, republish_pending=True
    )
    assert again == ['http://t.test/a']
    with pool().connection() as conn:
        assert conn.execute('SELECT count(*) AS n FROM crawl_urls').fetchone()['n'] == 1
