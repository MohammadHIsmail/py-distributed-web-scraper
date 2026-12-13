# Report outline (Phase 2)

Tick each line against the brief before handing in. The numbers and the sources of each section are listed under it.

- [ ] 1. What was built and the architecture picture. Source: `docs/phase2/architecture.md` (the sequence diagram).
- [ ] 2. The data, and the Phase 1 gap that was fixed (the sites did not expose the same facts, so the cleaner now derives name, license, keywords, categories, dependencies, repository; they change the content hash). Phase 1 already stored blocks, links and versions. Source: `scraper/crawler/common_fields.py`, `docs/phase2/decisions.md`.
- [ ] 3. Chunking and the two profiles, with the comparison. Source: `docs/phase2/chunking-comparison.md`.
- [ ] 4. Retrieval and fusion (keyword, vector, reciprocal rank fusion, the optional rewrite, name match and re-ranking with their comparisons). Source: `docs/phase2/evaluation.md`, `eval/results/*-comparison.md`.
- [ ] 5. Answers, citations, refusals, and how citations are verified. Source: `docs/phase2/architecture.md`, `scraper/rag/citations.py`.
- [ ] 6. Evaluation: the 30 questions, the judge, the hand check and the agreement. Source: `docs/phase2/evaluation.md`, `eval/results/graph-A.handcheck.csv`.
- [ ] 7. The graph: ontology, extraction, entity resolution with the hand check (rules, then the model pass for look-alikes, sampled with `merge_check --rule llm`), strength scores, evidence, pruning on update, traversal, the LINKS_TO edges. Source: `graph/ontology.md`, `docs/phase2/link-check.csv`, `docs/phase2/merge-check.csv`.
- [ ] 8. RAG against GraphRAG per category, and the failures. Source: `docs/phase2/graphrag-comparison.md`, `eval/results/rag-vs-graph.md`.
- [ ] 9. Cost and speed. Source: the cost sections of `docs/phase2/graphrag-comparison.md` and `docs/phase2/model-choice.md`; the total from the `model_usage` table, which includes the later graph rebuild.
- [ ] 10. Limits, what you would do next, and how AI help was used (the commit trailers show it). Limits to name: the crates `repository` field holds the Package URL link, a generic word in a question can switch off the node the question is about (`ms-02`), one wrong license edge from a sentence about a part of an app (`ls-02`), the generic categories and the duplicate F-Droid nodes; vector starting nodes and global search are off by default because the first scored lower and the second lists points without counts; `baresip+` was merged into `baresip`; the judge is a model on 30 questions, so one question is worth about 3 points; the better order of facts raised Recall@5 from 85% to 92% without changing a verdict.
