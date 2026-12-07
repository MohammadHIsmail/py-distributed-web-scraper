import logging
import uuid
from datetime import UTC, datetime

from pydantic import ValidationError

from scraper.common.config import get_settings
from scraper.common.db import pool
from scraper.crawler import storage
from scraper.crawler.clean import clean_html
from scraper.crawler.fetch import PermanentRejection
from scraper.crawler.schema import CleanDocument, reject
from scraper.rag.publish import enqueue_index

log = logging.getLogger(__name__)


# A new version is only created when the hash of the cleaned content changed.
def has_changed(latest_hash: str | None, new_hash: str) -> bool:
    return latest_hash is None or latest_hash != new_hash


# Turns one fetched page into stored data in two transactions: (1) raw fetch and links, then
# (2) document and version. Returns the page's links so the crawl can follow them.
def process_page(crawl: dict, site: dict, url: str, result) -> list[str]:
    html = result.text.replace('\x00', '')
    cleaned = clean_html(html, site['config'].get('selectors', {}), url, site['key'])
    now = datetime.now(UTC)
    # Deterministic id: the same site and URL always map to the same document.
    doc_id = uuid.uuid5(uuid.NAMESPACE_URL, f'{site["key"]}:{url}')
    new_version_id = None
    with pool().connection() as conn:
        with conn.transaction():  # transaction 1: raw data and links
            page_id, fetch_id = storage.save_fetch(
                conn, crawl['id'], site['key'], url, result, html, cleaned.links
            )
        try:  # validate the shape; the database assigns the final version number under a lock
            CleanDocument(
                id=doc_id,
                url=url,
                site=site['key'],
                title=cleaned.title,
                blocks=cleaned.blocks,
                content_hash=cleaned.content_hash,
                crawled_at=now,
                version=1,
                fields=cleaned.fields,
            )
        except ValidationError as error:
            with conn.transaction():
                reason = reject(conn, str(crawl['id']), url, error)
            raise PermanentRejection(f'schema validation failed: {reason}') from error
        with conn.transaction():  # transaction 2: document and version
            storage.ensure_document(conn, doc_id, page_id, site['key'], url)
            latest = storage.latest_version(conn, doc_id)
            if has_changed(latest['content_hash'] if latest else None, cleaned.content_hash):
                # Versions are numbered 1, 2, 3 and never edited or deleted afterwards.
                number = (latest['version_number'] if latest else 0) + 1
                new_version_id = storage.add_version(
                    conn, doc_id, number, cleaned, crawl['id'], fetch_id, now
                )
            else:
                storage.keep_active(conn, doc_id)
    # Both transactions have committed here, so the embedder can already see the version.
    if new_version_id is not None and get_settings().rag_enabled:
        try:
            enqueue_index(new_version_id)
        except Exception:  # a broker hiccup must not fail the page; `rag.reindex` repairs it later
            log.exception('could not queue indexing for version %s', new_version_id)
    return [link['target_url'] for link in cleaned.links]
