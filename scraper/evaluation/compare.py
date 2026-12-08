import argparse
import json
from pathlib import Path

from scraper.evaluation.metrics import percent

# (title, summary key). Recall is about retrieval; correct and partial are about the final answers.
METRICS = (('Recall@5', 'recall_at_5'), ('Correct', 'correct'), ('Partial', 'partial'))


# Puts several runs side by side: one row per category, and for each run the three metrics.
def compare(results: list[dict]) -> str:
    labels = [r['label'] for r in results]
    head = (
        '| Category | '
        + ' | '.join(f'{title} {label}' for label in labels for title, _ in METRICS)
        + ' |'
    )
    lines = [head, '| --- |' + ' --- |' * (len(labels) * len(METRICS))]
    for category in results[0]['summary']:
        cells = [
            percent(r['summary'].get(category, {}).get(key)) for r in results for _, key in METRICS
        ]
        lines.append(f'| {category} | ' + ' | '.join(cells) + ' |')
    return '\n'.join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description='Compare evaluation runs side by side.')
    parser.add_argument('results', nargs='+', help='results JSON files')
    args = parser.parse_args()
    print(compare([json.loads(Path(p).read_text(encoding='utf-8')) for p in args.results]))


if __name__ == '__main__':
    main()
