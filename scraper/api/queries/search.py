from scraper.common.db import pool

# Full-text search over each document's current version: its title, stored fields and text.
# websearch_to_tsquery accepts normal search syntax (quotes, -word, or) and does not raise errors on odd input.
# Matches in the snippet are wrapped in the two bracket characters, not HTML, so the UI can highlight them without trusting markup.
SEARCH_SQL = """
-- Rank and page first, then build snippets only for the rows returned (ts_headline is slow).
WITH hits AS (
  SELECT d.id, d.site_key, d.url, v.title, v.body_text, v.fields, ts_rank_cd(v.search_tsv, q.query) AS rank
  FROM documents d
  JOIN document_versions v ON v.id = d.current_version_id
  CROSS JOIN (SELECT websearch_to_tsquery('english', %(q)s) AS query) q
  WHERE d.status = 'active' AND v.search_tsv @@ q.query
    AND (%(site)s::text IS NULL OR d.site_key = %(site)s::text)
  ORDER BY rank DESC, d.id LIMIT %(limit)s OFFSET %(offset)s
)
SELECT h.id, h.site_key, h.url, h.title, h.rank,
  ts_headline('english',
    -- When the query matches the stored license, put it in front so the snippet can show it: on some sites
    -- (crates.io) the license is not part of the page text.
    CASE WHEN h.fields->>'license' IS NOT NULL
          AND to_tsvector('english', h.fields->>'license') @@ websearch_to_tsquery('english', %(q)s)
         THEN 'License: ' || (h.fields->>'license') || E'\n' ELSE '' END || h.body_text,
    websearch_to_tsquery('english', %(q)s),
    'StartSel=\u27e6, StopSel=\u27e7, MaxFragments=2, MaxWords=30, MinWords=10') AS snippet
FROM hits h ORDER BY h.rank DESC, h.id
"""


# Values go in as named parameters (%(q)s), never into the SQL text, so search input cannot inject SQL.
def search_documents(q: str, site: str | None, limit: int, offset: int) -> list[dict]:
    with pool().connection() as conn:
        return conn.execute(
            SEARCH_SQL, {'q': q, 'site': site, 'limit': limit, 'offset': offset}
        ).fetchall()
