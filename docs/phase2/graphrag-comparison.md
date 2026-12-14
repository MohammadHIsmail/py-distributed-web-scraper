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
- These Setup figures describe the graph before the strength and lookalike rebuild. After it the graph has 2,194 nodes and
  21,648 evidence rows, and 35 merges (19 by the exact key, 14 by the loose rule, 2 by the model); see
  "After Global Search".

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
one-time per page version, and answers that are 8% slower on average (listings are about 80% slower). The sections after "After the LINKS_TO edges" record later runs; the figures
in this section are those of the first comparison.

## After the LINKS_TO edges

The crawl's `links` table says which page links to which. Where both ends are package pages, that is a fact
with exact evidence (the link text on the source page), so now it turns each such pair into a `LINKS_TO` edge
with no model call (`scraper/graph/link_edges.py`). The evaluation was run again on the same 30 questions, with
the same judge and profile, under the label `graph-A-links` (files `graph-A-links.json`, `links-comparison.md`
and `links-questions.md` in `eval/results/`). The graph went from 4,825 to 4,859 edges.

### What was added

34 edges: 32 between Homebrew formulae and 2 between F-Droid apps, none from crates.io and none between two
registries. Of the 68,035 stored links only 5,412 reach a stored page; the rest point to listing pages, to other
websites or to pages that were not crawled. The Homebrew pairs are dependency pairs (`abcl` to `ant`, `armadillo`
to `arpack`, `ascii` to `asciidoctor`), sibling versions (`ansible`, `ansible@10`, `ansible@12`, `ansible@13`)
and related packages (`apache-arrow`, `apache-arrow-glib`, `arp-scan`, `arp-scan-rs`). At least the dependency
pairs behind the multi-hop questions repeat a `DEPENDS_ON` edge that the graph already had.

### Result

| Measure | graph-A | graph-A-links |
| --- | --- | --- |
| Recall@5, all answerable | 85% | 85% |
| Coverage@5, all answerable | 81% | 81% |
| Correct answers | 92% (24 of 26) | 96% (25 of 26) |
| Partial | 4% | 0% |
| Wrongly refused | 4% (`ms-02`) | 4% (`ms-02`) |
| Unanswerable refused correctly | 100% | 100% |

The edges changed nothing measurable:

- **The one better answer is not from the edges.** `ls-02` went from partial to correct. Its retrieved pages are
  the same, in the same order, and none of the new edges touches an app under the Mozilla Public License 2.0.
  The model left Torrent Player out of its answer this time. That is the normal variation of a model answer.
- **The sources are the same for 29 of 30 questions.** The six multi-hop questions that have a new edge between
  their two packages (`mh-01`, `mh-03`, `mh-04`, `mh-06`, `mh-07`, `mh-08`) keep the same ranks, so `mh-07` and
  `mh-08` still miss the top five for a reason that has nothing to do with these edges.
- **No answer cites a `LINKS_TO` edge.** The new edges have the ids 24508 to 24541; the highest edge cited in
  either run has the id 6680.
- **The edges do take room.** For `un-01` ("how many times was the abcl formula installed in the last 7 days",
  refused correctly in both runs) three F-Droid pages left the list of sources, because the new fact about
  `abcl` took one of the 25 slots the answer step receives. This is the effect to watch on a larger graph: every
  new edge type competes for the same 25 facts.

### What it means

On this data the edges add nothing: the 30 questions do not ask about links, and the links that exist repeat what
`DEPENDS_ON` already says. The step is cheap, with no extraction cost and about 0.01 to 0.03 USD for the
evaluation run, and it leaves the answers as they were. For a site where packages link to each other
more than they declare dependencies (related packages, reverse dependencies, "see also"), the edges could
connect pages that the graph has no other path between. That is an expectation, not a result: it was not tested
here, because no site in this crawl has such links.


## After the two follow-up fixes

Two fixes were made after the LINKS_TO step: the rule for `SAME_PROJECT_AS` (Fix 1) and a fair share of each
registry when a hub's neighbours are cut (Fix 2). Their evaluation run is `graph-A-spread`, compared with
`graph-A-links`.

### Fix 1: same project only when the repository matches

The rule now needs both packages to have a known repository and the two to be equal (host plus the first two path
segments, without `www` and `.git`). A name alone no longer creates a link.

- **Result:** after the graph was rebuilt from the stored pages there are 0 `SAME_PROJECT_AS` edges. The two wrong
  links found by the link check (`tower` and `ares`) did not come back.
