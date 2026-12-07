from scraper.rag import prompts
from scraper.rag.citations import REFUSAL_TEXT, AnswerFormatError, parse_answer, verify
from scraper.rag.models.base import InvalidResponse


def format_sources(chunks: list[dict]) -> str:
    return '\n\n'.join(
        f'[{i}] {c["text"]}\nSource URL: {c["url"]}' for i, c in enumerate(chunks, 1)
    )


# Asks the model to answer from the given chunks only, then checks every citation. The chunks are
# numbered 1..n in the order shown to the model, and that numbering is what `verify` checks against.
def answer_from_chunks(question: str, chunks: list[dict], chat) -> dict:
    if not chunks:  # nothing retrieved: refuse without spending a model call
        return {
            'answered': False,
            'answer': REFUSAL_TEXT,
            'claims': [],
            'removed': 0,
            'input_tokens': 0,
            'output_tokens': 0,
            'cached_tokens': 0,
        }
    system = prompts.load('answer_system')
    user = prompts.load('answer_user').format(question=question, sources=format_sources(chunks))
    done = chat.complete(system, user, json_mode=True, temperature=0.0)
    try:
        parsed = parse_answer(done.text)
    except AnswerFormatError as exc:
        raise InvalidResponse(str(exc)) from exc  # the job runner retries it
    result = verify(parsed, chunks)
    result['input_tokens'], result['output_tokens'] = done.input_tokens, done.output_tokens
    result['cached_tokens'] = done.cached_tokens
    return result
