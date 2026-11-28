import csv
import subprocess
import time

import httpx
from apiclient import admin_client
from ctl import start, wait


def sh(*cmd: str) -> None:
    subprocess.run(cmd, check=True)


def reset() -> None:
    sh(
        'docker',
        'compose',
        'exec',
        '-T',
        'postgres',
        'psql',
        '-U',
        'scraper',
        '-d',
        'scraper',
        '-c',
        'TRUNCATE links, content_blocks, document_versions, fetches, documents, pages, '
        'dead_letter_jobs, validation_rejections, crawl_urls, crawls RESTART IDENTITY CASCADE',
    )
    sh('docker', 'compose', 'exec', '-T', 'redis', 'redis-cli', 'FLUSHDB')
    httpx.post('http://localhost:9000/admin/reset')


def set_workers(n: int) -> None:
    sh('docker', 'compose', 'up', '-d', '--scale', f'worker={n}', '--no-recreate', 'worker')
    c = admin_client()
    while c.get('/health').json()['active_workers'] != n:
        time.sleep(2)


rows = []
for n in (1, 2, 4):
    for run in range(1, 4):
        reset()
        set_workers(n)
        t0 = time.monotonic()
        crawl = wait(start('bench', 'full'))
        seconds = time.monotonic() - t0
        pages = crawl['counts'].get('done', 0)
        rows.append(
            {
                'workers': n,
                'run': run,
                'seconds': round(seconds, 1),
                'pages': pages,
                'pages_per_min': round(pages / seconds * 60, 1),
            }
        )
        print(rows[-1])

with open('benchmark.csv', 'w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
