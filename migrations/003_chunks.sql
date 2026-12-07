CREATE TABLE chunks (
  id BIGSERIAL PRIMARY KEY,
  chunk_key TEXT NOT NULL UNIQUE,  -- hash of version id, profile and position: re-running creates no duplicates
  document_id UUID NOT NULL REFERENCES documents(id),
  document_version_id BIGINT NOT NULL REFERENCES document_versions(id) ON DELETE CASCADE,
  document_version INT NOT NULL,   -- the human version number (1, 2, 3)
  site_key TEXT NOT NULL,
  url TEXT NOT NULL,
  profile TEXT NOT NULL,
  position INT NOT NULL,
  heading_path TEXT[] NOT NULL,
  text TEXT NOT NULL,
  tokens INT NOT NULL,
  embedding vector(1024),
  search_tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', text)) STORED,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX chunks_doc_profile_idx ON chunks (document_id, profile);
CREATE INDEX chunks_site_idx ON chunks (site_key, profile);
CREATE INDEX chunks_fts_idx ON chunks USING GIN (search_tsv);
CREATE INDEX chunks_vec_idx ON chunks USING hnsw (embedding vector_cosine_ops);