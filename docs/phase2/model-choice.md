docs/phase2/model-choice.md. The presentation asks you to explain which embedding model and which chat model you used and the trade-offs in cost, quality and latency. Fill the prices in from the provider's price page on the day you write this (they change), and the latency from your own runs; Artificial Analysis and OpenRouter list throughput and time to first token for most models.
# Model choice

| Criterion | Embeddings: text-embedding-3-small | Answers and judge: gpt-6-luna | Extraction: gpt-6-luna |
| --- | --- | --- | --- |
| Input price per 1M tokens | 0.02 USD | 0.10 USD | 0.10 USD |
| Cached input price per 1M | not offered | 0.01 USD | 0.01 USD |
| Output price per 1M tokens | none | 0.50 USD | 0.50 USD |
| Context length | about 8K tokens per input | about 1.05M tokens | about 1.05M tokens |
| Latency | 632ms per batch of 32 | <median latency_ms of the 30 evaluation questions to be tested later> | <seconds per chunk, from later performance tests> |
| Time to first token | not applicable | not used: answers are not streamed | not applicable |
| Throughput (tokens per second) | not applicable | 167tok/s from openrouter statistics | 167tok/s from openrouter statistics |
| Multimodal | no | not needed | not needed |
| Hosted by | OpenAI | OpenAI | OpenAI |

**Why these.** Embeddings: the cheapest model that is good enough for English package pages (the larger model costs more and needs more storage). Chat: gpt-6-luna is the cheapest model of the current OpenAI generation and the one OpenAI names as the replacement for several retired small models. One model name for answers, judging and extraction means one set of request options to test; the citation check removes any claim whose quote it cannot find, so a weak answer becomes a refusal and not an invented citation. If the first evaluation shows too many refusals, switch CHAT_MODEL to a stronger model and compare.

**Retired models that were considered.** gpt-5-nano and gpt-5-mini shut down on 11 December 2026, and gpt-4o-mini and gpt-4.1-mini on 14 January 2027 (OpenAI's deprecation page), so they are not used here.

**Fallback for chat provider.** Anthropic chat through one adapter file. The interfaces keep the rest of the code unchanged.

**How the cost is kept down.**
- Output tokens cost the most, so every call has a length cap, the answer format is compact JSON and graph extraction returns only items that quote the text.
- Static instructions come first in every prompt and the variable parts (question, passage, sources) come last, so the provider's prompt cache can reuse the instructions. The cache applies only to prompts of about 1,024 tokens or more; `model_usage.cached_input_tokens` shows how much was really reused.
- The same text is never paid for twice: embeddings are cached by content hash and graph extraction by a hash of model, prompt and passage.
- Extraction uses the small model, and the cost table in the comparison report comes from `model_usage`.