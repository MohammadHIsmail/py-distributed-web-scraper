import json
import re

REFUSAL_TEXT = 'The crawled pages do not contain enough information to answer this question.'


class AnswerFormatError(Exception):
    """The model's reply is not the JSON shape the prompt asked for."""


# Reads the model's reply as JSON. Models sometimes wrap it in a code fence or add a sentence around it,
# so if the whole text is not JSON, the outermost {...} is tried.
def parse_answer(text: str) -> dict:
    try:
        data = json.loads(text)
    except ValueError:
        match = re.search(r'\{.*\}', text, re.DOTALL)
        if not match:
            raise AnswerFormatError('no JSON object in the reply') from None
        try:
            data = json.loads(match.group(0))
        except ValueError as exc:
            raise AnswerFormatError(f'invalid JSON: {exc}') from exc
    if not isinstance(data, dict):
        raise AnswerFormatError('the reply is not a JSON object')
    return data


def squash(text: str) -> str:
    return ' '.join(text.split()).casefold()


# Checks a parsed answer against the chunks that were really retrieved. `chunks` are numbered 1..n in
# the order they were shown to the model. A citation survives only if its number is one of them AND its
# snippet really occurs in that chunk. A claim with no surviving citation is dropped. If nothing is left,
# or the model said it could not answer, the result is a refusal.
def verify(parsed: dict, chunks: list[dict]) -> dict:
    claims_out, removed = [], 0
    for claim in parsed.get('claims') or []:
        if not isinstance(claim, dict) or not str(claim.get('text', '')).strip():
            continue
        kept = []
        for cite in claim.get('citations') or []:
            number = cite.get('source') if isinstance(cite, dict) else None
            snippet = str(cite.get('snippet', '')) if isinstance(cite, dict) else ''
            if not isinstance(number, int) or not 1 <= number <= len(chunks):
                removed += 1  # points at a chunk that was not retrieved
                continue
            chunk = chunks[number - 1]
            if not snippet.strip() or squash(snippet) not in squash(chunk['text']):
                removed += 1  # the quoted words are not in the chunk
                continue
            kept.append(
                {
                    'number': number,
                    'url': chunk['url'],
                    'snippet': snippet.strip(),
                    'chunk_id': chunk['id'],
                }
            )
        if kept:
            claims_out.append({'text': str(claim['text']).strip(), 'citations': kept})
    if parsed.get('answered') is False or not claims_out:
        return {'answered': False, 'answer': REFUSAL_TEXT, 'claims': [], 'removed': removed}
    answer = ' '.join(
        c['text'] + ''.join(f'[{n}]' for n in sorted({x['number'] for x in c['citations']}))
        for c in claims_out
    )
    return {'answered': True, 'answer': answer, 'claims': claims_out, 'removed': removed}
