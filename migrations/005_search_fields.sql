-- Search also reads the stored fields (license, keywords, categories, dependencies, description, ...).
-- Some sites, crates.io for one, keep these facts in page parts that text cleaning drops, so they
-- were on the detail page but not in body_text and no search could find them.
-- A generated column cannot be changed in place, so it is dropped (its index goes with it) and added again.
-- The wrapper is declared IMMUTABLE because a generated column needs that; it always gives the same result
-- for the same input and the fixed 'english' configuration.
CREATE FUNCTION fields_tsv(f jsonb) RETURNS tsvector
  LANGUAGE sql IMMUTABLE PARALLEL SAFE
  AS $$ SELECT jsonb_to_tsvector('english', f, '["string"]') $$;

ALTER TABLE document_versions DROP COLUMN search_tsv;
ALTER TABLE document_versions ADD COLUMN search_tsv tsvector GENERATED ALWAYS AS (
  setweight(to_tsvector('english', coalesce(title, '')), 'A') ||
  setweight(fields_tsv(fields), 'B') ||
  setweight(to_tsvector('english', coalesce(left(body_text, 200000), '')), 'B')
) STORED;
CREATE INDEX document_versions_fts_idx ON document_versions USING GIN (search_tsv);
