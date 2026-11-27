-- One row per website to crawl. Its behaviour (seeds, selectors, limits) lives in the JSONB config,
-- so adding a site needs no schema change.
CREATE TABLE sites (
  key TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  base_url TEXT NOT NULL,
  fetch_mode TEXT NOT NULL CHECK (fetch_mode IN ('http', 'browser')),
  rps NUMERIC NOT NULL DEFAULT 1 CHECK (rps > 0),
  config JSONB NOT NULL DEFAULT '{}'::jsonb
);

-- Login accounts. Only the Argon2 hash is stored, never the password.
CREATE TABLE users (
  id BIGSERIAL PRIMARY KEY,
  email TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('admin', 'viewer')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- One row per crawl run; its status moves from running to completed or failed.
CREATE TABLE crawls (
  id UUID PRIMARY KEY,
  site_key TEXT NOT NULL REFERENCES sites(key),
  mode TEXT NOT NULL CHECK (mode IN ('full', 'incremental')),
  status TEXT NOT NULL DEFAULT 'running'
    CHECK (status IN ('running', 'finalizing', 'completed', 'failed')),
  max_depth INT NOT NULL,
  max_pages INT NOT NULL,
  created_by BIGINT REFERENCES users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  finished_at TIMESTAMPTZ
);

-- Every URL of a crawl and its state: the source of truth for progress (the Redis seen set only speeds
-- up lookups). The primary key lets a URL be registered only once per crawl.
CREATE TABLE crawl_urls (
  crawl_id UUID NOT NULL REFERENCES crawls(id) ON DELETE CASCADE,
  url_hash TEXT NOT NULL,
  url TEXT NOT NULL,
  depth INT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending', 'in_progress', 'done', 'unchanged', 'removed',
                      'skipped_robots', 'skipped_limit', 'rejected', 'dead')),
  attempts INT NOT NULL DEFAULT 0,
  last_error TEXT,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (crawl_id, url_hash)
);
-- Speeds up the per-crawl progress counts.
CREATE INDEX crawl_urls_status_idx ON crawl_urls (crawl_id, status);

-- One row per URL per site across all crawls. etag and last_modified allow conditional requests (304)
-- in incremental crawls.
CREATE TABLE pages (
  id BIGSERIAL PRIMARY KEY,
  site_key TEXT NOT NULL REFERENCES sites(key),
  url TEXT NOT NULL,
  url_hash TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'removed')),
  etag TEXT,
  last_modified TEXT,
  first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  removed_at TIMESTAMPTZ,
  UNIQUE (site_key, url_hash)
);

-- The raw HTML of every fetch, kept even when the page later fails validation. One row per (crawl, page),
-- so a retried job overwrites its row instead of duplicating it.
CREATE TABLE fetches (
  id BIGSERIAL PRIMARY KEY,
  page_id BIGINT NOT NULL REFERENCES pages(id),
  crawl_id UUID NOT NULL REFERENCES crawls(id) ON DELETE CASCADE,
  fetched_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  status_code INT NOT NULL,
  final_url TEXT NOT NULL,
  headers JSONB NOT NULL DEFAULT '{}'::jsonb,
  html TEXT NOT NULL,
  html_sha256 TEXT NOT NULL,
  duration_ms INT NOT NULL,
  UNIQUE (crawl_id, page_id)
);

-- Finds the latest fetch of a page quickly.
CREATE INDEX fetches_page_idx ON fetches (page_id, fetched_at DESC);

-- A cleaned page. Its id is derived from site and URL; current_version_id points at the newest version.
CREATE TABLE documents (
  id UUID PRIMARY KEY,
  page_id BIGINT NOT NULL UNIQUE REFERENCES pages(id),
  site_key TEXT NOT NULL REFERENCES sites(key),
  url TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'removed')),
  current_version_id BIGINT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Immutable history: a new row only when the content hash changes. search_tsv is a generated column
