import io
import json

from scraper.crawler import process
from scraper.export import export

from .helpers import fetched, page_html

URL = 'http://t.test/docs/index.html'


def test_export_writes_one_json_line_per_document_with_its_versions(crawl, site):
    process.process_page(crawl, site, URL, fetched(page_html('static_page.html'), URL))
    process.process_page(crawl, site, URL, fetched(page_html('static_page_edited.html'), URL))
    out = io.StringIO()
    export(10, ['t'], out)
    lines = out.getvalue().splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])
    assert record['site'] == 't' and record['version'] == 2
    assert [v['version_number'] for v in record['versions']] == [1, 2]
    assert record['blocks'] and 'links' in record
