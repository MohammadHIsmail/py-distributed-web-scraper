from scraper.rag import prompts
from scraper.rag.citations import AnswerFormatError, parse_answer

MAX_CHARS = 500  # the same limit as the question field of the API
EDGE = '?,;:!()[]"\''  # punctuation that is not part of a word


# The words of a question that name something exact: they hold a digit or one of _ - . / @ +
# (a2ps, clap_derive, openssl@3, 4.6). A rewrite that loses one of them is thrown away.
def identifiers(text: str) -> set[str]:
    words = (word.strip(EDGE).rstrip('.') for word in text.split())
    return {word for word in words if word and any(ch.isdigit() or ch in '_-./@+' for ch in word)}


# Turns a short or vague question into one full question and returns (question, input_tokens, output_tokens).
# A reply that cannot be used, or a rewrite that drops a name, keeps the original question.
def rewrite(question: str, chat) -> tuple[str, int, int]:
    user = prompts.load('rewrite_user').format(question=question)
    done = chat.complete(prompts.load('rewrite_system'), user, json_mode=True, temperature=0.0)
    try:
        text = parse_answer(done.text).get('question')
    except AnswerFormatError:
        text = None
    if isinstance(text, str):
        text = ' '.join(text.split())
        if 0 < len(text) <= MAX_CHARS and identifiers(question) <= identifiers(text):
            return text, done.input_tokens, done.output_tokens
    return question, done.input_tokens, done.output_tokens
