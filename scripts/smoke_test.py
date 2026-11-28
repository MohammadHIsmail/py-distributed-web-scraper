import os
import sys
import time

import httpx
from apiclient import API, login

# The test server is a small fake website the crawler visits; the smoke test can reset and edit it.
TEST = os.getenv('TESTSERVER_URL', 'http://localhost:9000')


# Prints PASS or FAIL and stops at the first failure, so the exit code tells CI whether the stack works.
def check(condition: bool, message: str) -> None:
    print(('PASS ' if condition else 'FAIL ') + message)
    if not condition:
        sys.exit(1)


# The stack takes time to start: wait until the API is healthy and at least one worker is alive.
def wait_ready(timeout_s: int = 180) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            health = httpx.get(API + '/health', timeout=5).json()
            if health['status'] == 'ok' and health['active_workers'] >= 1:
                return
        except httpx.HTTPError:
            pass
        time.sleep(3)
    check(False, 'the stack became ready (health ok and at least one worker)')


# Starts a crawl and polls until it has finished.
def crawl(admin: httpx.Client, mode: str) -> dict:
    crawl_id = admin.post('/crawls', json={'site_key': 'smoke', 'mode': mode}).json()['id']
    while True:
        data = admin.get('/crawls/' + crawl_id).json()
        if data['status'] in ('completed', 'failed'):
            return data
        time.sleep(2)


# The end-to-end check: login, full crawl, search, incremental crawl (304s), a changed page and a deleted page.
def main() -> None:
    wait_ready()
    admin = login(os.environ['ADMIN_EMAIL'], os.environ['ADMIN_PASSWORD'])
    viewer = login(os.environ['VIEWER_EMAIL'], os.environ['VIEWER_PASSWORD'])
    # Reset the test site, so every run starts from the same pages.
    httpx.post(TEST + '/admin/reset')

    check(httpx.get(API + '/documents').status_code == 401, 'documents require authentication')
    check(
        viewer.post('/crawls', json={'site_key': 'smoke', 'mode': 'full'}).status_code == 403,
        'a viewer cannot start a crawl',
    )

    first = crawl(admin, 'full')
    check(
        first['status'] == 'completed' and first['counts'].get('done', 0) >= 26,
        'full crawl completed with 26 pages',
    )
    docs = viewer.get('/documents', params={'site': 'smoke', 'limit': 100}).json()
    check(docs['total'] >= 25, 'documents were stored and are listed')
    hits = viewer.get('/search', params={'q': 'description', 'site': 'smoke'}).json()
    check(
        len(hits) > 0 and chr(0x27E6) in hits[0]['snippet'],
        'full-text search returns highlighted snippets',
    )

    item = next(d for d in docs['items'] if d['url'].endswith('/items/7'))
    doc_id = item['id']
    doc = viewer.get('/documents/' + doc_id).json()
    check(len(doc['current']['blocks']) >= 3, 'the document keeps its structure as blocks')
    raw = viewer.get(f'/pages/{doc["page_id"]}/raw').json()
    check(
        raw['status_code'] == 200 and '<html' in raw['html'].lower(),
        'raw HTML and fetch details are stored',
    )
    check(
        len(viewer.get(f'/documents/{doc_id}/versions').json()) == 1,
        'one version after the first crawl',
    )

    second = crawl(admin, 'incremental')
    check(
        second['counts'].get('unchanged', 0) >= 25,
        'incremental crawl: unchanged pages answered 304',
    )
    check(
        len(viewer.get(f'/documents/{doc_id}/versions').json()) == 1,
        'no new version without a change',
    )

    # Edit page 7 on the test site: the next incremental crawl must create version 2 of it.
    httpx.post(TEST + '/admin/edit/7', params={'text': 'Second version'})
    crawl(admin, 'incremental')
    check(
        len(viewer.get(f'/documents/{doc_id}/versions').json()) == 2,
        'a changed page gets version 2',
    )

    # Delete page 8 on the test site: the next incremental crawl must mark it removed.
    httpx.post(TEST + '/admin/delete/8')
    crawl(admin, 'incremental')
    removed = viewer.get('/documents', params={'site': 'smoke', 'status': 'removed'}).json()
    check(removed['total'] >= 1, 'a deleted page is marked removed')

    check(viewer.get('/dlq').status_code == 403, 'a viewer cannot read the dead-letter queue')
    check(admin.get('/dlq').status_code == 200, 'an admin can read the dead-letter queue')
    print('ALL CHECKS PASSED')


if __name__ == '__main__':
    main()
