-- Session 18 (GraphRAG handbook): how clearly the page states a relation, from 1 to 10, as rated by the model.
-- Relations made from a page's own fields (no model) have none: they are exact. One value per piece of evidence,
-- because the same relation can be stated on several pages.
ALTER TABLE kg_evidence ADD COLUMN strength SMALLINT CHECK (strength BETWEEN 1 AND 10);

-- A merge decided by a model after the rules (scraper.graph.lookalikes) is logged like the others.
ALTER TABLE kg_merge_log DROP CONSTRAINT kg_merge_log_rule_check;
ALTER TABLE kg_merge_log ADD CONSTRAINT kg_merge_log_rule_check CHECK (rule IN ('key', 'loose', 'llm'));
