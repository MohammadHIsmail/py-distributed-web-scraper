# Distributed Web Scraper: Phase 2 report (RAG and GraphRAG)

Dec 13, 2026

## 1. Architecture

Phase 2 adds three services to the Phase 1 crawler (an embedder, an extractor and a question worker), all working on the same PostgreSQL database with pgvector. It is switched on with `RAG_ENABLED` and `GRAPH_ENABLED`; with both off, crawling, the API and the UI work as in Phase 1, except that the cleaner always adds rule-based derived package fields (name, license, keywords, categories, dependencies, repository) to each package page.

```mermaid
flowchart LR
    UI[UI and API] -->|ask| QA[qa-worker]
    UI --> DB[(Postgres with pgvector)]
    CR[crawl workers] -->|new version| DB
    CR -->|embed queue| EM[embedder]
    EM --> DB
    EM -->|extract queue| EX[extractor]
    EX --> DB
    EX -->|community report jobs| DB
    QA --> DB
    QA --> M[Model server]
    EM --> M
    EX --> M
    CR --> W[target sites]
```

Crawl workers save each new page version. The embedder cuts it into chunks and embeds them, then queues the extractor, which builds the knowledge graph. The question worker reads from the same database and calls the model server to answer.

| Part | What it does |
| --- | --- |
| Chunking and index | headings, paragraphs, lists and whole table rows; a fields card first on each package page; embeddings stored in pgvector (HNSW) |
| Retrieval | keyword search and vector search, fused by reciprocal rank; one search per site for comparison questions |
| Answering | numbered sources, claims with quotes, every citation checked against the retrieved text |
| Graph | ontology, extraction with a quote as evidence, entity resolution, pruning when a page changes |
| Graph answering | a walk of up to 3 steps from the nodes the question names, facts written as sentences with their quote, then the chunks behind the quotes |
| Communities and global search | Louvain groups with a model-written report each, used for broad questions (off by default) |
| Evaluation | 30 questions in 5 categories, a judge model checked by hand, comparisons of every option |

### From URL to cited answer

```mermaid
sequenceDiagram
    autonumber
    participant W as Crawl worker
    participant S as Target site
    participant DB as Postgres (pages, chunks, graph)
    participant E as embedder (queue embed)
    participant X as extractor (queue extract)
    participant M as Model server
    participant A as API
    participant Q as qa-worker (queue qa)
    W->>S: fetch the URL (robots.txt checked, shared rate limit)
    W->>DB: clean the page and save a new version
    W-)E: rag.index_version, queued after the commit
    E->>DB: read the version, cut it into chunks
    E->>M: embed the chunks that are not in the cache
    E->>DB: save chunks and vectors
    E-)X: graph.extract_version
    X->>DB: facts from the page fields, drop facts of older versions
    X-)X: graph.extract_chunk for every chunk
    X->>M: ask for nodes and edges as JSON
    X->>DB: write only what fits the ontology, with evidence
    Note over A,Q: asking a question
    A->>DB: create the request
    A-)Q: rag.answer_request
    Q->>M: embed the question
    Q->>DB: keyword search and vector search, fused. In graph mode also a walk from the nodes the question names, and the chunks behind the facts
    Q->>M: answer from the numbered sources
    Q->>DB: check every citation, store the result
    A-->>A: wait for the result, or answer 202 and let the client poll
```

A model output is never trusted: an answer is cut down to the claims whose quote is found in the retrieved text, and a graph item is kept only if its type is in the ontology and its quote is in the chunk. Jobs retry with backoff and end in a dead-letter table instead of being lost, and model calls are cached by content, so the same passage is never paid for twice.

## 2. Chunking: choice and comparison of two settings

Profile A was chosen: it ties with profile B on every evaluation metric and sends less text to the model. Both profiles split on headings, paragraphs, lists and whole table rows, and both start each package page with a fields card (license, keywords, categories, dependencies). The index covers 1,068 stored documents (300 Homebrew, 160 crates.io, 608 F-Droid); 922 of them carry a package name and become Package nodes in the graph. The crawler's test sites are not counted.

|  | Profile A | Profile B |
| --- | --- | --- |
| Target size | about 300 tokens | about 600 tokens |
| Overlap | none | one unit (paragraph or list item) |
| Chunks in the index | 5,000 | 4,204 |
| Chunks per site (Homebrew, crates, F-Droid) | 1,188 / 618 / 3,194 | 869 / 581 / 2,754 |
| Average chunk size (tokens) | 210 | 343 |
| Largest chunk (tokens) | 1,993 | 3,872 |

