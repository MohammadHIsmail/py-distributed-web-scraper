from pathlib import Path

import psycopg

from scraper.common.config import get_settings


def run_migrations() -> None:
    with psycopg.connect(get_settings().database_url, autocommit=True) as conn:
        conn.execute('SELECT pg_advisory_lock(727274)')
        conn.execute(
            'CREATE TABLE IF NOT EXISTS schema_migrations ('
            'name TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT now())'
        )
        done = {row[0] for row in conn.execute('SELECT name FROM schema_migrations')}
        for path in sorted(Path('migrations').glob('*.sql')):
            if path.name in done:
                continue
            with conn.transaction():
                conn.execute(path.read_text())
                conn.execute('INSERT INTO schema_migrations (name) VALUES (%s)', (path.name,))
        conn.execute('SELECT pg_advisory_unlock(727274)')
