import argparse
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

from scraper.common.config import get_settings
from scraper.evaluation.judge import judge_answer
from scraper.evaluation.metrics import summarize, to_markdown
from scraper.evaluation.questions import fingerprint, load, validate
from scraper.rag.models.factory import get_chat
from scraper.rag.usage import cost_usd

K = 5


def login(base_url: str, email: str, password: str) -> httpx.Client:
    client = httpx.Client(base_url=base_url, timeout=90)
    response = client.post('/auth/token', json={'email': email, 'password': password})
    response.raise_for_status()
    client.headers['Authorization'] = 'Bearer ' + response.json()['access_token']
    return client


# Sends one question to the running API (the same path the UI uses) and waits for the result.
def ask(client: httpx.Client, body: dict, poll_s: float = 2.0, max_polls: int = 60) -> dict:
    response = client.post('/ask', json=body)
    response.raise_for_status()
    result = response.json()
    polls = 0
    while result['status'] == 'queued' and polls < max_polls:
        time.sleep(poll_s)
        polls += 1
        response = client.get('/ask/' + result['id'])
        response.raise_for_status()
        result = response.json()
    if result['status'] != 'done':
        raise RuntimeError('the answer did not arrive in time')
    return result


# The pages the system looked at, best first, each page once. Graph answers list their own evidence pages.
def retrieved_urls(result: dict) -> list[str]:
    urls = result.get('retrieved_urls') or [s['url'] for s in result.get('sources', [])]
    return list(dict.fromkeys(urls))


def evaluate(
    items: list[dict], client: httpx.Client, chat, body_extra: dict
) -> tuple[list[dict], dict]:
    rows, spent = [], {'input_tokens': 0, 'output_tokens': 0}
    for item in items:
        started = time.monotonic()
        row = {
            'id': item['id'],
            'category': item['category'],
            'question': item['question'],
            'expected_answer': item['expected_answer'],
            'expected_urls': item['source_urls'],
        }
        try:
            result = ask(client, {'question': item['question'], **body_extra})
        except (httpx.HTTPError, RuntimeError) as exc:
            rows.append(
                {
                    **row,
                    'retrieved_urls': [],
                    'answered': False,
                    'answer': '',
                    'verdict': 'unjudged',
                    'reason': f'request failed: {exc}',
                    'error': True,
                }
            )
            continue
        row.update(
            retrieved_urls=retrieved_urls(result),
            answered=result['answered'],
            answer=result['answer'],
            claims=result['claims'],
            latency_ms=int((time.monotonic() - started) * 1000),
            verdict=None,
            reason='',
            rewritten_question=result.get('rewritten_question'),
        )
        if item['category'] != 'unanswerable':
            if not result['answered']:
                row.update(verdict='wrong', reason='the system refused an answerable question')
            else:
                judged = judge_answer(
                    chat, item['question'], item['expected_answer'], result['answer']
                )
                spent['input_tokens'] += judged.pop('input_tokens')
                spent['output_tokens'] += judged.pop('output_tokens')
                row.update(verdict=judged['verdict'], reason=judged['reason'])
        rows.append(row)
        print(f'{item["id"]}: answered={row["answered"]} verdict={row["verdict"]}')
    return rows, spent


def main() -> None:
    parser = argparse.ArgumentParser(description='Run the evaluation questions against the API.')
    parser.add_argument(
        '--label', required=True, help='name of this run, used in the file names (e.g. rag-A)'
    )
    parser.add_argument('--mode', choices=['rag', 'graph'], default='rag')
    parser.add_argument(
        '--profile', choices=['A', 'B'], default=None, help='chunking profile to search'
    )
    parser.add_argument(
        '--rerank', action='store_true', help='ask the API to re-rank (Part B bonus)'
    )
    parser.add_argument(
        '--rewrite', action='store_true', help='rewrite the question first (Part B bonus)'
    )
    parser.add_argument(
        '--names', action='store_true', help='also search by page name (Part B bonus)'
    )
    parser.add_argument('--questions', default='eval/questions.json')
    parser.add_argument('--out', default='eval/results')
    args = parser.parse_args()

    items = load(args.questions)
    problems = validate(items)
    if problems:
        raise SystemExit('the question set is not valid:\n' + '\n'.join(problems))
    base = os.getenv('API_URL', 'http://localhost:8080/api')
    client = login(base, os.environ['ADMIN_EMAIL'], os.environ['ADMIN_PASSWORD'])
    body_extra = {'mode': args.mode}
    if args.profile:
        body_extra['profile'] = args.profile
    if args.rerank:
        body_extra['rerank'] = True
    if args.rewrite:
        body_extra['rewrite'] = True
    if args.names:
        body_extra['names'] = True
    chat = get_chat('judge')
    rows, spent = evaluate(items, client, chat, body_extra)
    summary = summarize(rows, K)
    out = {
        'label': args.label,
        'mode': args.mode,
        'profile': args.profile,
        'rerank': args.rerank,
        'rewrite': args.rewrite,
        'names': args.names,
        'questions_fingerprint': fingerprint(items),
        'run_at': datetime.now(UTC).isoformat(timespec='seconds'),
        'answer_model': get_settings().chat_model,
        'judge_model': chat.model,
        'judge_cost_usd': round(
            cost_usd(chat.model, spent['input_tokens'], spent['output_tokens']), 4
        ),
        'summary': summary,
        'rows': rows,
    }
    folder = Path(args.out)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f'{args.label}.json').write_text(
        json.dumps(out, indent=2, ensure_ascii=False), encoding='utf-8'
    )
    (folder / f'{args.label}.md').write_text(to_markdown(summary, K) + '\n', encoding='utf-8')
    print(to_markdown(summary, K))


if __name__ == '__main__':
    main()