Both runs used the same 30 questions, the same answer and judge model and the same retrieval settings:

| Category | Recall@5 A | Correct A | Recall@5 B | Correct B |
| --- | --- | --- | --- | --- |
| single\_fact | 100% | 100% | 100% | 100% |
| multi\_source | 50% | 17% | 50% | 17% |
| multi\_hop | 100% | 100% | 100% | 100% |
| listing | 0% | 0% | 0% | 0% |
| unanswerable | - | - | - | - |
| all | 81% | 73% | 81% | 73% |

The two profiles are tied in every category. An earlier run showed A slightly ahead (81% against 77%); it came from one stray test-site chunk that took a retrieval slot, not from chunk size, and the gap disappeared once it was removed. The failures are the same for both profiles (5 of 6 multi-source questions and both listing questions), so they come from retrieval and not from chunk size. The tie was broken by cost: A's chunks average 210 tokens against 343, so each answer sends less text to the model and its citations point to a smaller passage. `chunk_profile` stays `A`.

Limit of this comparison: 30 questions and one run per profile, so one question is worth about 3 points, and a different question set could separate the profiles.

## 3. Models, alternatives and total cost

The project used two hosted OpenAI models, and the total cost of everything run on this database, from the `model_usage` table, is 4.29 USD. The choice was cost-driven: a weak answer becomes a refusal, because the citation check removes any claim whose quote it cannot find, so a cheap model cannot invent a citation.

| Role | Model used | Price per 1M tokens | Alternative (not run) | Why this one |
| --- | --- | --- | --- | --- |
| Embeddings | `text-embedding-3-small`, 1024 dimensions | 0.02 USD in | `text-embedding-3-large`: more cost per token, larger vectors and index | cheapest model that is good enough for English package pages |
| Answers and judge | `gpt-6-luna` | 0.10 USD in, 0.01 cached, 0.50 out | a stronger chat model, or Anthropic chat through one adapter file | cheapest of the current OpenAI generation; median 1.8 s per question in RAG mode and 2.0 s in GraphRAG mode |
| Graph extraction | `gpt-6-luna` | same | the same alternatives | one model name for all chat work means one set of request options to test |

The retired small models (`gpt-5-nano`, `gpt-5-mini`, `gpt-4o-mini`, `gpt-4.1-mini`) were considered and rejected because they shut down between 11 December 2026 and 14 January 2027. Costs are kept down by capping the length of every call, putting the static instructions first in each prompt so the provider's cache can reuse them, and never paying twice for the same text: embeddings are cached by content hash and extraction by a hash of model, prompt and passage.

| Task | Calls | Cost (USD) |
| --- | --- | --- |
| extract (graph extraction) | 13,159 | 3.698 |
| answer | 962 | 0.466 |
| embed (chunks) | 4,359 | 0.043 |
| rerank | 62 | 0.029 |
| community\_report | 150 | 0.025 |
| global\_map | 35 | 0.016 |
| rewrite | 90 | 0.006 |
| embed\_node, embed\_query, lookalike | 1,054 | 0.001 |
| **Total** |  | **4.29** |

Extraction is 86% of the cost, and most of it is repeated builds, not the first one: the first build cost about 1.50 USD, a rebuild after the `LINKS_TO` change about 1.19 USD, and the rebuild after the strength score and look-alike steps 1.08 USD (3,855 calls). Each rebuild was needed because a change to the extraction prompt makes every cached passage a miss. The 150 community reports cost 0.025 USD, and one global-search question about 0.004 USD. An evaluation run costs 0.01 to 0.03 USD.

## 4. Ontology and merge-check results (Track 1)

The graph holds 2,194 nodes and 5,311 edges, and every node and edge has at least one evidence row (21,648 in total: page URL, version, chunk and the exact quote). The ontology is closed: a model may not invent a type or a relation, and anything outside it is rejected and logged.

