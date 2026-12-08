from scraper.rag import prompts
from scraper.rag.citations import AnswerFormatError, parse_answer

VERDICTS = ('correct', 'partial', 'wrong')


# Asks a model to compare the system's answer with the expected one. Returns the verdict, a reason and the
# tokens used. A reply that cannot be read gives 'unjudged', which the summary counts as neither right nor wrong.
def judge_answer(chat, question: str, expected: str, answer: str) -> dict:
    user = prompts.load('judge_user').format(question=question, expected=expected, answer=answer)
    done = chat.complete(prompts.load('judge_system'), user, json_mode=True, temperature=0.0)
    usage = {'input_tokens': done.input_tokens, 'output_tokens': done.output_tokens}
    try:
        parsed = parse_answer(done.text)
    except AnswerFormatError:
        return {'verdict': 'unjudged', 'reason': 'the judge reply was not JSON', **usage}
    verdict = str(parsed.get('verdict', '')).strip().lower()
    if verdict not in VERDICTS:
        return {'verdict': 'unjudged', 'reason': f'unknown verdict {verdict!r}', **usage}
    return {'verdict': verdict, 'reason': str(parsed.get('reason', ''))[:300], **usage}
