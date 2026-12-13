-- Session 18 (GraphRAG handbook): find the starting nodes of a question by meaning.

-- kg_node.embedding was reserved in 005. It is filled by `python -m scraper.graph.embed_nodes`.
CREATE INDEX kg_node_embedding_idx ON kg_node USING hnsw (embedding vector_cosine_ops);