| Node type | Nodes | Two mentions are the same node when... |
| --- | --- | --- |
| Package | 1,753 | same registry and same normalized name (case and punctuation ignored); key `registry:name` |
| Keyword | 202 | same normalized name |
| Category | 176 | same normalized name |
| License | 60 | same normalized identifier: 'MIT License' and 'MIT' are one node, and 'MIT OR Apache-2.0' becomes two |
| Registry | 3 | same site key (homebrew, crates, fdroid) |

| Edge type | Edges | From, to | Source |
| --- | --- | --- | --- |
| LICENSED\_UNDER | 1,615 | Package, License | page field or model |
| IN\_CATEGORY | 1,255 | Package, Category | page field or model |
| DEPENDS\_ON | 1,115 | Package, Package (kind: runtime, build or optional) | page field (Homebrew) or model |
| AVAILABLE\_ON | 922 | Package, Registry | the site key |
| HAS\_KEYWORD | 361 | Package, Keyword | page field or model |
| LINKS\_TO | 43 | Package, Package | the crawl's link table, not a model |

`SAME_PROJECT_AS` (the same project in two registries) is in the ontology but has no edges. Its first rule, the same normalized name in two registries, made 2 edges and both were wrong when checked by hand (`tower` the crate and `tower` the F-Droid app are different projects, and so are the formula `ares` and the app `Ares`), so they were deleted. The rule now needs the same repository, which this data does not reliably provide: the `repository` field is wrong for all crates and for some formulae.

A relation found by the model also carries a strength from 1 to 10 for how clearly the page states it. About 20% of the evidence rows carry one (4,256 of 21,648; the rest come from page fields, which are exact), and 88% of those are 10. The strength is shown next to the fact and never replaces the quote. It did not change the retrieval numbers.

### Entity resolution and its checks

A name is matched in four steps: an exact alias, the normalized key, a loose rule (letters and digits only, ignoring case and punctuation), and as a last resort a model call for Keyword, Category and License names that look alike. Packages are never merged by the model. Every merge is logged with its rule.

| Rule | Merges | Hand-checked correct |
| --- | --- | --- |
| Exact key | 19 | 19 of 19 |
| Loose rule | 14 | 13 of 14 |
| Model (look-alikes) | 2 | 2 of 2 |
| **Total** | **35** | **34 of 35** |

All 35 merges were checked, not a sample. The one wrong merge is the loose rule joining the F-Droid app `baresip+` to `baresip`; the two are separate apps (`com.tutpro.baresip.plus`), judged from the package id and not verified on the page. The model pass looked at 14 groups of look-alike names in one call (0.0003 USD) and merged `automata` into `automaton` and `Homebrew Formulae` into `Homebrew formula`; both were correct. The rule for switching a merge rule off is more than 2 wrong in a sample of 20, which the loose rule did not reach. An earlier check of the first 32 merges (before the strength rebuild) found 20 of 20 correct in a sample of 20. The model-only merge check is too small to say much about that rule.

## 5. Evaluation: RAG against GraphRAG

GraphRAG answered 96% of the 30 questions correctly against 73% for RAG, and refused the four unanswerable questions in both modes. The set has 30 questions in five categories (10 single-fact, 6 multi-source, 8 multi-hop, 2 listing, 4 unanswerable). An answer is graded correct, partial or wrong by a judge model (`gpt-6-luna`), and Recall@5 asks whether an expected source page is among the first five sources. Coverage@5 is stricter: the share of the expected pages in the first five.

| Category | Recall@5 RAG | Correct RAG | Recall@5 GraphRAG | Correct GraphRAG |
| --- | --- | --- | --- | --- |
| single\_fact (10) | 100% | 100% | 100% | 100% |
| multi\_source (6) | 50% | 17% | 67% | 83% |
| multi\_hop (8) | 100% | 100% | 100% | 100% |
| listing (2) | 0% | 0% | 100% | 100% |
| unanswerable (4) | - | refused 4 of 4 | - | refused 4 of 4 |
| all | 81% | 73% | 92% | 96% |

RAG is the baseline run (profile A, no optional steps). GraphRAG is the final run (`graph-A-seedorder`), whose Coverage@5 is 90% against 77% for RAG. RAG refused 7 answerable questions wrongly; GraphRAG refused one (`ms-02`, failure 1 in the next section). The optional RAG steps raised its score without closing the gap: the name match to 81% correct and re-ranking to 85%, at the price of about 0.014 USD per run and 4.7 s median latency instead of 1.8 s.

### Where GraphRAG helped

