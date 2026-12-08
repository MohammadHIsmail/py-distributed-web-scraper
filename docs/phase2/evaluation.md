# Evaluation (Part B)

## Summary
- Retrieval is hybrid search (keyword plus vector, fused by reciprocal rank) over chunks of the stored pages. With the fields card in place, RAG answers 73% of the answerable questions correctly and refuses all 4 unanswerable ones.
- The fields card was the biggest single improvement: correct went from 35% to 73%.
- The two chunking profiles tie. Profile A is kept because it is cheaper per answer.
- Of the three optional steps, query rewrite did nothing on clean questions, the name match gained two questions for free, and re-ranking gained up to three at about twice the answer cost.
- RAG cannot answer the two listing questions in any setting. This is the case Part C (GraphRAG) is built for.

## Question set
30 questions in eval/questions.json (10 single fact, 6 multi-source, 8 multi-hop, 2 listing, 4 unanswerable).
Every expected answer was checked on the live page on the date in `checked_on` (2026-12-07). Fingerprint: 61a8be4851f0.

"Correct" is counted over the 26 answerable questions, so one question is about 4 points. Recall@5 and Coverage@5 count whether the expected pages are among the 5 best retrieved chunks.

## Results per category (profile A, model gpt-6-luna)
| Category | Questions | Recall@5 | Coverage@5 | Correct | Partial | Refused wrongly | Refused correctly |
| --- | --- | --- | --- | --- | --- | --- | --- |
| single_fact | 10 | 100% | 100% | 100% | 0% | 0% | - |
| multi_source | 6 | 50% | 33% | 17% | 0% | 83% | - |
| multi_hop | 8 | 100% | 100% | 100% | 0% | 0% | - |
| listing | 2 | 0% | 0% | 0% | 0% | 100% | - |
| unanswerable | 4 | - | - | - | - | - | 100% |
| all | 30 | 81% | 77% | 73% | 0% | 27% | 100% |

The system never invented an answer to an unanswerable question. Every failure is a refusal of an answerable question, because the citation check turns a claim it cannot find in the retrieved text into a refusal.

### The fields card (before and after)
Each package page now starts with a small chunk of its stored facts (license, keywords, categories, dependencies). The first baseline had no such chunk, and the crates.io license is not in the page text at all, so no crate license question could be answered.

| Category | Recall@5 before card | Correct before card | Recall@5 after card | Correct after card |
| --- | --- | --- | --- | --- |
| single_fact | 80% | 70% | 100% | 100% |
| multi_source | 0% | 0% | 50% | 17% |
| multi_hop | 38% | 25% | 100% | 100% |
| listing | 0% | 0% | 0% | 0% |
| all | 42% | 35% | 81% | 73% |

## Chunking comparison
Profile A: about 300 tokens, no overlap, 5,000 chunks (average 210 tokens). Profile B: about 600 tokens, one unit of overlap, 4,204 chunks (average 343 tokens).

| Category | Recall@5 A | Correct A | Partial A | Recall@5 B | Correct B | Partial B |
| --- | --- | --- | --- | --- | --- | --- |
| single_fact | 100% | 100% | 0% | 100% | 100% | 0% |
| multi_source | 50% | 17% | 0% | 50% | 17% | 0% |
| multi_hop | 100% | 100% | 0% | 100% | 100% | 0% |
| listing | 0% | 0% | 0% | 0% | 0% | 0% |
| unanswerable | - | - | - | - | - | - |
| all | 81% | 73% | 0% | 81% | 73% | 0% |

**Decision: keep profile A.** The profiles tie in every category. The tie is broken by cost: A's chunks are smaller, so each answer sends less text to the model and each citation points to a smaller passage. An earlier run showed A slightly ahead (81% against 77%), but that gap came from one stray test-site chunk that took a retrieval slot, and it disappeared once the chunk was removed. Full reasoning in `docs/phase2/chunking-comparison.md`.

## Query rewrite, name match and re-ranking
Baseline is `rag-A` (profile A, fields card, all three switches off). Each run used the same 30 questions and the same judge.

