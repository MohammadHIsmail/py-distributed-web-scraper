import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

# How many questions each category needs (30 in total), as the brief requires.
REQUIRED = {'single_fact': 10, 'multi_source': 6, 'multi_hop': 8, 'listing': 2, 'unanswerable': 4}
FIELDS = ('id', 'category', 'question', 'expected_answer', 'source_urls', 'sites', 'checked_on')


def load(path: str | Path) -> list[dict]:
    return json.loads(Path(path).read_text(encoding='utf-8'))


# Returns a list of problems; an empty list means the question set follows the rules.
def validate(items: list[dict]) -> list[str]:
    problems = []
    counts = Counter(i.get('category') for i in items)
    for category, needed in REQUIRED.items():
        if counts.get(category, 0) != needed:
            problems.append(f'{category}: need {needed}, found {counts.get(category, 0)}')
    for extra in set(counts) - set(REQUIRED):
        problems.append(f'unknown category {extra!r}')
    ids = [i.get('id') for i in items]
    for dup in {x for x in ids if ids.count(x) > 1}:
        problems.append(f'duplicate id {dup!r}')
    for item in items:
        label = item.get('id', '?')
        problems += [f'{label}: missing {f}' for f in FIELDS if f not in item]
        urls, sites = item.get('source_urls') or [], item.get('sites') or []
        category = item.get('category')
        if category == 'unanswerable':
            if urls:
                problems.append(f'{label}: an unanswerable question has no source URLs')
        elif not urls:
            problems.append(f'{label}: needs at least one source URL')
        if category == 'multi_source' and len(set(sites)) < 2:
            problems.append(f'{label}: a multi-source question needs two sites')
        if category == 'multi_source' and len(urls) < 2:
            problems.append(f'{label}: a multi-source question needs two source URLs')
    return problems


# A short hash of the question set, written into every results file, so results can be matched to it.
def fingerprint(items: list[dict]) -> str:
    text = json.dumps(items, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()[:12]


if __name__ == '__main__':
    questions = load(sys.argv[1] if len(sys.argv) > 1 else 'eval/questions.json')
    found = validate(questions)
    print(dict(Counter(q['category'] for q in questions)), 'fingerprint', fingerprint(questions))
    for problem in found:
        print('PROBLEM:', problem)
    sys.exit(1 if found else 0)
