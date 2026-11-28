from scraper.crawler.frontier import in_scope

CFG = {
    'allowed_hosts': ['t.test'],
    'url_include': ['/items'],
    'url_exclude': ['/items/private'],
}


def test_scope_rules():
    assert in_scope('http://t.test/items/1', CFG)
    assert not in_scope('http://t.test/about', CFG)
    assert not in_scope('http://t.test/items/private/x', CFG)
    assert not in_scope('http://other.test/items/1', CFG)
