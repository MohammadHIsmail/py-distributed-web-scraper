CREATE EXTENSION IF NOT EXISTS vector;

-- One row per distinct text that was embedded. The key is a hash of model, dimension and text, so the
-- same text is never paid for twice (the brief asks for caching by content hash).
CREATE TABLE embedding_cache (
  text_key TEXT PRIMARY KEY,
  model TEXT NOT NULL,
  embedding vector(1024) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Every model call, for the cost table in the report.
CREATE TABLE model_usage (
  id BIGSERIAL PRIMARY KEY,
  at TIMESTAMPTZ NOT NULL DEFAULT now(),
  task TEXT NOT NULL,
  model TEXT NOT NULL,
  input_tokens BIGINT NOT NULL DEFAULT 0,
  cached_input_tokens BIGINT NOT NULL DEFAULT 0,  -- the part of input_tokens served from the prompt cache
  output_tokens BIGINT NOT NULL DEFAULT 0,
  cost_usd NUMERIC(12, 6) NOT NULL DEFAULT 0
);

-- Jobs that failed after every retry. Same idea as the Phase 1 dead-letter queue.
CREATE TABLE model_dead_letters (
  id BIGSERIAL PRIMARY KEY,
  queue TEXT NOT NULL,
  job TEXT NOT NULL,
  arg JSONB NOT NULL,
  error TEXT NOT NULL,
  attempts INT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  retried_at TIMESTAMPTZ
);