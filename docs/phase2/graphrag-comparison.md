# GraphRAG compared with RAG

## Setup

- Data: three sites (Homebrew, crates.io, F-Droid). 922 package pages carry a name: 299 Homebrew formulae,
  473 F-Droid apps and 150 crates. Chunk profile A. Answer model `gpt-6-luna`, extraction model `gpt-6-luna`,
  judge model `gpt-6-luna`. Same 30 questions, same judge and same profile for every run.
- Graph: 2,157 nodes (1,721 Package, 203 Keyword, 176 Category, 54 License, 3 Registry) and 4,825 edges
  (1,579 LICENSED_UNDER, 1,055 DEPENDS_ON, 922 AVAILABLE_ON, 907 IN_CATEGORY, 362 HAS_KEYWORD). Edges without
  evidence: 0. Packages with no edge at all: 0.
- Extraction: 922 pages by field (free), 5,345 model calls over the chunks of those pages, 450 items rejected
  (447 "span is not in the chunk", 3 "invalid node: Field required"). Cost of extraction 1.50 USD of a total
  of 1.76 USD (embedding is separate and cost 0.04 USD). The extraction figure includes calls that were
  wasted before two fixes: the Homebrew listing page and the test-site pages were first sent to the model too.
  Pages skipped as not package pages: 810 (1,732 current versions were queued, 922 are package pages).
- Entity resolution: 32 merges (18 by the exact key rule, 14 by the loose rule). Hand check of 20 merges: 20/20
  correct (no short Keyword or Category merges were found). One note from the check: `Youtube` and `YouTube`
  are one node, which is right.
- Links between registries: the rule "the same normalized name in two registries" made 2 SAME_PROJECT_AS edges.
  Hand check of both (`docs/phase2/link-check.csv`): 0 of 2 correct. `tower` the Rust crate and `tower` the
  F-Droid app are different projects, and so are the Homebrew formula `ares` and the F-Droid app `Ares`. Both
  edges were deleted from the graph, which is why the edge count above has no SAME_PROJECT_AS. A name alone is
  not enough to say two packages are the same project (see "What is left").

## Results by category

| Category | Recall@5 RAG | Correct RAG | Partial RAG | Recall@5 graph | Correct graph | Partial graph |
| --- | --- | --- | --- | --- | --- | --- |
| single_fact | 100% | 100% | 0% | 100% | 100% | 0% |
| multi_source | 50% | 17% | 0% | 67% | 83% | 0% |
| multi_hop | 100% | 100% | 0% | 75% | 100% | 0% |
| listing | 0% | 0% | 0% | 100% | 50% | 50% |
| unanswerable | - | - | - | - | - | - |
| all | 81% | 73% | 0% | 85% | 92% | 4% |

Correct answers out of the 26 answerable questions: RAG 19, graph 24 (plus 1 partial). Wrongly refused: RAG 7,
graph 1. The four unanswerable questions were refused correctly in both modes (100%). One of them (`un-01`) was
answered wrongly by the graph in one earlier run: the model read the 30-day column of an install table as
"last 7 days". It refused in the run above. Coverage@5 is 77% for RAG and 81% for the graph.

The graph column is the run after five retrieval fixes (see `docs/phase2/recall-at-5.md`). Before them the
graph's Recall@5 was 54%.

## What changed question by question

Better: 6. Worse: 0. Same: 24 (2 = correct or properly refused, 1 = partial, 0 = wrong or wrongly refused).

| id | category | question | RAG | graph |
| --- | --- | --- | --- | --- |
| ls-01 | listing | List the crates in the crawled pages that are licensed as Unlicense OR MIT. | 0 | 2 |
| ls-02 | listing | List the F-Droid apps in the crawled pages that are released under the Mozilla Public License 2.0. | 0 | 1 |
| ms-01 | multi_source | Name one Homebrew formula and one Rust crate that are both licensed as MIT OR Apache-2.0. | 0 | 2 |
| ms-03 | multi_source | Name one Homebrew formula and one Rust crate that are both licensed as Apache-2.0 OR MIT, in that order. | 0 | 2 |
| ms-04 | multi_source | Do the Homebrew formula act and the crate darling use the same license? | 0 | 2 |
| ms-06 | multi_source | Do the Homebrew formula abseil and the F-Droid app app.knotwork.android use the same license? | 0 | 2 |

