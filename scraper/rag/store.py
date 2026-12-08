from scraper.rag.cache import to_literal


# One document version with its blocks, as chunk_version() expects. None if the version does not exist.
def load_version(conn, version_id: int) -> dict | None:
    row = conn.execute(
        'SELECT v.id AS version_id, v.version_number, v.title, v.fields, v.document_id, d.site_key, d.url, '
        'd.current_version_id FROM document_versions v JOIN documents d ON d.id = v.document_id '
        'WHERE v.id = %s',
        (version_id,),
    ).fetchone()
    if row is None:
        return None
    row['blocks'] = conn.execute(
        'SELECT type, level, text, data FROM content_blocks WHERE version_id = %s ORDER BY position',
        (version_id,),
    ).fetchall()
    return row


# Saves chunks with their vectors. Safe to run twice: a chunk that already exists is skipped.
def save_chunks(
    conn, version: dict, profile: str, chunks: list, vectors: list[list[float]]
) -> None:
    rows = [
        (
            c.chunk_key,
            version['document_id'],
            version['version_id'],
            version['version_number'],
            version['site_key'],
            version['url'],
            profile,
            c.position,
            list(c.heading_path),
            c.text,
            c.tokens,
            to_literal(vec),
        )
        for c, vec in zip(chunks, vectors, strict=True)
    ]
    with conn.cursor() as cur:
        cur.executemany(
            'INSERT INTO chunks (chunk_key, document_id, document_version_id, document_version, site_key, '
            'url, profile, position, heading_path, text, tokens, embedding) '
            'VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::vector) '
            'ON CONFLICT (chunk_key) DO NOTHING',
            rows,
        )


# Re-indexing: after a document got a new version, its chunks of every other version are removed.
# Nothing else is touched. Returns how many chunks were deleted.
def drop_other_versions(conn, document_id, keep_version_id: int, profile: str) -> int:
    cur = conn.execute(
        'DELETE FROM chunks WHERE document_id = %s AND profile = %s AND document_version_id <> %s',
        (document_id, profile, keep_version_id),
    )
    return cur.rowcount
