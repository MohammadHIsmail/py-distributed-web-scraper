-- A thing in the graph. (type, key) is its identity; key comes from the normalization rules.
CREATE TABLE kg_node (
  id BIGSERIAL PRIMARY KEY,
  type TEXT NOT NULL,
  key TEXT NOT NULL,
  name TEXT NOT NULL,
  squeezed TEXT NOT NULL,          -- letters and digits only: the key of the loose merge rule
  props JSONB NOT NULL DEFAULT '{}'::jsonb,
  embedding vector(1024),          -- reserved for node search by meaning; not filled in this project
  UNIQUE (type, key)
);
CREATE INDEX kg_node_squeezed_idx ON kg_node (type, squeezed);
CREATE INDEX kg_node_name_idx ON kg_node (lower(name));

-- Other spellings of the same node, kept after a merge.
CREATE TABLE kg_alias (
  node_id BIGINT NOT NULL REFERENCES kg_node(id) ON DELETE CASCADE,
  alias TEXT NOT NULL,
  PRIMARY KEY (node_id, alias)
);
CREATE INDEX kg_alias_lower_idx ON kg_alias (lower(alias));

CREATE TABLE kg_edge (
  id BIGSERIAL PRIMARY KEY,
  type TEXT NOT NULL,
  src_id BIGINT NOT NULL REFERENCES kg_node(id) ON DELETE CASCADE,
  dst_id BIGINT NOT NULL REFERENCES kg_node(id) ON DELETE CASCADE,
  props JSONB NOT NULL DEFAULT '{}'::jsonb,
  UNIQUE (type, src_id, dst_id, props)
);
CREATE INDEX kg_edge_src_idx ON kg_edge (src_id, type);
CREATE INDEX kg_edge_dst_idx ON kg_edge (dst_id, type);

-- Where a node or an edge comes from. Exactly one of node_id and edge_id is set.
-- chunk_id has no foreign key on purpose: chunks of an old version are deleted when a page is
-- re-indexed, and the old evidence is removed by the update step (P2-27), not by a cascade.
CREATE TABLE kg_evidence (
  id BIGSERIAL PRIMARY KEY,
  node_id BIGINT REFERENCES kg_node(id) ON DELETE CASCADE,
  edge_id BIGINT REFERENCES kg_edge(id) ON DELETE CASCADE,
  document_id UUID NOT NULL,
  document_version INT NOT NULL,
  chunk_id BIGINT,
  source_url TEXT NOT NULL,
  span TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK ((node_id IS NOT NULL)::int + (edge_id IS NOT NULL)::int = 1)
);
CREATE UNIQUE INDEX kg_evidence_node_uq ON kg_evidence (node_id, document_id, document_version, md5(span))
  WHERE node_id IS NOT NULL;
CREATE UNIQUE INDEX kg_evidence_edge_uq ON kg_evidence (edge_id, document_id, document_version, md5(span))
  WHERE edge_id IS NOT NULL;
CREATE INDEX kg_evidence_doc_idx ON kg_evidence (document_id, document_version);
CREATE INDEX kg_evidence_chunk_idx ON kg_evidence (chunk_id);

-- Every merge by the normalized-key or loose rule, to hand-check 20 of them for the report.
CREATE TABLE kg_merge_log (
  id BIGSERIAL PRIMARY KEY,
  node_id BIGINT NOT NULL REFERENCES kg_node(id) ON DELETE CASCADE,
  surface TEXT NOT NULL,
  rule TEXT NOT NULL CHECK (rule IN ('key', 'loose')),
  source_url TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- What the validator refused (unknown type, quote not in the chunk, ...): no free-form relations get in.
CREATE TABLE kg_rejected (
  id BIGSERIAL PRIMARY KEY,
  chunk_id BIGINT,
  source_url TEXT NOT NULL,
  item JSONB NOT NULL,
  reason TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Extraction results by content hash: the same chunk text with the same model and prompt is never paid twice.
CREATE TABLE extraction_cache (
  text_key TEXT PRIMARY KEY,
  result JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);