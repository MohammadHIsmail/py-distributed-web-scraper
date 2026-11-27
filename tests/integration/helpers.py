from pathlib import Path

from scraper.crawler.fetch import FetchResult

HTML = Path(__file__).parent.parent / 'fixtures' / 'html'


def page_html(name: str) -> str:
    return (HTML / name).read_text()


def fetched(html: str, url: str) -> FetchResult:
    return FetchResult(
        url=url,
        final_url=url,
        status_code=200,
        text=html,
        content_type='text/html',
        headers={'etag': 'abc'},
        duration_ms=5,
    )
