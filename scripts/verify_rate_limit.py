import multiprocessing as mp
import os
import time

import redis

from scraper.crawler.ratelimit import DomainRateLimiter

DURATION_S = 20
RPS = 2.0
PROCESSES = 8


def run(url: str, stop_at: float, out) -> None:
    limiter = DomainRateLimiter(redis.Redis.from_url(url, decode_responses=True))
    grants = 0
    while time.time() < stop_at:
        limiter.acquire('verify.test', RPS)
        if time.time() < stop_at:
            grants += 1
    out.put(grants)


if __name__ == '__main__':
    url = os.getenv('VERIFY_REDIS_URL', 'redis://localhost:6379/0')
    redis.Redis.from_url(url).delete('rl:verify.test')
    out = mp.Queue()
    stop_at = time.time() + DURATION_S
    procs = [mp.Process(target=run, args=(url, stop_at, out)) for _ in range(PROCESSES)]
    for proc in procs:
        proc.start()
    total = sum(out.get() for _ in procs)
    for proc in procs:
        proc.join()
    limit = int(DURATION_S * RPS) + 1
    print(
        f'{PROCESSES} processes for {DURATION_S}s at {RPS}/s: {total} grants (limit about {limit})'
    )
    assert total <= limit + 1, 'the shared limit was exceeded'