| Run | Recall@5 | Coverage@5 | Correct | Median latency | Extra cost per run |
| --- | --- | --- | --- | --- | --- |
| Baseline | 81% | 77% | 73% | 1.8 s | - |
| Query rewrite | 81% | 77% | 73% | 3.1 s | about $0.002 |
| Name match | 81% | 81% | 81% | 1.8 s | none (plain SQL) |
| Re-ranking | 81% | 81% | 85% | 4.7 s | about $0.014 |
| All three | 81% | 81% | 85% | 5.8 s | about $0.016 |

Per-category tables:

Query rewrite
| Category | Recall@5 rag-A | Correct rag-A | Recall@5 rag-A-rewrite | Correct rag-A-rewrite |
| --- | --- | --- | --- | --- |
| single_fact | 100% | 100% | 100% | 100% |
| multi_source | 50% | 17% | 50% | 17% |
| multi_hop | 100% | 100% | 100% | 100% |
| listing | 0% | 0% | 0% | 0% |
| all | 81% | 73% | 81% | 73% |

Name match
| Category | Recall@5 rag-A | Correct rag-A | Recall@5 rag-A-names | Correct rag-A-names |
| --- | --- | --- | --- | --- |
| single_fact | 100% | 100% | 100% | 100% |
| multi_source | 50% | 17% | 50% | 50% |
| multi_hop | 100% | 100% | 100% | 100% |
| listing | 0% | 0% | 0% | 0% |
| all | 81% | 73% | 81% | 81% |

Re-ranking
| Category | Recall@5 rag-A | Correct rag-A | Recall@5 rag-A-rerank | Correct rag-A-rerank |
| --- | --- | --- | --- | --- |
| single_fact | 100% | 100% | 100% | 100% |
| multi_source | 50% | 17% | 50% | 67% |
| multi_hop | 100% | 100% | 100% | 100% |
| listing | 0% | 0% | 0% | 0% |
| all | 81% | 73% | 81% | 85% |

All three together
| Category | Recall@5 rag-A | Correct rag-A | Recall@5 rag-A-all | Correct rag-A-all |
| --- | --- | --- | --- | --- |
| single_fact | 100% | 100% | 100% | 100% |
| multi_source | 50% | 17% | 50% | 67% |
| multi_hop | 100% | 100% | 100% | 100% |
| listing | 0% | 0% | 0% | 0% |
| all | 81% | 73% | 81% | 85% |

**Query rewrite.** No change on the 30 questions (73% correct, identical retrieved pages): the model returned each question unchanged because they are already full sentences, so `rewritten_question` stays empty. It costs one extra model call per question, about $0.002 per run, and adds about 1.3 seconds to the median latency.

**Name match.** Correct went from 73% to 81% (two more questions: ms-04 and ms-06, where the baseline found only one of the two named pages) and Coverage@5 from 77% to 81%; Recall@5 stayed at 81%. It adds no model calls and no cost, because the third list comes from one SQL query on the page name.

**Re-ranking.** Correct went from 73% to 85% (three more questions: ms-04, ms-06 and ms-01), with Recall@5 unchanged at 81%. It fixes the same two questions as the name match, because asking for 20 candidates before keeping 10 brings the missing page into the pool. The third question, ms-01, was credited by the judge, but the crate's license (`Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT`) is not exactly the one the question asked for, so a stricter grading would put re-ranking level with the name match at 81%. It costs about $0.014 per run, roughly as much as answering the 30 questions ($0.012), and raises the median latency from 1.8 to 4.7 seconds.

**All three together.** The same 85% as re-ranking alone: the name match fixes questions the larger candidate pool already fixes. Choosing between them is a cost decision. The name match is free and instant, while re-ranking doubles the cost and slows each answer.

### Rewrite on vague questions
To test the rewriter where it should matter, the same 30 questions were reduced to short notes such as `a2ps license?` or `act and darling same license?` (`eval/questions-vague.json`, fingerprint 4f8825e52ceb). These runs are compared only with each other.

| Category | Recall@5 vague | Correct vague | Recall@5 vague + rewrite | Correct vague + rewrite |
| --- | --- | --- | --- | --- |
| single_fact | 90% | 90% | 100% | 100% |
| multi_source | 50% | 50% | 50% | 50% |
| multi_hop | 100% | 100% | 100% | 100% |
| listing | 50% | 0% | 50% | 0% |
| all | 81% | 77% | 85% | 81% |