All of the gain is in two kinds of question. Four multi-source questions connect two registries through a license (`ms-01`, `ms-03`, `ms-04`, `ms-06`): a Homebrew formula and a crate or an F-Droid app are different pages, but the `License` node joins them, so the facts of both sides arrive together, and RAG answered all four wrongly. Two listing questions (`ls-01`, `ls-02`) are answered by one walk from a License node, which RAG could not do because a listing needs every matching page and retrieval returns only the top 10 chunks. In the first comparison, the question-by-question diff was 6 better, 0 worse and 24 the same.

### Where it did not help

Single-fact and multi-hop questions were answered correctly by both modes: the answer is in one page and RAG finds that page by its name. Only Homebrew pages give dependency edges (1,115 `DEPENDS_ON` edges, none from crates.io or F-Droid in the stored fields), so the graph adds little for dependency chains. In the first comparison GraphRAG even cost Recall@5 on multi-hop questions (75% against 100%), because unrelated packages filled the fact slots; that was fixed in the last step below.

### Latency (first comparison, mean milliseconds)

| Category | RAG | GraphRAG |
| --- | --- | --- |
| single\_fact | 1,963 | 1,996 |
| multi\_source | 1,780 | 2,254 |
| multi\_hop | 2,101 | 1,949 |
| listing | 1,913 | 3,437 |
| all (mean, median) | 1,970 and 1,781 | 2,128 and 2,046 |

GraphRAG is about 8% slower on average, and listings are the slowest (about 80% slower).

### What the later steps changed

The GraphRAG run above came after several measured changes. Each was run on the same 30 questions with the same judge.

| Change | Recall@5 | Coverage@5 | Correct | Decision |
| --- | --- | --- | --- | --- |
| First comparison | 85% | 81% | 92% | baseline |
| After the follow-up fixes and the rebuild with strength scores and model matching of look-alikes (`graph-A-strength`, `graph-A-novec`) | 85% | 79% | 96% | kept |
| Vector starting nodes, 3 seeds (`graph-A-vec`) | 77% | 71% | 96% | off by default: two single-fact questions got extra crates |
| Facts that share one quote told as one (`graph-A-merged`) | 85% | 79% | 96% | kept, no change on these questions |
| Global search for broad questions on (`graph-A-global`) | 85% | 79% | 96% | off by default, same verdicts on 30 of 30 |
| Named packages first (`graph-A-seedorder`) | 92% | 90% | 96% | kept |

Named packages first changed how the walk ranks facts: a package that only the retrieved chunks name now counts one step farther from the question than one the question names. The question "what does adios2 depend on" had 12 of its 18 nearest facts about other packages (`adapterremoval`, `advai-cli`, `aerleon`, `alot`) that share the words "Depends on". Recall@5 on multi-hop rose from 75% to 100%, and overall Coverage@5 from 79% to 90%, but the question-by-question comparison shows the same verdict for all 30 questions: the expected pages were found more often among the first five sources, and the answers were already right. With 8 multi-hop questions, 75% to 100% is a difference of two questions.

The judge was checked by hand on 10 answers from the RAG baseline and on 10 from the first GraphRAG run, spread over the categories: it agreed with the person on all 10 in each. Its one doubtful call was a re-ranking answer that gave a license overlapping the one asked for, so it is slightly generous in that case. With 30 questions one question is worth about 3 points and the answers come from a model that can change between runs, so a difference of one or two questions is within the normal spread.

## 6. Three failures examined

Three GraphRAG failures are examined below. In each the cause was found by printing what the system retrieved, and in two of them the first explanation was wrong. The RAG baseline failed on retrieval too: `ls-01`, `ms-03` and `ms-06` were refused because the search returned list pages and unrelated apps and the pages they needed were not all among the 10 retrieved chunks; `ms-06` was fixed later by the name match and by re-ranking.

### 1. ms-02: refused, still open

Asked: "Name one Homebrew formula and one Rust crate that are both licensed under plain MIT." Any valid pair would do, for example `acronym` and `bytes`. The system answered that the pages do not contain enough information.

