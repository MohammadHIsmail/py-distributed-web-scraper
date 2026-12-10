import argparse
import json
from pathlib import Path

POINTS = {'correct': 2, 'partial': 1, 'wrong': 0}


# 2 = good, 1 = half, 0 = bad, None = not judged. An unanswerable question is good only when it was refused.
def points(row: dict) -> int | None:
    if row['category'] == 'unanswerable':
        return 0 if row.get('answered') else 2
    return POINTS.get(row.get('verdict'))


# Question by question: where the second run did better, worse or the same as the first.
def differences(first: list[dict], second: list[dict]) -> dict:
    other = {r['id']: r for r in second}
    out: dict[str, list[dict]] = {'better': [], 'worse': [], 'same': []}
    for row in sorted(first, key=lambda r: r['id']):
        match = other.get(row['id'])
        a, b = points(row), points(match) if match else None
        if a is None or b is None:
            continue
        item = {
            'id': row['id'],
            'category': row['category'],
            'question': row['question'],
            'first': a,
            'second': b,
            'reason': match.get('reason', ''),
            'first_latency_ms': row.get('latency_ms'),
            'second_latency_ms': match.get('latency_ms'),
        }
        out['better' if b > a else 'worse' if b < a else 'same'].append(item)
    return out


def to_markdown(first_label: str, second_label: str, diff: dict) -> str:
    lines = [f'# {second_label} compared with {first_label}, question by question', '']
    lines.append(
        f'Better: {len(diff["better"])}. Worse: {len(diff["worse"])}. Same: {len(diff["same"])}. '
        '(2 = correct or properly refused, 1 = partial, 0 = wrong or wrongly answered)'
    )
    for title, key in (('Better', 'better'), ('Worse', 'worse')):
        lines += [
            '',
            f'## {title}',
            '',
            '| id | category | question | first | second | judge reason |',
            '| --- | --- | --- | --- | --- | --- |',
        ]
        for item in diff[key]:
            reason = item['reason'].replace('|', '/').replace('\n', ' ')
            lines.append(
                f'| {item["id"]} | {item["category"]} | {item["question"]} | {item["first"]} | {item["second"]} | {reason} |'
            )
    return '\n'.join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(
        description='Question-by-question difference between two result files.'
    )
    parser.add_argument('first')
    parser.add_argument('second')
    args = parser.parse_args()
    runs = [json.loads(Path(p).read_text(encoding='utf-8')) for p in (args.first, args.second)]
    print(
        to_markdown(
            runs[0]['label'], runs[1]['label'], differences(runs[0]['rows'], runs[1]['rows'])
        )
    )


if __name__ == '__main__':
    main()