With the rewrite, one more single-fact question is answered. A small gain, which comes from putting words like "Homebrew formula" and "crate" back into the search.

**Limits.** 30 questions and one run per setting. A difference of one or two questions could change on another run, so the effect of the optional steps is indicative, not proven.

## Judge hand check
10 answers graded by hand (ids sf-01, sf-02, mh-03, mh-04, mh-06, ms-01, ms-03, ms-05, ls-01, ls-02), spread over the categories, from the `rag-A` run: 6 correct and 4 wrong according to the judge. Agreement: 100%. Disagreements: none. The 4 wrong answers were all refusals of answerable questions, and I agreed with the judge that they were wrong. The sheet is `eval/results/rag-A.handcheck.csv`. The sample did not include the one doubtful judgement noted above (ms-01 in the re-ranking run), so the judge is slightly generous when an answer gives a license that overlaps the one asked for.

## Three failures
All three are from the baseline run `rag-A`.

**1. ls-01: "List the crates in the crawled pages that are licensed as Unlicense OR MIT."**
- The system answered: "The crawled pages do not contain enough information to answer this question."
- Expected: aho-corasick, byteorder and memchr.
- Cause: retrieval, not the data. The three crates' fields cards are in the index with `License: Unlicense OR MIT`. The 10 retrieved chunks were crates list pages, the Homebrew list page and unrelated F-Droid apps. Keyword ranking gives no extra weight to a rare word like "unlicense", so the three cards tie with unrelated pages, and a listing needs every matching page while retrieval returns only the top 10 chunks. None of the optional steps fixed it. ls-02 fails for the same reason.

**2. ms-03: "Name one Homebrew formula and one Rust crate that are both licensed as Apache-2.0 OR MIT, in that order."**
- The system answered: the same refusal.
- Expected: any valid pair, for example ada-url and fastrand.
- Cause: retrieval ranking. The question names no page, so there is nothing to match by name. The word "licensed" pulls in the formula called `addlicense`, and "Apache-2.0 OR MIT" matches a large share of all pages. No crate with that license was among the retrieved chunks. Re-ranking brought in formulas such as argc and adrs but still no crate with that license, so the question stayed refused in every run.

**3. ms-06: "Do the Homebrew formula abseil and the F-Droid app app.knotwork.android use the same license?"**
- The system answered: the same refusal.
- Expected: yes, both are Apache 2.0 (Homebrew writes Apache-2.0, F-Droid writes Apache License 2.0).
- Cause: retrieval missed one of the two named pages. `abseil` was found, but the F-Droid page for `app.knotwork.android` never ranked: the search returned other apps with similar words. This one was fixed later by the name match, which finds a page by the last part of its URL, and by re-ranking, whose larger candidate pool contains the page.

## Cost
Totals from `model_usage`, which counts everything run on this database since the start of the project (indexing, both profiles, development and all evaluation runs). Rows from the fake test providers (`fake-chat`, `fake-embed`) cost nothing and are left out.

| Task | Model | Input tokens | Output tokens | Cost (USD) |
| --- | --- | --- | --- | --- |
| embed (indexing) | text-embedding-3-small | 2,172,152 | 0 | 0.0434 |
| embed_query | text-embedding-3-small | 6,153 | 0 | 0.0000 |
| answer | gpt-6-luna | 1,633,744 | 25,851 | 0.1624 |
| rerank | gpt-6-luna | 191,365 | 19,306 | 0.0288 |
| rewrite | gpt-6-luna | 18,278 | 7,684 | 0.0057 |
| **Total** | | | | **0.2403** |

- The judge cost is recorded in each results file: $0.0007 to $0.0009 per run, $0.0067 in total over the 9 runs. With it, everything in Part B so far cost about $0.25.
- One answer costs about $0.0004, so a 30-question run costs about $0.012. Answers read about 4,000 input tokens each (the retrieved chunks) and write about 65 tokens.
- Per-run extras: query rewrite about $0.002 (about 200 input tokens per call), re-ranking about $0.014 (about 3,100 input tokens per call, since it reads 20 passages), name match nothing.
- Indexing both profiles and re-indexing after the fields card cost about $0.04 in embeddings.
- Median latency of an answer is 1.8 seconds without optional steps (3.1 s with rewrite, 4.7 s with re-ranking, 5.8 s with all three).
