import argparse
import csv
import sys
from pathlib import Path

from scraper.common.db import pool

MERGES = """
SELECT m.surface AS left_name, n.name AS right_name, n.type, m.rule, m.source_url
FROM kg_merge_log m JOIN kg_node n ON n.id = m.node_id
WHERE (%s::text IS NULL OR m.rule = %s) ORDER BY random() LIMIT %s
"""
LINKS = """
SELECT a.key AS left_name, b.key AS right_name, 'Package' AS type, 'same_project' AS rule,
       coalesce(min(ev.source_url), '') AS source_url
FROM kg_edge e JOIN kg_node a ON a.id = e.src_id JOIN kg_node b ON b.id = e.dst_id
LEFT JOIN kg_evidence ev ON ev.edge_id = e.id
WHERE e.type = 'SAME_PROJECT_AS' GROUP BY e.id, a.key, b.key ORDER BY random() LIMIT %s
"""
COLUMNS = ['left_name', 'right_name', 'type', 'rule', 'source_url', 'verdict', 'note']


def sample(kind: str, count: int, out: Path, rule: str | None = None) -> int:
    args = (rule, rule, count) if kind == 'merges' else (count,)
    with pool().connection() as conn:
        rows = conn.execute(MERGES if kind == 'merges' else LINKS, args).fetchall()
    with out.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, 'verdict': '', 'note': ''})
    return len(rows)


# Counts the verdicts you typed: 'ok' (the two names really are the same thing) or 'wrong'.
def score(path: Path) -> dict:
    with path.open(encoding='utf-8', newline='') as handle:
        verdicts = [row['verdict'].strip().lower() for row in csv.DictReader(handle)]
    ok, wrong = verdicts.count('ok'), verdicts.count('wrong')
    return {
        'rows': len(verdicts),
        'ok': ok,
        'wrong': wrong,
        'unmarked': len(verdicts) - ok - wrong,
        'precision': round(ok / (ok + wrong), 3) if ok + wrong else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--kind', choices=['merges', 'links'], default='merges')
    parser.add_argument('--sample', type=int, default=20)
    parser.add_argument('--out', type=Path, default=Path('data/merge-check.csv'))
    parser.add_argument(
        '--rule', choices=['key', 'loose', 'llm'], help='only merges made by this rule'
    )
    parser.add_argument('--score', type=Path)
    args = parser.parse_args()
    if args.score:
        print(score(args.score))
        return
    written = sample(args.kind, args.sample, args.out, args.rule)
    print(f'wrote {written} rows to {args.out}', file=sys.stderr)


if __name__ == '__main__':
    main()
