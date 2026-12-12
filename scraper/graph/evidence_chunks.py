CURRENT = """
SELECT c.id, c.url, c.site_key, c.heading_path, c.text, c.document_id, c.document_version,
       v.crawled_at AS fetched_at
FROM chunks c
JOIN documents d ON d.id = c.document_id AND d.current_version_id = c.document_version_id
JOIN document_versions v ON v.id = c.document_version_id
WHERE c.id = ANY(%s)
"""


# Session 18, local search step 4: "collect the source chunks". The facts carry the quote that proves them;
# this adds the chunks those quotes were found in, nearest fact first, so the model also sees the text around
# the quote. A chunk the question's own retrieval already returned is not sent twice, and a chunk of an old
# version (the page changed since) is left out. Same shape as a retrieved chunk, with no scores.
def chunks_behind(conn, facts: list[dict], skip: set[int], limit: int) -> list[dict]:
    if limit <= 0:
        return []
    wanted = list(dict.fromkeys(i for f in facts for i in f.get('chunk_ids', []) if i not in skip))
    if not wanted:
        return []
    rows = {r['id']: r for r in conn.execute(CURRENT, (wanted,)).fetchall()}
    found = [rows[i] for i in wanted if i in rows][:limit]
    return [{**r, 'score': 0.0, 'keyword_rank': None, 'vector_rank': None} for r in found]
