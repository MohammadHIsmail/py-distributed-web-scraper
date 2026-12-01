import sys
import time

from apiclient import admin_client


def start(site: str, mode: str = 'full') -> str:
    return admin_client().post('/crawls', json={'site_key': site, 'mode': mode}).json()['id']


def wait(crawl_id: str, poll: float = 2.0) -> dict:
    c = admin_client()
    while True:
        crawl = c.get(f'/crawls/{crawl_id}').json()
        print(crawl['status'], crawl['finished'], '/', crawl['total'], crawl['counts'])
        if crawl['status'] in ('completed', 'failed'):
            return crawl
        time.sleep(poll)


USAGE = """usage:
  python scripts/ctl.py start <site_key> [mode]   start a crawl (mode defaults to full)
  python scripts/ctl.py wait <crawl_id>           poll a crawl until it completes or fails
  python scripts/ctl.py retry <dlq_job_id>        retry a dead-letter job
  python scripts/ctl.py requeue <crawl_id> [secs] re-queue unfinished URLs not touched for secs (default 300)"""


if __name__ == '__main__':
    # Every command needs one argument after it, so fewer than 3 means the call is incomplete.
    if len(sys.argv) < 3 or sys.argv[1] not in ('start', 'wait', 'retry', 'requeue'):
        sys.exit(USAGE)
    cmd = sys.argv[1]
    if cmd == 'start':
        print(start(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else 'full'))
    elif cmd == 'wait':
        wait(sys.argv[2])
    elif cmd == 'retry':
        print(admin_client().post(f'/dlq/{sys.argv[2]}/retry').json())
    elif cmd == 'requeue':
        stale = sys.argv[3] if len(sys.argv) > 3 else '300'
        response = admin_client().post(
            f'/crawls/{sys.argv[2]}/requeue', params={'stale_after_s': stale}
        )
        print(response.json())