- **Repository on the nodes:** 150 crates, 473 F-Droid apps and 299 formulae now carry a `repository`. These are
  the packages that have a page of their own; the others are dependency names and the duplicate F-Droid nodes.
- **What the data says about the field itself:** all 150 crates have the same repository,
  `https://github.com/package-url/purl-spec`, so the crates field takes the Package URL link of the page and not
  the project's repository. Homebrew is mostly right (`coder/aicommit`, `Farama-Foundation/Arcade-Learning-Environment`)
  but some formulae hold a pull-request search link on `homebrew-core`. The `fdroid:tower` and `fdroid:ares`
  nodes have no repository at all.
- **What follows:** the rule cannot create a wrong link, because a wrong value does not equal the real repository
  of a package in another registry. It also cannot create a right one for a crate, and it creates none on this
  data. The cause is `find_repository` in `scraper/crawler/common_fields.py`. It was not changed, because a
  corrected field needs the pages to be read again and the graph to be rebuilt.

### Fix 2: a fair share of each registry

The walk around a node with more than 200 neighbours kept the lowest ids, which around `MIT` meant one formula
among 199 nodes. The walk and the 25 facts now take each registry in turn.

| Measure | graph-A-links | graph-A-spread |
| --- | --- | --- |
| Recall@5, all answerable | 85% | 85% |
| Coverage@5, all answerable | 81% | 79% |
| Correct answers | 96% (25 of 26) | 96% (25 of 26) |
| Wrongly refused | 4% (`ms-02`) | 4% (`ms-02`) |
| Unanswerable refused correctly | 100% | 100% |

- **No verdict changed.** All 30 questions have the same verdict in both runs.
- **The sources changed for 9 of 30 questions.** For 8 of them the first five are the same and only the later
  pages differ (`ms-01`, `ms-02`, `ms-03` now show more crates, and `sf-08`, `sf-09`, `un-04` lose a page from the
  end of the list). For `mh-05` the first five changed and one of its two expected pages left them, which is the
  whole drop in coverage (81% to 79%). Its answer stayed correct.
- **`ms-02` did not improve.** The fix was meant for this question, and the diagnosis behind it was wrong (next
  section).

### ms-02: the question never reaches the license node

The explanation in "Three failures" above (the only starting point is `MIT`, with 430 links, and the 25 facts are
the first ones by id) is wrong. The seeds of this question, printed with the same code path the answer uses, are
the formula `rust` and the category `Rust crate`. `MIT` is not among them. The subgraph has 129 nodes and 396
edges and is not cut, and all 25 facts are either "X is in the category Rust crate" or "X depends on rust". None
mentions a license, so no ordering of license facts could have changed the answer, and three variants of it
(registry share in the walk, registry share in the facts, and a rule that preferred packages whose licenses equal
the licenses of the question) produced the same retrieved crates in the same order. The last one was not merged.

The probable cause is the rule from the retrieval fixes that drops a node with more than 50 links when the
question names a package: the word "Rust" matches the formula `rust`, which is a package, so `MIT` is dropped. That
last step was inferred from the seeds and the rule, and was not tested separately. The word is also part of the
longer phrase "Rust crate", which matched the category.

Even with `MIT` kept, the seeds would be three nodes with many links (`MIT`, `Rust crate`, `Homebrew formula`), taken
smaller first, so the category facts could use the 25 slots before `MIT`. A change to the seed rule touches every
question and was not tried. `ms-02` stays a known limit: a generic word in the question matches a package and
turns off the node that the question is really about.

### Cost

Evaluation runs cost about 0.01 to 0.03 USD each (three runs of `graph-A-spread`). The rebuild of the graph after
Fix 1 cost about 1.19 USD of extraction, read from the account balance, and not about 0 as expected. The extraction
cache is keyed by the model, the system prompt (with the ontology as the model sees it) and the passage. The prompt
files did not change after 8 December, but the ontology list inside the prompt is built from `graph/ontology.yml`,
and PR #87 added `LINKS_TO` there (three lines). This is the most likely cause; it was found by reading the code and not by a run. `LINKS_TO` was not in the set of relations hidden from the model (`CODE_ONLY` in
`scraper/graph/reply.py`), so every prompt gained a line, every cache key changed and every page was extracted again.
The same gap let the model return `LINKS_TO` edges. `LINKS_TO` was added to `CODE_ONLY` in PR #92, which changes the
prompt once anyway (strength), so that one rebuild also removes the line. No further change that needs a
rebuild was made. The full backfill after strength and lookalike cost 1.08 USD (3,855 extraction calls, 2.615 to 3.698 USD in
`model_usage`), after a trial on 15 pages that cost 0.015 USD.

