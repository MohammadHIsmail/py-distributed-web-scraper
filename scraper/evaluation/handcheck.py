import argparse
import csv
import json
import random
from pathlib import Path

from scraper.evaluation.metrics import agreement

COLUMNS = [
    'id',
    'category',
    'question',
    'expected_answer',
    'system_answer',
    'judge_verdict',
    'human_verdict',
]
LABELS = ('correct', 'partial', 'wrong')


# Picks n judged answers for a person to grade, spread over the categories (round robin), the same
# every time for the same file and seed.
def pick(rows: list[dict], n: int = 10, seed: int = 7) -> list[dict]:
    judged = [r for r in rows if r.get('verdict') in LABELS]
    rng = random.Random(seed)
    groups: dict[str, list[dict]] = {}
    for row in sorted(judged, key=lambda r: r['id']):
        groups.setdefault(row['category'], []).append(row)
    for items in groups.values():
        rng.shuffle(items)
    chosen: list[dict] = []
    while len(chosen) < n and any(groups.values()):
        for category in sorted(groups):
            if groups[category] and len(chosen) < n:
                chosen.append(groups[category].pop())
    return chosen


def write_sheet(rows: list[dict], path: Path) -> None:
    with path.open(
        'w', newline='', encoding='utf-8-sig'
    ) as f:  # utf-8-sig so Excel reads it correctly
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        for r in rows:
            writer.writerow(
                {
                    'id': r['id'],
                    'category': r['category'],
                    'question': r['question'],
                    'expected_answer': r['expected_answer'],
                    'system_answer': r['answer'],
                    'judge_verdict': r['verdict'],
                    'human_verdict': '',
                }
            )


# Reads the filled sheet and returns the agreement between the judge model and the person.
def score_sheet(path: Path) -> dict:
    with path.open(newline='', encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(f))
    human = [r['human_verdict'].strip().lower() for r in rows]
    bad = [h for h in human if h not in LABELS]
    if bad:
        raise ValueError(f'every row needs a human_verdict of {LABELS}; found {bad[:3]}')
    judge = [r['judge_verdict'] for r in rows]
    disagreements = [r['id'] for r, h in zip(rows, human, strict=True) if r['judge_verdict'] != h]
    return {
        'answers': len(rows),
        'agreement': round(agreement(judge, human), 3),
        'disagreements': disagreements,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description='Hand check of the judge model.')
    parser.add_argument('results', help='results JSON written by scraper.evaluation.run')
    parser.add_argument(
        '--score', action='store_true', help='score the filled sheet instead of creating one'
    )
    args = parser.parse_args()
    results = Path(args.results)
    sheet = results.with_suffix('.handcheck.csv')
    if args.score:
        print(json.dumps(score_sheet(sheet), indent=2))
        return
    rows = json.loads(results.read_text(encoding='utf-8'))['rows']
    write_sheet(pick(rows), sheet)
    print(
        f'wrote {sheet}: fill in the human_verdict column (correct, partial or wrong), then run again with --score'
    )


if __name__ == '__main__':
    main()
