import os
import sys
import time

from apiclient import login


def check(condition: bool, message: str) -> None:
    print(('PASS ' if condition else 'FAIL ') + message)
    if not condition:
        sys.exit(1)


# Indexing runs on its own queue, so wait until the first chunks can be found.
def wait_for_index(viewer, timeout_s: int = 120) -> list[dict]:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        reply = viewer.get('/search/hybrid', params={'q': 'item description', 'site': 'smoke'})
        if reply.status_code == 200 and reply.json()['results']:
            return reply.json()['results']
        time.sleep(3)
    check(False, 'the pages were chunked, embedded and found by hybrid search')
    return []


def main() -> None:
    viewer = login(os.environ['VIEWER_EMAIL'], os.environ['VIEWER_PASSWORD'])
    hits = wait_for_index(viewer)
    check(all(h['url'].startswith('http') for h in hits), 'search results carry the source URL')
    reply = viewer.post(
        '/ask', json={'question': 'What is described on the item pages?', 'site': 'smoke'}
    )
    body = reply.json()
    if reply.status_code == 202:  # slow start: poll
        for _ in range(30):
            time.sleep(2)
            reply = viewer.get('/ask/' + body['id'])
            if reply.status_code != 202:
                body = reply.json()
                break
    check(reply.status_code == 200 and body['answered'], 'the question was answered')
    check(all(c['citations'] for c in body['claims']), 'every claim has a citation')
    urls = {s['url'] for s in body['sources']}
    check(
        all(c['url'] in urls for cl in body['claims'] for c in cl['citations']),
        'citations point at retrieved sources',
    )
    admin = login(os.environ['ADMIN_EMAIL'], os.environ['ADMIN_PASSWORD'])
    check(admin.get('/rag/dlq').status_code == 200, 'dead letters can be listed')


main()
