from scraper.common.config import get_settings
from scraper.common.db import pool
from scraper.rag import cache, store
from scraper.rag.chunking import chunk_version
from scraper.rag.models.factory import get_embedder
from scraper.rag.usage import record_usage


def batches(items: list, size: int):
    for i in range(0, len(items), size):
        yield items[i : i + size]


# Indexes one document version. Returns what happened, for logs and tests.
def index_version(version_id: int, profile: str | None = None) -> dict:
    s = get_settings()
    profile = profile or s.chunk_profile
    embedder = get_embedder()

    with pool().connection() as conn:  # step 1: read only
        version = store.load_version(conn, version_id)
        if version is None:
            return {'status': 'missing'}
        if version['current_version_id'] != version_id:
            return {'status': 'stale'}  # a newer version exists; it has its own job
        chunks = chunk_version(version, profile)
        keys = [cache.text_key(embedder.model, s.embed_dim, c.text) for c in chunks]
        cached = cache.get_many(conn, list(set(keys)))

    # step 2: ask the model, with no database connection held while we wait
    todo = {k: c.text for k, c in zip(keys, chunks, strict=True) if k not in cached}
    fresh: dict[str, list[float]] = {}
    tokens = 0
    for part in batches(list(todo.items()), s.embed_batch):
        vectors, used = embedder.embed([text for _, text in part])
        tokens += used
        fresh.update({key: vec for (key, _), vec in zip(part, vectors, strict=True)})
    every = {**cached, **fresh}

    with pool().connection() as conn, conn.transaction():  # step 3: one transaction
        if fresh:
            cache.put_many(conn, embedder.model, fresh)
            record_usage(conn, 'embed', embedder.model, tokens, 0)
        row = conn.execute(
            'SELECT current_version_id FROM documents WHERE id = %s', (version['document_id'],)
        ).fetchone()
        if row['current_version_id'] != version_id:
            return {'status': 'stale'}  # changed while we were waiting for the model
        store.save_chunks(conn, version, profile, chunks, [every[k] for k in keys])
        dropped = store.drop_other_versions(conn, version['document_id'], version_id, profile)

    if s.graph_enabled and profile == s.chunk_profile:  # profile B exists only for the comparison
        from scraper.crawler.celery_app import app

        app.send_task('graph.extract_version', args=[version_id], queue='extract')

    return {
        'status': 'indexed',
        'chunks': len(chunks),
        'embedded': len(fresh),
        'cached': len(cached),
        'dropped': dropped,
    }