-- (the title weighs more than the body), so search needs no extra application code.
CREATE TABLE document_versions (
  id BIGSERIAL PRIMARY KEY,
  document_id UUID NOT NULL REFERENCES documents(id),
  version_number INT NOT NULL,
  title TEXT NOT NULL,
  content_hash TEXT NOT NULL,
  crawl_id UUID REFERENCES crawls(id) ON DELETE SET NULL,
  fetch_id BIGINT REFERENCES fetches(id) ON DELETE SET NULL,
  crawled_at TIMESTAMPTZ NOT NULL,
  fields JSONB NOT NULL DEFAULT '{}'::jsonb,
  body_text TEXT NOT NULL,
  search_tsv tsvector GENERATED ALWAYS AS (
    setweight(to_tsvector('english', coalesce(title, '')), 'A') ||
    setweight(to_tsvector('english', coalesce(left(body_text, 200000), '')), 'B')
  ) STORED,
  UNIQUE (document_id, version_number)
);
-- A GIN index makes full-text search fast.
CREATE INDEX document_versions_fts_idx ON document_versions USING GIN (search_tsv);
-- Added afterwards because documents and document_versions reference each other.
ALTER TABLE documents
  ADD CONSTRAINT documents_current_version_fk
  FOREIGN KEY (current_version_id) REFERENCES document_versions(id);

-- The structured content of one version (headings, paragraphs, lists, tables, code) in page order.
CREATE TABLE content_blocks (
  version_id BIGINT NOT NULL REFERENCES document_versions(id) ON DELETE CASCADE,
  position INT NOT NULL,
  type TEXT NOT NULL CHECK (type IN ('heading', 'paragraph', 'list', 'table', 'code')),
  level INT,
  text TEXT NOT NULL DEFAULT '',
  data JSONB NOT NULL DEFAULT '{}'::jsonb,
  PRIMARY KEY (version_id, position)
);

-- The outgoing links of each fetch, in page order.
CREATE TABLE links (
  fetch_id BIGINT NOT NULL REFERENCES fetches(id) ON DELETE CASCADE,
  position INT NOT NULL,
  source_page_id BIGINT NOT NULL REFERENCES pages(id),
  target_url TEXT NOT NULL,
  target_url_hash TEXT NOT NULL,
  link_text TEXT NOT NULL DEFAULT '',
  PRIMARY KEY (fetch_id, position)
);
-- no extra indexes on links: add one on (source_page_id) and one on (target_url_hash)
-- only if you build a backlinks or linked-pages view that needs them

-- Text extracted from linked files such as PDFs (optional feature).
CREATE TABLE attachments (
  id BIGSERIAL PRIMARY KEY,
  page_id BIGINT NOT NULL REFERENCES pages(id),
  url TEXT NOT NULL,
  url_hash TEXT NOT NULL,
  content_type TEXT NOT NULL,
  sha256 TEXT NOT NULL,
  num_pages INT,
  text TEXT NOT NULL DEFAULT '',
  fetched_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (page_id, url_hash)
);

-- Jobs that failed every attempt. An admin can retry each one once (status open, then retried).
CREATE TABLE dead_letter_jobs (
  id BIGSERIAL PRIMARY KEY,
  crawl_id UUID NOT NULL REFERENCES crawls(id) ON DELETE CASCADE,
  site_key TEXT NOT NULL,
  url TEXT NOT NULL,
  url_hash TEXT NOT NULL,
  depth INT NOT NULL,
  attempts INT NOT NULL,
  last_error TEXT NOT NULL,
  failed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'retried')),
  retried_at TIMESTAMPTZ,
  retried_by BIGINT REFERENCES users(id),
  UNIQUE (crawl_id, url_hash)
);

-- Pages rejected by schema validation, with the reasons, for the error list in the UI.
CREATE TABLE validation_rejections (
  id BIGSERIAL PRIMARY KEY,
  crawl_id UUID NOT NULL,
  url TEXT NOT NULL,
  reason TEXT NOT NULL,
  errors JSONB NOT NULL DEFAULT '[]'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);