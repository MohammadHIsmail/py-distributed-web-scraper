import pytest

from scraper.crawler.urlnorm import normalize_url, url_hash


# Each pair is (input, canonical form): case, default ports, dot segments, tracking parameters, query
# order, percent-encoding and trailing dots must all collapse to one spelling.
@pytest.mark.parametrize(
    ('raw', 'expected'),
    [
        (
            'HTTP://Example.COM:80/a/./b/../c?b=2&a=1&utm_source=x#frag',
            'http://example.com/a/c?a=1&b=2',
        ),
        ('https://example.com:443/x', 'https://example.com/x'),
        ('https://example.com:8443/x', 'https://example.com:8443/x'),
        ('https://example.com', 'https://example.com/'),
        ('https://example.com/dir/', 'https://example.com/dir/'),
        ('https://example.com//a///b', 'https://example.com/a/b'),
        ('https://example.com/a%7Eb', 'https://example.com/a~b'),
        ('https://example.com/caf%c3%a9', 'https://example.com/caf%C3%A9'),
        ('https://EXAMPLE.com./x', 'https://example.com/x'),
    ],
)
def test_normalizes(raw, expected):
    assert normalize_url(raw) == expected


def test_resolves_relative_links():
    assert normalize_url('../b', base='https://e.com/docs/a/') == 'https://e.com/docs/b'
    assert normalize_url('/root', base='https://e.com/docs/a/') == 'https://e.com/root'


# Links that cannot be crawled must raise instead of being queued.
@pytest.mark.parametrize(
    'bad', ['mailto:a@b.com', 'javascript:void(0)', 'ftp://e.com/x', 'https:///nohost']
)
def test_rejects_unsupported(bad):
    with pytest.raises(ValueError):
        normalize_url(bad)


# Two spellings of one URL must hash equal, because the hash is what stops the same page being crawled twice.
def test_equivalent_urls_hash_equal():
    a = normalize_url('http://E.com/a?b=1&a=2')
    b = normalize_url('http://e.com:80/a?a=2&b=1#x')
    assert url_hash(a) == url_hash(b)
