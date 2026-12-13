import uuid

import psycopg
import pytest
from psycopg.types.json import Jsonb

from scraper.common.config import get_settings
from scraper.common.db import pool
from scraper.common.migrate import run_migrations
from scraper.common.redis_client import redis_client
from scraper.crawler import process
from scraper.rag import indexer

from .helpers import fetched, page_html

# Every table the tests write to; TRUNCATE ... CASCADE empties them together.
TABLES = (
    'embedding_cache, model_usage, model_dead_letters, '
    'kg_community_member, kg_community, kg_evidence, kg_edge, kg_alias, kg_merge_log, kg_rejected, kg_node, extraction_cache, chunks, '
    'links, content_blocks, document_versions, fetches, documents, pages, dead_letter_jobs, '
    'validation_rejections, crawl_urls, crawls, sites, users'
)


# Runs once per test session: creates the test database if it is missing and applies the migrations.
@pytest.fixture(scope='session', autouse=True)
def database():
    url = get_settings().database_url
    base, name = url.rsplit('/', 1)
    # CREATE DATABASE cannot run inside the database being created, so connect to the default 'postgres' one.
    with psycopg.connect(base + '/postgres', autocommit=True) as conn:
        if not conn.execute('SELECT 1 FROM pg_database WHERE datname = %s', (name,)).fetchone():
            conn.execute(f'CREATE DATABASE {name}')
    run_migrations()


# Before every test: empty all tables and Redis, so no test depends on another one.
@pytest.fixture(autouse=True)
def clean_state():
    with pool().connection() as conn:
        conn.execute(f'TRUNCATE {TABLES} RESTART IDENTITY CASCADE')
    redis_client().flushdb()
    yield


@pytest.fixture
def site():
    # A fake site with small limits (2 levels, 5 pages), so tests can reach the limits quickly.
    config = {
        'allowed_hosts': ['t.test'],
        'seeds': ['http://t.test/items?page=1'],
        'max_depth': 2,
        'max_pages': 5,
        'selectors': {'main': 'main', 'title': 'h1'},
    }
    with pool().connection() as conn:
        conn.execute(
            'INSERT INTO sites (key, name, base_url, fetch_mode, rps, config) VALUES (%s, %s, %s, %s, %s, %s)',
            ('t', 'Test', 'http://t.test', 'http', 100, Jsonb(config)),
        )
    return {'key': 't', 'config': config}


@pytest.fixture
def crawl(site):
    # A crawl row for that site, with the same limits as its config.
    crawl_id = str(uuid.uuid4())
    with pool().connection() as conn:
        conn.execute(
            "INSERT INTO crawls (id, site_key, mode, max_depth, max_pages) VALUES (%s, 't', 'full', 2, 5)",
            (crawl_id,),
        )
    return {'id': crawl_id, 'site_key': 't', 'mode': 'full', 'max_depth': 2, 'max_pages': 5}


@pytest.fixture
def user():
    with pool().connection() as conn:
        return conn.execute(
            "INSERT INTO users (email, password_hash, role) VALUES ('a@x.test', 'x', 'admin') RETURNING id"
        ).fetchone()['id']


@pytest.fixture
def published(monkeypatch):
    # Replaces publish_url with a recorder, so tests can assert what would have been queued without RabbitMQ.
    calls = []

    def record(crawl_id, url, depth):
        calls.append((str(crawl_id), url, depth))

    monkeypatch.setattr('scraper.crawler.publisher.publish_url', record)
    return calls


@pytest.fixture
def indexed_version(crawl, site):
    # Returns a function: indexed_version({'name': 'wget'}) crawls the test page, stores those fields
    # on its version, indexes it with the fake embedder, and returns the version id.
    def make(fields: dict) -> int:
        url = 'http://t.test/docs/index.html'
        process.process_page(crawl, site, url, fetched(page_html('static_page.html'), url))
        with pool().connection() as conn:
            version_id = conn.execute(
                'SELECT id FROM document_versions ORDER BY id DESC LIMIT 1'
            ).fetchone()['id']
            conn.execute(
                'UPDATE document_versions SET fields = %s WHERE id = %s',
                (Jsonb(fields), version_id),
            )
        indexer.index_version(version_id)
        return version_id

    return make