The first explanation was a hub: the question names no package, so the only starting point would be the License node `MIT`, which has 430 links, and the 25 facts would be the first ones by id. That was wrong. The seeds printed with the same code path as the answer are the formula `rust` and the category `Rust crate`, and `MIT` is not among them. All 25 facts are either "X is in the category Rust crate" or "X depends on rust", none mentions a license, and three variants of the ordering gave the same crates in the same order. The probable cause is a rule from the retrieval fixes: when a question names a package, a node with more than 50 links is dropped, and the word "Rust" matches the formula `rust`, so `MIT` is dropped. This last step was inferred from the seeds and the rule and was not tested separately. It stays a known limit: a generic word in the question matches a package and turns off the node the question is really about.

### 2. ls-02: partial, an extraction error

Asked: "List the F-Droid apps in the crawled pages that are released under the Mozilla Public License 2.0." Expected: `com.unciv.app`, `com.bringyour.network` and `sh.fhs.ksre`. The first GraphRAG run listed all three and added a fourth, Torrent Player (`webtor.app`), "the source specifies that its engine is MPL-2.0". Retrieval was fine: the three expected apps were at ranks 1 to 3. The page says that a part of the app, its engine, is MPL-2.0, and the extraction pass turned that sentence into a `LICENSED_UNDER` edge for the whole app. A fix would take licenses from the page fields where a page has them, and let the model add a license only when the quote names the package itself. This was not built. Later runs mark the question correct, but the cause is still in the graph.

Before this, the same question was refused because the function that cuts a question into phrases only built runs of three words and the license name has four (`mozilla public license 2.0`), with the full stop of the question left on the last word. It now builds runs of four words, tries each phrase without a trailing full stop, and looks for long names as text inside the question.

### 3. ms-01 and ls-01: refused in earlier runs, fixed

Both were refused although the pages hold the answer. The first explanation for `ms-01` was that the graph splits `MIT OR Apache-2.0` into two License nodes and loses the "OR". That was not the cause: after the fix `ms-01` is answered with `adrs` and `bitflags` and the licenses are still split. The cause was the order of the facts. For `ls-01` ("licensed as Unlicense OR MIT") the walk starts from two nodes, `Unlicense` (4 links) and `MIT` (430 links). Facts were sorted by depth and then by edge id, so the 25 facts came from `MIT` first (mostly F-Droid apps, which have low ids) and the 4 facts of `Unlicense`, which hold the three crates, never arrived. A first fix that ranked edges by the number of links of their node repaired `ls-01` but moved the package that a question names behind unrelated nodes, and Recall@5 for single-fact questions fell from 100% to 70%. The fix that stayed: the edges of a node with more than 50 links come after the others at the same depth, smaller hubs first, and the facts of a hub are taken one registry at a time. Ordinary nodes keep the order of their ids.

## 7. Limits and known issues

The limits below were found by reading the data, the graph and the answers in every run. They are grouped by where they come from. Items marked fixed were repaired during the project; the others remain.

### The graph and its data

| Limit | What was seen | Status |
| --- | --- | --- |
| Dependencies only on one site | `DEPENDS_ON` edges come from Homebrew page fields; crates.io and F-Droid pages carry no dependency list, so multi-hop dependency questions work mainly for Homebrew | remains |
| Keywords and categories only on crates | Homebrew and F-Droid pages have neither field | remains |
| No link between registries | `SAME_PROJECT_AS` made 2 edges, both wrong, and was removed; the `repository` field is wrong for all crates and some formulae | remains |
| Generic and duplicate nodes | the model made generic categories (`Homebrew formula`, `F-Droid app`) and some packages twice (the title of an F-Droid page and its package id); one community of 25 nodes holds about 12 apps | remains |
| A part taken for the whole | one sentence about the engine of an app became the license of the app (`ls-02`) | remains, no fix built |
| Strength is a model's opinion | 88% of rated relations are 10, the same statement got different scores, and nothing ranks or filters by it | remains |
| One wrong merge | the loose rule joined `baresip+` to `baresip`, two separate apps; the model rule made only 2 merges, so it is barely tested | remains |
| Wrong links from names | the same-name rule for `SAME_PROJECT_AS` was wrong 2 of 2 times | fixed by removing the edges |

### Retrieval and answering

