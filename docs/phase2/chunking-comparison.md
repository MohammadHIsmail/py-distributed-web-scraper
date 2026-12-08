# Chunking comparison (profile A vs profile B)

## Settings
| | Profile A | Profile B |
| --- | --- | --- |
| Target size | about 300 tokens | about 600 tokens |
| Overlap | none | one unit (paragraph or list item) |
| Chunks in the index | 5000 | 4204 |
| Average chunk size (tokens) | 210 | 343 |
| Average chunk size (tokens) without the fields card | 251 | 440 |
| Largest chunk (tokens) | 1,993 | 3,872 |

Both profiles split on headings, paragraphs, lists and whole table rows, and both start each package page with the fields card. The same 30 questions, the same answer and judge model, and the same retrieval settings were used for both runs.

## Results
| Category | Recall@5 A | Correct A | Partial A | Recall@5 B | Correct B | Partial B |
| --- | --- | --- | --- | --- | --- | --- |
| single_fact | 100% | 100% | 0% | 100% | 100% | 0% |
| multi_source | 50% | 17% | 0% | 50% | 17% | 0% |
| multi_hop | 100% | 100% | 0% | 100% | 100% | 0% |
| listing | 0% | 0% | 0% | 0% | 0% | 0% |
| unanswerable | - | - | - | - | - | - |
| all | 81% | 73% | 0% | 81% | 73% | 0% |

## What the numbers say
- The two profiles are tied in every category: 81% Recall@5 and 73% correct overall.
- An earlier run showed A slightly ahead (81% against 77%). It was caused by one stray test-site chunk that took a retrieval slot, not by chunk size. After removing it, the gap disappeared.
- The failures are the same for both profiles: 5 of 6 multi-source questions and both listing questions. They come from retrieval, not chunk size.

## Decision
Keep profile A. Answer quality and retrieval are equal, so the tie is broken by cost: A's chunks are about 210 tokens on average against 343 for B, so each answer sends less text to the model, and its citations point to a smaller passage. `chunk_profile` stays `A`.

## Limits of this comparison
30 questions, one run per profile; one question is worth about 3 points overall. A different question set could separate the profiles.