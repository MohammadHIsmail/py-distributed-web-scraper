from fastapi import APIRouter
from kombu import Connection

from scraper.common.config import get_settings
from scraper.common.db import pool
from scraper.common.redis_client import redis_client

router = APIRouter(tags=['health'])


# passive=True only inspects the queue and never creates it, so the health check has no side effects.
def queue_depth() -> int | None:
    try:
        with Connection(get_settings().amqp_url) as conn:
            return conn.channel().queue_declare(queue='crawl', passive=True).message_count
    except Exception:
        return None  # the queue does not exist before the first publish


# Answers 'degraded' instead of failing, so the dashboard still loads while a dependency is down.
@router.get('/health')
def health() -> dict:
    checks = {'db': False, 'redis': False}
    workers = 0
    try:
        with pool().connection() as conn:
            conn.execute('SELECT 1')
        checks['db'] = True
    except Exception:
        pass
    try:
        r = redis_client()
        r.ping()
        checks['redis'] = True
        # Every live worker refreshes a Redis key that expires after 30 s, so counting keys counts live workers.
        workers = sum(1 for _ in r.scan_iter('worker:*'))
    except Exception:
        pass
    status = 'ok' if all(checks.values()) else 'degraded'
    return {'status': status, **checks, 'queue_depth': queue_depth(), 'active_workers': workers}
