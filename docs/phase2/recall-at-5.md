# Recall@5: RAG compared with GraphRAG

Profile A, 30 questions (26 answerable, 4 unanswerable). All runs use the same questions, the same answer model
and the same judge model. Files are in `eval/results/`: `rag-A.json`, `graph-A-hubs.json` (graph before any
fix) and `graph-A.json` (graph after the fixes).

## Result

| Measure | RAG | Graph, hub seeds | Graph, final |
| --- | --- | --- | --- |
| Recall@5, all answerable | 81% | 54% | 85% |
| Coverage@5, all answerable | 77% | 46% | 81% |
| Correct answers | 73% (19 of 26) | 77% (20 of 26, plus 1 partial) | 92% (24 of 26, plus 1 partial) |
| Wrongly refused | 27% (7) | 19% (5) | 4% (1) |
| Correctly refused (unanswerable) | 100% | 100% | 100% |

By category (Recall@5 / correct):

| Category | RAG | Graph, hub seeds | Graph, final |
| --- | --- | --- | --- |
| single_fact (10) | 100% / 100% | 60% / 100% | 100% / 100% |
| multi_source (6) | 50% / 17% | 33% / 33% | 67% / 83% |
| multi_hop (8) | 100% / 100% | 75% / 100% | 75% / 100% |
| listing (2) | 0% / 0% | 0% / 0% (1 partial) | 100% / 50% (1 partial) |

The final graph run has a Recall@5 4 points above RAG (85% against 81%) and answers 5 more questions correctly
(24 against 19). It is better on six questions and worse on none (`ls-01`, `ls-02`, `ms-01`, `ms-03`, `ms-04`,
`ms-06`).

## Why Recall@5 first dropped to 54%

In graph mode the answer step receives the graph facts first and the retrieved chunks after them. Recall@5
looks at the first five URLs behind that material. When the walk through the graph starts from a node that is
linked to hundreds of pages, the facts of those pages come first and push the right page out of the top five.
Two kinds of node did this:

1. **A Registry node.** A question that contains the word "Homebrew" matched the Registry node `homebrew`,
   which is linked to all 299 Homebrew pages. The walk returned pages in id order (`a52dec`, `aalib`, `aamath`, ...).
2. **A Category node that the model invented.** The model pass created the categories `Homebrew formula`
   (129 edges) and `F-Droid app` (288 edges). A question that contains "Homebrew formula" matched the first one
   and started a walk from it in the same way.

Example, question `sf-02` ("Under which license is the Homebrew formula for acl2 distributed?"). Rank of the
page of `acl2` among the retrieved URLs: 1 with RAG, 17 with hub seeds, 3 after the fixes. The answer was
correct in all three runs, because the fact was in the material. Only the position in the list was wrong,
which is why the answer scores stayed up while Recall@5 fell.

## The five fixes

In `scraper/graph/retrieval.py` (where a walk starts):

1. Registry nodes are never starting points of a walk. They are still reached through the AVAILABLE_ON edges
   of the packages a question names.
2. When a question names a package, any other node it mentions that has more than 50 links (the same hub limit
   the walk uses) is not a starting point either. Without a named package, hubs stay as starting points,
   so questions such as "list the crates licensed as MIT" still start from the License node.
3. Names of up to four words are looked for in the question (it was three), and every phrase is also tried
   without a trailing full stop. `Mozilla Public License 2.0.` was cut as `public license 2.0.` and never found.
4. A name or alias of 20 characters or more is also looked for as text inside the question, because the long
   license names (`GNU General Public License v3.0 or later`, `Creative Commons Zero v1.0 Universal`) have more
   words than any phrase.

In `scraper/graph/facts.py` (which facts are shown first):

5. At the same depth, the edges of a node with more than 50 links come after the edges of ordinary nodes, and
   among hubs the smaller one comes first. Ordinary nodes keep the order of their ids.

All of them have tests (`tests/integration/test_graph_traverse.py` and `tests/graph/test_facts.py`).

## The runs, in order

| Run | Recall@5 | Coverage@5 | Correct | Partial | Refused wrongly |
| --- | --- | --- | --- | --- | --- |
| Hub seeds (no fix) | 54% | 46% | 77% | 4% | 19% |
| Fixes 1 and 2 | 77% | 71% | 88% | 0% | 12% |
| Fixes 1 to 4 | 77% | 71% | 81% | 4% | 15% |
| Fixes 1 to 4, facts of rare nodes first (not kept) | 73% | 62% | 92% | 4% | 4% |
| Fixes 1 to 5 (final) | 85% | 81% | 92% | 4% | 4% |

Fixes 1 to 4 made `ls-01` worse (it was refused) because of the order of the facts: the question names
`Unlicense` (4 links) and `MIT` (430 links), and the first 25 facts were taken from `MIT`. The fourth row is a
first attempt at this: rank the edges by the number of links of their node, smallest first. It fixed `ls-01`, but
it moved the package that a question names behind other nodes, and single-fact Recall@5 fell from 100% to 70%
(`sf-06`: rank 4 became rank 8). Only the edges of real hubs are moved back in fix 5, and that kept both.

## Questions whose rank changed

| Question | RAG | Hub seeds | Final |
| --- | --- | --- | --- |
| sf-02 acl2 | 1 | 17 | 3 |
| sf-03 | 1 | 9 | 3 |
| sf-08 | 2 | 27 | 1 |
| sf-09 | 2 | 27 | 1 |
| sf-10 | 1 | 3 | 1 |
| ms-06 | 1 | 26 | 1 and 2 |
| ls-01 | none | 17 | 1 to 3 |

## What is left

- **Three multi-hop questions miss a page in the top five** (`mh-07` and `mh-08` have neither page there,
  `mh-01` misses the page of `ant`), while RAG has them at rank 1 to 4. The first facts in these lists are an
  alphabetical run of Homebrew formulae that have nothing to do with the question. All three answers were correct.
- **One question is still refused wrongly** (`ms-02`, "one Homebrew formula and one Rust crate under plain MIT").
  RAG refuses it too. The only starting point is the `MIT` node with 430 links, and the answer step gets 25 facts.
- **The set is small.** With 30 questions, one question is about 3 points, so a difference of one or two
  questions between runs is within the normal spread. The answers are produced by a model and can change from
  run to run. Example: `un-01` (an unanswerable question about the number of installs in 7 days) was
  answered wrongly in one of the graph runs. The model read the 30-day column of the Homebrew install table as
  "last 7 days", even though the chunk contains the headers `30 days | 90 days | 365 days`. In the other runs
  it refused, as it should.
- **Recall@5 compares positions in the source list.** In graph mode that list starts with facts, so it is
  not exactly the same measure as for RAG.
- **Generic categories.** `Homebrew formula` and `F-Droid app` are labels the model made up for every page of a
  site. They carry no information and cause the hub effect described above. The fixes stop them from steering
  retrieval, but they are still in the graph.

## Hand check of the judge (final graph run)

Ten answers from `graph-A.json` were judged by hand (`eval/results/graph-A.handcheck.csv`). The person and the
judge model agreed on 10 of 10: nine correct and one partial (`ls-02`, which adds Torrent Player to the three
expected apps). In an earlier run the check found one disagreement (`ms-03`, where the answer named `addlicense`,
which is licensed under Apache-2.0 alone); in the final run that answer names `argc` and `indexmap`, and the
evidence on both pages reads "Apache-2.0 OR MIT".
