import subprocess
import time

import httpx

from scraper.crawler.autoscale import desired_workers

API = 'http://localhost:8080/api'
COOLDOWN_S = 60
last_down = 0.0
while True:
    health = httpx.get(API + '/health').json()
    depth, current = health['queue_depth'] or 0, health['active_workers']
    want = desired_workers(depth)
    scale_up = want > current
    scale_down = want < current and time.monotonic() - last_down > COOLDOWN_S
    if scale_up or scale_down:
        subprocess.run(
            [
                'docker',
                'compose',
                'up',
                '-d',
                '--no-recreate',
                '--scale',
                f'worker={want}',
                'worker',
            ],
            check=True,
        )
        print(f'queue={depth} workers {current} -> {want}')
        if scale_down:
            last_down = time.monotonic()
    time.sleep(5)