Hand check of the judge on 10 answers of this run (`eval/results/graph-A.handcheck.csv`): the judge and the
person agree on 10 of 10. For `ms-03` the cited evidence reads "License: Apache-2.0 OR MIT" on the page of the
formula `argc` and "Apache-2.0 OR MIT" on the page of the crate `indexmap`, so "correct" is right. For `ls-02`
both say partial.

## Where GraphRAG helped

- Questions that connect two registries through a license (`ms-01`, `ms-03`, `ms-04`, `ms-06`). A Homebrew
  formula and a crate or an F-Droid app are different pages, but the License node joins them, so the facts of
  both sides arrive together. RAG answered all four wrongly.
- Listings by license (`ls-01`, `ls-02`). The three crates share one License node, so one walk from it returns
  all three. RAG found none of them. `ls-02` is only partial (see failure 2).

## Where it did not

- Single-fact questions (10 of 10 correct in both modes) and multi-hop questions (8 of 8 in both). The answer
  is in one page, and RAG finds that page by its name. The graph adds nothing for one fact.
- Multi-hop did not improve. Only Homebrew pages give dependency edges (1,055 DEPENDS_ON edges, none from
  crates.io and F-Droid), and RAG already finds the page of the dependency by name. The graph also costs
  Recall@5 on these (75% against 100%): for `mh-07` and `mh-08` neither page is among the first five, and for
  `mh-01` the page of `abcl` is but not the page of `ant`. The first facts in those lists are an alphabetical
  run of unrelated Homebrew formulae (`abyss`, `alpscore`, `apache-arrow`, ... for `mh-07`). The node they come from could not be pinpointed. All three answers were correct, because the right facts were later in the material.
- Speed: the graph is about 8% slower on average, and listings are the slowest (see below).

## Three failures

### 1. ms-02 (still refused)

Asked: "Name one Homebrew formula and one Rust crate that are both licensed under plain MIT." Expected: any valid
pair, for example `acronym` and `bytes`. The system answered that the pages do not contain enough information.
Sources: 27 pages. The first ones are a formula (`anubis`), the F-Droid listing page `packages` and two F-Droid
apps (`dev.tn3w.shelf`, `dev.cremin.mergejo`), then a few crates and formulae (`thiserror-impl`, `futures-sink`,
`ab-av1`), but not `acronym` or `bytes`. Evidence: the question names no package, so the only starting point is the License node
`MIT`, which has 430 links. The answer step receives 25 facts, so about 6% of the node's links, taken in the order
of their ids, and they are from all three registries. The answer needs one formula and one crate that are both
among them, and here the chosen facts did not give a usable pair. Cause: a hub node and a fixed number of facts,
not a wrong or missing edge. What would fix it: for a question that names two registries, take a few facts from
each registry, not the first 25 overall. This was not build.

### 2. ls-02 (partial)

Asked: "List the F-Droid apps in the crawled pages that are released under the Mozilla Public License 2.0."
Expected: `com.unciv.app`, `com.bringyour.network` and `sh.fhs.ksre`. The system listed all three and added a
fourth, Torrent Player (`webtor.app`), "listed as MPL-2.0; the source specifies that its engine is MPL-2.0".
Evidence: the page says that the engine of the app is MPL-2.0, and the model pass turned that into an edge
`webtor.app` LICENSED_UNDER `MPL-2.0`. Retrieval is fine here:
the three expected apps are at ranks 1 to 3 and the answer cites them. Cause: an extraction error. A sentence
about a part of the app became the license of the whole app. What would fix it: take licenses from the fields of
the page only where a page has them, and let the model pass add a license only when the quote names the
package itself. What did fix the earlier version of this question: before the fixes the system refused,
because the function that cuts a question into phrases only built runs of three words, and the license name has
four (`mozilla public license 2.0`), with the full stop of the question left on the last word. It now builds runs
of four words, tries each phrase without a trailing full stop, and also looks for long names as text inside the
question.

