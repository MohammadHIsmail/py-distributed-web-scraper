# Ontology

The graph holds software packages and how they relate. Only the types below exist. A model may not invent a
type or a relation: anything outside this list is rejected and logged (`kg_rejected`).

## Node types

| Type | Properties | Identity: two mentions are the same node when... |
| --- | --- | --- |
| Package | version, description, homepage | same registry and same normalized name (case, punctuation and a trailing 'formula', 'crate' or 'app' ignored). Key: `registry:name`. |
| License | none | same normalized identifier. 'MIT License', 'MIT' and 'the MIT licence' are one node; 'GPLv3' and 'GPL-3.0' are one node. A value like 'MIT OR Apache-2.0' becomes two License nodes. |
| Keyword | none | same normalized name |
| Category | none | same normalized name |
| Registry | none | same site key (homebrew, crates, fdroid) |

## Edge types

| Edge | From | To | Properties |
| --- | --- | --- | --- |
| LICENSED_UNDER | Package | License | none |
| DEPENDS_ON | Package | Package | kind: runtime, build or optional (optional property) |
| HAS_KEYWORD | Package | Keyword | none |
| IN_CATEGORY | Package | Category | none |
| AVAILABLE_ON | Package | Registry | none |
| SAME_PROJECT_AS | Package | Package | none (links the same project in two registries) |
| LINKS_TO | Package | Package | none (the source page links to the target page; made from the crawl's link table, not by the model) |

## Identity and merging rules (entity resolution)

1. Exact alias: the name was seen before as an alias of an existing node of that type.
2. Normalized key: the normalized name equals the key of an existing node.
3. Loose rule: letters and digits only, ignoring case and punctuation (and a plural 's' for Keyword, Category and License; never for Package, because `node` and `nodes` are different projects). Every merge by rule 2 or 3 is written to `kg_merge_log` and the surface form is kept as an alias.
4. Model decision (last resort, `python -m scraper.graph.lookalikes`): Keyword, Category and License names that the rules kept apart but that look alike are sent to a model in batches, with how many packages use each name and a few of them. It may merge only entries of one group that was sent, and it is told to keep apart different versions of a license and a topic from a narrower one. Packages are never merged this way. These merges are logged with the rule `llm` and the model's reason.

## Evidence

Every node and edge has at least one evidence row: document, version, chunk, URL and the exact quote (span). An item with no evidence is deleted.

A relation found by the model also carries a **strength** from 1 to 10 on its evidence row: 10 = the passage states it directly and plainly, 5 = it can be read from the passage but is not stated outright, 1 = the two are only loosely connected. The model rates it, so it can be wrong; the answer shows it next to the fact and never replaces the quote. A relation made from a page's own fields has no strength: it is exact.

## What the data supports

Counted on the current version of every active page (`python -m scraper.graph.audit`). Test sites (local_test, smoke) have no package pages and are left out.

| Site | Package pages | Name | License | Dependencies | Keywords | Categories |
| --- | --- | --- | --- | --- | --- | --- |
| homebrew | 300 | 299 | 300 | 256 | 0 | 0 |
| crates | 151 | 150 | 151 | 0 | 108 | 122 |
| fdroid | 481 | 473 | 481 | 0 | 0 | 0 |

What each edge type can rely on:

- **LICENSED_UNDER** is available on every package page of all three sites. Raw values come in three styles: SPDX ids with AND/OR/WITH expressions (Homebrew, crates), spelled-out names such as 'GNU General Public License v3.0 or later' (F-Droid), and a few non-licenses the scrapers picked up by mistake. The normalization rules map all of them to SPDX-style ids, one edge per license.
- **DEPENDS_ON** is stored as a field only for Homebrew (256 of 299 formulae). crates.io pages carry no dependency list in the stored fields, and F-Droid apps have none. The edge type stays in the ontology, because the language-model pass can find dependencies in page text, but expect it to be sparse outside Homebrew, and multi-hop dependency questions to work mainly for Homebrew.
- **HAS_KEYWORD** and **IN_CATEGORY** exist only for crates (108 and 122 pages). Homebrew and F-Droid pages have neither field. The crates `tags` field is keywords and categories merged, so it is not used.
- **AVAILABLE_ON** comes from the site key, so it holds for every page.
- **SAME_PROJECT_AS** depends on the same project name and repository appearing on more than one registry. It is derived after resolution, not read from a field.
- Only pages with a `name` become Package nodes. Nine pages carry a license but no name, and their 'license' is not a license ('Issue Tracker', 'Website' on F-Droid; a description sentence on Homebrew). They are ignored, not turned into License nodes.

Consequence for the evaluation: listing and license questions can be answered from the graph on all sites, dependency questions mainly on Homebrew.