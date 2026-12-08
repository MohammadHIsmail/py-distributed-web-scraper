from scraper.rag import prompts
from scraper.rag.citations import AnswerFormatError, parse_answer

PASSAGE_CHARS = 700  # a passage is cut here in the prompt, to keep the call cheap


# Turns the model's ranking into a safe new order. Numbers that are not valid or are repeated are ignored,
# and passages the model forgot keep their old relative order after the ones it named.
def reorder(ranking: list, count: int) -> list[int]:
    order: list[int] = []
    for number in ranking:
        if isinstance(number, int) and 1 <= number <= count and number - 1 not in order:
            order.append(number - 1)
    return order + [i for i in range(count) if i not in order]


# Re-orders retrieved chunks with a chat model and returns (chunks, input_tokens, output_tokens).
# Any problem with the model's reply leaves the original order untouched: re-ranking may only help.
def rerank(question: str, chunks: list[dict], chat, keep: int) -> tuple[list[dict], int, int]:
    if len(chunks) < 2:
        return chunks[:keep], 0, 0
    passages = '\n\n'.join(f'[{i}] {c["text"][:PASSAGE_CHARS]}' for i, c in enumerate(chunks, 1))
    user = prompts.load('rerank_user').format(question=question, passages=passages)
    done = chat.complete(prompts.load('rerank_system'), user, json_mode=True, temperature=0.0)
    try:
        ranking = parse_answer(done.text).get('ranking') or []
    except AnswerFormatError:
        ranking = []
    ordered = [
        chunks[i] for i in reorder(ranking if isinstance(ranking, list) else [], len(chunks))
    ]
    return ordered[:keep], done.input_tokens, done.output_tokens