Total model spend across all Phase 2 evaluation runs (embeddings, extraction, answering and judging), with fixes and tests, was 4.29 USD.

## After Global search

The strength and vector-seed steps were measured on the same 30 questions, with the same judge and profile.
The community reports and global search were checked by hand, because the 30 questions hardly exercise them.

### Strength and model matching

Each extracted relation now carries a strength from 1 to 10 for how clearly the page states it, and look-alike
names are matched by the model as a last step. The graph was rebuilt once (see "Cost" above), and the evaluation
was run again under the label `graph-A-strength`.

| Measure | graph-A-spread | graph-A-strength |
| --- | --- | --- |
| Recall@5, all answerable | 85% | 85% |
| Coverage@5, all answerable | 79% | 79% |
| Correct answers | 96% (25 of 26) | 96% (25 of 26) |
| Unanswerable refused correctly | 100% | 100% |

The strength is stored for 4,256 of 21,648 evidence rows (20%). Of those, 3,732 are 10, 251 are 9, 198 are 8,
56 are 7, 13 are 6 and 6 are 5. The low scores are mostly dependency table rows (`pkgconf | 3.0.11 | ...`),
"Uses from macOS" lines and category lines, which state a relation less clearly than a sentence does. The same
statement did not always get the same score (`Kind: Homebrew formula` got 7 and 9, `License: MIT OR Apache-2.0`
got 9 and 10), so the number is a weak hint. The score is only added to the fact text ("The model rated how
clearly the page states this N/10"); nothing ranks or filters by it. That is why Recall@5 and Coverage@5 did not
change although the answer text differs from the earlier run. The other 80% of the evidence rows have no strength.

Model matching made 2 merges out of 14 look-alike groups in one call (0.0003 USD): `automata` into `automaton`
and `Homebrew Formulae` into `Homebrew formula`. Every merge made by each rule was checked by hand (the sheets are
kept in `data/` and are not committed):

| Rule | Merges | Correct | Wrong |
| --- | --- | --- | --- |
| exact key | 19 | 19 | 0 |
| loose | 14 | 13 | 1 |
| model | 2 | 2 | 0 |

The one wrong merge is the loose rule joining the F-Droid app `baresip+` to `baresip`. `baresip+`
(`com.tutpro.baresip.plus`) is a separate app built on baresip; this was judged from the package id and was not
checked on the page. Only 2 merges were made by the model, so that rule is barely tested. The rule for switching
a merge rule off is more than 2 wrong in a sample of 20.

### Vector seeds

Node cards are embedded (2,191 of 2,194 nodes) and the question can use the closest nodes as extra
starting points for the graph walk (`GRAPH_VECTOR_SEEDS`). It was measured on the same 30 questions
with the same graph, once with the setting at 0 and once at 3.

| Run | Recall@5 | Coverage@5 | Correct | Refused correctly |
| --- | --- | --- | --- | --- |
| `graph-A-novec` (0 seeds) | 85% | 79% | 96% | 100% |
| `graph-A-vec` (3 seeds) | 77% | 71% | 96% | 100% |

`graph-A-novec` matches the earlier `graph-A-strength` run exactly, so the graph itself did not change
between runs. Only one category moved: single_fact fell from 100% to 80% on both Recall@5 and
Coverage@5. The other categories, the number of correct answers and the refusals of unanswerable
questions are identical in the two runs.

The cause is name similarity. For two questions about the `clap_derive` crate (`sf-06` and `sf-07`), the
vector search added look-alike crates (`serde_derive`, `clap_builder`), and they pushed the
`clap_derive` page out of the top five. Both answers stayed correct, because the graph facts already
held the answer, so the loss is in which pages are listed, not in what the answer says. Other
questions showed smaller versions of the same effect: extra formulas with similar names
(`abnfgen`, `afflib`, `argp-standalone`) took slots in several top-five lists without dropping any
expected page.

Decision: vector seeds are off by default (`GRAPH_VECTOR_SEEDS=0`) because they scored lower. The
code, the embeddings and the index stay in place, so the setting can be turned back on.

What this does not show: the main reason to keep vector seeds is to help questions that do not
name a package, and the evaluation questions all name one, so that case was not tested. The result
holds for questions that name their package, and no more than that. The sample is also small: the
drop is two questions out of ten.

A note on the judge: correctness is graded by a model, and it can be generous. In `ms-03` the
question asks for licenses written "Apache-2.0 OR MIT, in that order". The `graph-A-novec` answer
says the crate `bitflags` has that license, although the same run lists it as "MIT OR Apache-2.0"
for `ms-01`, and the judge still marked it correct. The 96% is therefore an upper estimate. Treat
the retrieval numbers, which are counted from the pages listed, as the more reliable comparison.

### Community reports

The graph was split into communities and each got a model-written report: a title, a summary and findings.
150 reports were written for 0.0249 USD (150 calls in `model_usage`, under the 0.11 USD limit). The largest
group has 31 nodes. 4 of the 12 largest reports (1, 3, 7 and 8, chosen to be different kinds of
group) were checked against their members. Every package a report names is in its group, and every license, dependency,
category and keyword it states matches the graph. None of the 4 contains a false claim.

Three limits showed up, none of them a wrong statement. Report 3 (AGPL-licensed packages) is counted as 25
nodes but holds about 12 apps, because many apps exist twice, once under the page title and once under the
package id (`Tichu Counter` and `ch.tichu.counter`). Its content is only the links of the license node. The
title of report 8 (asynchronous logging and tracing) covers the tokio crates `tokio-macros` and `tokio-util`
only through the Asynchronous category; they have nothing to do with logging. The title of report 7 names
hashing, which does not apply to `either` (it is a data-structure crate). The sample is 4 of 150 reports, so
it shows that the reports are not invented, not that all 150 are right. The check sheets are in `data/` and are
not committed.

### Global search

A broad question (picked by a word list, with no model call) sends the community reports to the model in batches,
keeps the 8 best points and answers from them first. It is off by default (`GLOBAL_SEARCH_ENABLED=false`).

The gate was the evaluation with the flag on (`graph-A-global`): Recall@5 85%, Coverage@5 79% and correct 96%, the
same as `graph-A-novec`. The retrieved pages and the verdicts are identical for 30 of 30 questions, and all four
unanswerable questions are still refused (100%). This shows that the flag does not break the 30 questions. It
does not show that global search is good, because only one of the 30 questions counts as broad, and that one is a
false positive: `mh-06` names the package `adwaita-icon-theme` and the word list contains `theme`. Its result did
not change.

The real check was by hand. Three broad questions and one control were asked with the flag on and off (a scratch
script in `data/`, not committed):

| Question | Flag off | Flag on |
| --- | --- | --- |
| Main kinds of Rust crates | 4 example crates from arbitrary chunks (`heck`, `cc`, `tinyvec`, `rustls`) | 7 kinds, each cited to a community report |
| Types of apps on F-Droid | 2 categories (Reading, News) | 9 categories (Action Game, Alarm Clock, Board Game, Camera, Cloud Storage, Development, Diet, Download, Reading) |
| Overview of the licenses | 3 arbitrary examples (Apache-2.0, AGPL-3.0-only, MIT) | Apache-2.0 and MIT on the crates, BSD, GPL, LGPL and MIT on Homebrew, Zlib, one LLVM exception, AGPL-3.0-only and GPL-3.0-or-later on F-Droid |
| Control: license of `foldhash` | Zlib, local scope | Zlib, local scope |

Every claim in the three global answers matches the text of the report point it cites, and none is invented. The
global answers are much broader than the local ones. The control question stayed local in both runs with the same
answer. Three weaknesses showed up, none of them a false statement:

- **Small groups look as important as large ones.** "It includes cryptography crates" rests on a 4-node group
  about one crate (`ring`), and "API-binding and network-programming crates" on one crate (`socket2`). The answer
  gives no counts, so these sit beside the 17-node hashing group as if they were equally main.
- **The answer looks complete when it is not.** The map step keeps 8 points. The F-Droid answer lists nine
  categories without "for example", although there are many more. The license overview leaves out the largest
  license group in the data (24 packages under AGPL-3.0-or-later) and names only AGPL-3.0-only and
  GPL-3.0-or-later from two apps.
- **Some citations do not show the claim.** For five of the eight F-Droid reports the first link is the generic
  listing page `https://f-droid.org/en/packages/`, so a reader who follows [4] for "Camera" lands on the list of
  all packages and not on a camera app.

The cost of one global question was not measured in this check; the estimate is about 0.004 USD. The flag stays
off by default. The case for it rests on three questions read by hand.

### Facts that share one quote

A page field such as `Depends on: a, b, c` is the evidence of one edge per name, so `adios2` with 21 dependencies
used to spend 21 of the 25 fact places on one quote. Edges with the same relation, the same source node, the same
kind, the same page, the same quote and the same strength are now told as one fact, at most 30 relations in
one. Each relation stays its own sentence, so a claim can still quote one of them. In the Ask page the
`adios2` question shows all 21 dependencies as one fact (`[5]`), which takes one place of the limit.

The evaluation on `main` after this change (`graph-A-merged`) gave Recall@5 85%, Coverage@5 79% and correct 96%,
the same as `graph-A-novec` in every category. The merge changes how many facts fit in the context, not what the
30 questions retrieve, so it had no effect on these numbers.

### Fixes after the global search check

The two faults found by hand are fixed. The word list for broad questions no longer matches a word inside a
package name, so the `mh-06` question about `adwaita-icon-theme` stays local. A report now cites the first of its
pages that fewer than five reports share, so the generic F-Droid listing is skipped; a report whose pages are all
listings keeps its first. Both are covered by unit tests. They change neither a retrieval number nor the cost,
and global search stays off by default.

### Seeds the question names come first

The question "what does adios2 depend on" showed a weakness in the order of the facts. The walk starts from the
packages the question names and also from the packages the retrieved chunks are about. All starting nodes were at
depth 0, so their facts ranked equally and ties went to the lowest edge id. The keyword search had returned
chunks of `adapterremoval`, `advai-cli`, `aerleon` and `alot` (they contain "Depends on:"), so 12 of the 18
nearest facts were about those packages and 6 about `adios2`. The answer was right, but the other facts took
places of the 25. A walk from a starting package that the question does not name now begins one step farther
away (`push_back` in `scraper/graph/facts.py`), so the named package comes first. A question that names no
package is not changed, because then all starting nodes come from chunks.

| Category | Recall@5 before | Recall@5 after | Correct before | Correct after |
| --- | --- | --- | --- | --- |
| single_fact | 100% | 100% | 100% | 100% |
| multi_source | 67% | 67% | 83% | 83% |
| multi_hop | 75% | 100% | 100% | 100% |
| listing | 100% | 100% | 100% | 100% |
| all | 85% | 92% | 96% | 96% |

"Before" is `graph-A-novec`, "after" is `graph-A-seedorder`. Coverage@5 went from 79% to 90%, and the four
unanswerable questions are still refused. The question by question comparison (`diff`) shows 30 questions with the
same verdict, none better and none worse. So the gain is in retrieval: an expected page is more often among the
first five sources, and the answers did not change on these 30 questions. Recall@5 counts an expected URL in the
first five sources, and the facts and chunks are both sources, so a better order of facts can raise it without
changing what the model answers.

The run `graph-A-merged` (merged facts, the global search fixes, the old seed order) is identical to `graph-A-novec`, so
the whole gain comes from the seed order. The 8 multi-hop questions make the change from 75% to 100% a
difference of two questions, so it is a gain worth keeping and not a proof.

### What is left, updated

- `ms-02`: seed selection (see above), not the hub's walk or facts.
- `ls-02`: one wrong LICENSED_UNDER edge from a sentence about a part of the app.
- Three multi-hop questions have a right answer but a page outside the first five sources; `mh-05` joined them
  for one expected page after Fix 2.
- `SAME_PROJECT_AS` is safe but creates no link on this data, because the `repository` field is wrong for all
  crates and for some formulae (`find_repository`).
- The generic categories (`Homebrew formula`, `F-Droid app`) and the duplicate F-Droid nodes remain limits of the
  extraction.
- Vector seeds are off because they lowered Recall@5 for two single-fact questions. The case for them
  (questions that name no package) was not tested.
- The judge is a model and can be generous, and the sample is 30 questions, so one question is worth about
  3 points.
- The loose rule merged `baresip+` into `baresip`, which are different apps.
- Global search lists its 8 best report points without counts or sizes, so a group of three nodes looks as
  important as a group of thirty, and a partial list can read as complete.
- Fixed in global search fixes: the generic F-Droid listing as the first link of a report, and `theme` matched inside a
  package name. Not yet checked in the Ask page with the flag on.
- Two quotes for one edge (the same `sphinx-doc` edge of `adapterremoval` from a table row and from the
  `Depends on` line) are still two facts, because the merge needs the same quote.
- The seed order measures better retrieval and no change in the verdicts of the 30 questions. Questions that name
  no package, or that name two, were not looked at separately.
