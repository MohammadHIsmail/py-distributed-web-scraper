# graph-A compared with rag-A, question by question

Better: 6. Worse: 0. Same: 24. (2 = correct or properly refused, 1 = partial, 0 = wrong or wrongly answered)

## Better

| id | category | question | first | second | judge reason |
| --- | --- | --- | --- | --- | --- |
| ls-01 | listing | List the crates in the crawled pages that are licensed as Unlicense OR MIT. | 0 | 2 | It lists all three expected crates and no others. |
| ls-02 | listing | List the F-Droid apps in the crawled pages that are released under the Mozilla Public License 2.0. | 0 | 1 | It identifies all three expected apps, but also adds Torrent Player, which is not in the expected list. |
| ms-01 | multi_source | Name one Homebrew formula and one Rust crate that are both licensed as MIT OR Apache-2.0. | 0 | 2 | Both adrs and bitflags are identified as licensed MIT OR Apache-2.0. |
| ms-03 | multi_source | Name one Homebrew formula and one Rust crate that are both licensed as Apache-2.0 OR MIT, in that order. | 0 | 2 | The formula argc and crate indexmap are both licensed under MIT and/or Apache-2.0. |
| ms-04 | multi_source | Do the Homebrew formula act and the crate darling use the same license? | 0 | 2 | The answer correctly says both use the MIT license. |
| ms-06 | multi_source | Do the Homebrew formula abseil and the F-Droid app app.knotwork.android use the same license? | 0 | 2 | It correctly states that both use Apache 2.0. |

## Worse

| id | category | question | first | second | judge reason |
| --- | --- | --- | --- | --- | --- |
