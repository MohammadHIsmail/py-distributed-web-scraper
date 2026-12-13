import os
import sys
import time
from pathlib import Path

from apiclient import login


def ask(client, question: str, mode: str) -> dict:
    reply = client.post('/ask', json={'question': question, 'mode': mode})
    body = reply.json()
    for _ in range(40):
        if reply.status_code != 202:
            break
        time.sleep(2)
        reply = client.get('/ask/' + body['id'])
        body = reply.json()
    if reply.status_code != 200:
        raise SystemExit(f'FAIL {mode}: {question!r}: HTTP {reply.status_code} {body}')
    return body


def main() -> None:
    lines = Path('eval/demo_questions.txt').read_text(encoding='utf-8').splitlines()
    questions = [q.strip() for q in lines if q.strip()]
    client = login(os.environ['VIEWER_EMAIL'], os.environ['VIEWER_PASSWORD'])
    failed = False
    for mode in ('rag', 'graph'):
        for question in questions:
            body = ask(client, question, mode)
            cited = all(claim['citations'] for claim in body['claims'])
            state = 'answered' if body['answered'] else 'refused'
            print(
                f'{mode:5} {state:8} claims={len(body["claims"])} sources={len(body["sources"])} '
                f'{body["latency_ms"]}ms  {question[:60]}'
            )
            failed = failed or not cited
    if failed:
        sys.exit('FAIL: a claim without a citation')
    print('OK: the demo questions run in both modes and every claim is cited')


main()
