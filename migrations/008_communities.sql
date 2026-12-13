-- Session 18 (GraphRAG handbook): communities of the graph, each with a written report.

-- A community is a group of nodes that are linked to each other much more than to the rest of the graph.
-- One level only. The report is written by a model from the nodes' cards (queued job graph.community_report).
CREATE TABLE kg_community (
  id BIGSERIAL PRIMARY KEY,
  size INT NOT NULL,
  title TEXT,
  summary TEXT,
  findings JSONB NOT NULL DEFAULT '[]'::jsonb,
  urls JSONB NOT NULL DEFAULT '[]'::jsonb,   -- the pages of the packages in the group: what a report point cites
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE kg_community_member (
  community_id BIGINT NOT NULL REFERENCES kg_community(id) ON DELETE CASCADE,
  node_id BIGINT NOT NULL REFERENCES kg_node(id) ON DELETE CASCADE,
  PRIMARY KEY (community_id, node_id)
);
CREATE INDEX kg_community_member_node_idx ON kg_community_member (node_id);
