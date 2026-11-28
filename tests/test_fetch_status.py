import httpx

from scraper.crawler.fetch import HttpFetcher


def fetcher_returning(status: int) -> HttpFetcher:
    fetcher = HttpFetcher('Test/1.0 (+mailto:test@example.test)', 5)
    fetcher.client = httpx.Client(
        transport=httpx.MockTransport(lambda r: httpx.Response(status, text='no'))
    )
    return fetcher


def test_a_403_is_returned_for_the_pipeline_to_reject():
    assert fetcher_returning(403).fetch('http://t.test/x').status_code == 403
