from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from scraper.common.config import get_settings

_pool: ConnectionPool | None = None


def pool() -> ConnectionPool:
    # created lazily inside each process, never before Celery forks
    global _pool
    if _pool is None:
        _pool = ConnectionPool(
            get_settings().database_url,
            min_size=1,
            max_size=5,
            kwargs={'row_factory': dict_row},
            open=True,
        )
    return _pool
