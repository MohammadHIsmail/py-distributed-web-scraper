import ast
from pathlib import Path

ROOT = Path(__file__).parent.parent / 'scraper'
# Architecture rule as a test: the API may import only shared code and the few crawler modules that start
# crawls, never worker code, so the API image stays small and the layers stay separate.
API_ALLOWED = (
    'scraper.common',
    'scraper.api',
    'scraper.crawler.control',
    'scraper.crawler.frontier',
    'scraper.crawler.urlnorm',
    'scraper.crawler.celery_app',
    'scraper.rag.requests',
    'scraper.graph.traverse',
)


# Lists every import in a file by reading its syntax tree, without running the code.
def imported_modules(path: Path):
    tree = ast.parse(path.read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            yield node.module
        elif isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name


def test_api_does_not_import_worker_code():
    offenders = [
        (path.name, module)
        for path in (ROOT / 'api').rglob('*.py')
        for module in imported_modules(path)
        if module.startswith('scraper.') and not module.startswith(API_ALLOWED)
    ]
    assert offenders == []


# Shared code sits at the bottom: it must not depend on the API, the crawler or the test server.
def test_common_does_not_import_other_components():
    offenders = [
        (path.name, module)
        for path in (ROOT / 'common').rglob('*.py')
        for module in imported_modules(path)
        if module.startswith(('scraper.api', 'scraper.crawler', 'scraper.testserver'))
    ]
    assert offenders == []