### 3. ms-01 and ls-01 (refused in earlier runs, fixed)

In earlier graph runs both were refused although the pages hold the answer. The first explanation for `ms-01` was
that the graph splits `MIT OR Apache-2.0` into two License nodes and the fact sentence loses the "OR". That was
not the cause: after the last fix `ms-01` is answered with `adrs` and `bitflags` and the licenses are still split.
The cause was the order of the facts. For `ls-01` ("licensed as Unlicense OR MIT") the question starts walks from
two nodes: `Unlicense` (4 links) and `MIT` (430 links). Facts were sorted by depth and then by edge id, so the 25
facts were taken from `MIT` first (mostly F-Droid apps, which have low ids) and the 4 facts of `Unlicense`, which
hold the three crates, never arrived. A first try that ranked edges by the number of links of their node fixed
`ls-01` but moved the package that a question names behind unrelated nodes, and Recall@5 for single-fact
questions fell from 100% to 70%. The fix that stayed: the edges of a node with more than 50 links come after the
others at the same depth (smaller hubs first), and ordinary nodes keep the order of their ids
(`scraper/graph/facts.py`, with two tests).

## Cost and speed

Latency per question, in milliseconds (mean):

| Category | RAG | Graph |
| --- | --- | --- |
| single_fact | 1,963 | 1,996 |
| multi_source | 1,780 | 2,254 |
| multi_hop | 2,101 | 1,949 |
| listing | 1,913 | 3,437 |
| unanswerable | 2,039 | 1,972 |
| all (mean / median) | 1,970 / 1,781 | 2,128 / 2,046 |

Cost of the whole project so far, from `model_usage`: extraction 1.50 USD (5,345 calls, 2.98M input and 2.41M
output tokens), answers 0.18 USD, embeddings 0.04 USD, re-ranking 0.03 USD, rewriting 0.006 USD, total 1.76 USD.
The extraction was a one-time cost, about 0.0016 USD for each of the 922 package pages, and it is paid again only
when a page changes. The judge for one run costs 0.0009 USD.

## What is left

- `ms-02`: a question that names only a hub (`MIT`) gets the first 25 of its 430 facts. Needs facts spread over
  registries.
- `ls-02`: one wrong LICENSED_UNDER edge from a sentence about a part of the app.
- Three multi-hop questions have a right answer but a page outside the first five sources.
- The rule for SAME_PROJECT_AS (same name in two registries) was wrong in 2 of 2 cases and the edges were
  removed. A fix needs a second signal, for example the same repository or homepage URL.
- The model made generic categories (`Homebrew formula`, `F-Droid app`) and a few package nodes twice (the
  title of an F-Droid page and its package id). Both are limits of the extraction.

## Conclusion

GraphRAG answered more of the 30 questions correctly than RAG (24 against 19 of 26 answerable, 92% against 73%),
and none worse. Its Recall@5 is 85% against 81%. All of the gain is in two kinds of question: those that link
two registries through a shared license, and listings by license. Single-fact and multi-hop questions did not
improve, because RAG already answers them from one page, and in this data only Homebrew has dependency edges.
The weak points are a question that names only a very connected node (`ms-02`), one wrong edge from the
extraction (`ls-02`), and the rule for links between registries. With 30 questions, one question is worth
about 3 points, and answers come from a model that can change between runs, so a difference of one or two
questions is within the normal spread. The cost is 1.50 USD of extraction for a small corpus, which is
one-time per page version, and answers that are 8% slower on average (listings are about 80% slower).
