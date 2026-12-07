-- One row per question (kind 'ask') or search (kind 'search'). The API creates it, the QA worker fills the result.
CREATE TABLE qa_requests (
  id UUID PRIMARY KEY,
  kind TEXT NOT NULL CHECK (kind IN ('ask', 'search')),
  question TEXT NOT NULL,
  options JSONB NOT NULL DEFAULT '{}'::jsonb,
  status TEXT NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'done', 'failed')),
  result JSONB,
  error TEXT,
  created_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  finished_at TIMESTAMPTZ
);
CREATE INDEX qa_requests_created_idx ON qa_requests (created_at DESC);