| Limit | What was seen | Status |
| --- | --- | --- |
| A generic word turns off the node the question is about | in `ms-02` the word "Rust" matches the formula `rust`, which drops the `MIT` node | remains |
| The 25-fact limit | a question that names only a very connected node (`MIT`, 430 links) sees a small part of its facts | reduced: hub facts come last and are taken one registry at a time |
| Unrelated packages crowd the facts | packages that only the retrieved chunks name ranked as high as the named one | fixed by named packages first (Recall@5 85% to 92%, same verdicts) |
| Vector starting nodes | with 3 seeds Recall@5 fell from 85% to 77% (two single-fact questions got extra crates); the case for questions that name no package was not tested | off by default |
| Listing and cross-registry questions | RAG cannot do them because retrieval returns 10 chunks; the graph can only through a shared node such as a license | remains for other shapes |

### Communities and global search

| Limit | What was seen | Status |
| --- | --- | --- |
| Reports checked on a sample | 4 of 150 reports were read against their members, licenses, dependencies and categories: every claim was true and no package was invented; one report, "Hashing", does not fit its member `either` | remains |
| Louvain, not Leiden | one level, plain Python, so no new dependency | by design |
| Global search is off by default | all 30 questions gave identical retrieved pages and verdicts with it on; only one question counts as broad and it was a false positive (`theme` inside `adwaita-icon-theme`, fixed); three broad questions were read by hand and every claim matched its report | off by default |
| Global answers look complete | 8 points are kept without counts, so a three-node group looks as important as a thirty-node group, and the F-Droid answer lists nine categories without "for example" | remains |
| Citations to a listing page | for five of eight F-Droid reports the first link was the generic package list | fixed: a page shared by more than four reports is skipped |

### The evaluation

| Limit | What was seen |
| --- | --- |
| 30 questions, one run per setting | one question is worth about 3 points, and the model can change between runs, so a difference of one or two questions is within the normal spread |
| The judge is a model | it agreed with the person on 10 of 10 answers in each hand check, but it is slightly generous when an answer gives a license that overlaps the one asked for |
| Only four unanswerable questions | one of them (`un-01`) was once answered wrongly: the model read the 30-day column of an install table as "last 7 days" |
| The last gain is in retrieval | named packages first raised Recall@5 and Coverage@5 but changed no verdict on these 30 questions |
| Small corpus | 922 package pages from three sites; the extraction cost of 3.70 USD is paid again for every page whose content or prompt changes |

### What would come next

- A second signal for the same project in two registries (repository or homepage), so `SAME_PROJECT_AS` can exist.
- Licenses from page fields first, and from the model only when the quote names the package itself, to remove the `ls-02` kind of error.
- Ranking the walk's starting nodes so a generic word cannot turn off the node a question is about (`ms-02`), measured on all 30 questions because it touches every question.
- Counts and sizes in the global search answer, and a larger question set that includes broad questions.

## 8. Use of AI

Claude (Anthropic) was used as a planning and coding assistant through both phases, in one long working chat. The general flow was the same each time:

1. **Read the brief and plan.** For each phase the assignment PDFs were given to the assistant, which turned them into a step-by-step build guide, then a commit guide and a runbook. Phase 2 was split into 41 small pull requests in three parts (RAG, evaluation, GraphRAG).
2. **Build step by step.** Each pull request was built by the student from the guide, with the assistant supplying code, tests, commands and commit messages. The student ran the tests, linting, Docker stack and paid commands, and decided what to merge.
3. **Fix from real output.** Errors, test results and logs were pasted back to the assistant, which found causes and proposed fixes, which were then applied, re-run and merged. Some assistant mistakes were found this way and corrected (for example a wrong test database setting and an unsupported claim about the seed-order change).
4. **Decide and check.** Design choices (models, chunking, ontology, what to drop for cost) were discussed with the assistant, but taken by the student. The merge checks, the judge hand check and the global-search check were done by hand, and the numbers in this report come from the database and the evaluation files, not from the assistant.
5. **Write up.** The assistant drafted this report and the project history from the guides, the results and the chat history, and the student reviewed them.

At run time the system itself uses OpenAI models for extraction, embeddings, answering and judging, as described in section 3. The crawler uses no AI-based extraction.

## Sources

All figures come from the repository (`docs/phase2/`: `chunking-comparison.md`, `model-choice.md`, `evaluation.md`, `graphrag-comparison.md`, `decisions.md`, `handbook-alignment.md`; `graph/ontology.md`; `eval/results/`) and from queries on the project database on 13 December 2026 (`model_usage`, `documents`, `chunks`, `kg_node`, `kg_edge`, `kg_evidence`, `kg_community`).
