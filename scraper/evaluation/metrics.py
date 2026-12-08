from collections import defaultdict


# The brief's Recall@5: did an expected source URL appear in the top k results?
def hit_at_k(expected: list[str], retrieved: list[str], k: int = 5) -> bool:
    return bool(set(expected) & set(retrieved[:k]))


# A stricter companion: the share of the expected URLs that appear in the top k (multi-source needs both).
def coverage_at_k(expected: list[str], retrieved: list[str], k: int = 5) -> float:
    return len(set(expected) & set(retrieved[:k])) / len(set(expected)) if expected else 0.0


# Share of rows where the judge and the human gave the same label (the hand check of 10 answers).
def agreement(judge: list[str], human: list[str]) -> float:
    if not judge or len(judge) != len(human):
        raise ValueError('need two label lists of the same, non-zero length')
    return sum(a == b for a, b in zip(judge, human, strict=True)) / len(judge)


def rate(count: int, total: int) -> float | None:
    return round(count / total, 3) if total else None


def rate_mean(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 3) if values else None


# One row per question: category, expected_urls, retrieved_urls (ranked), answered (False = refused),
# verdict ('correct', 'partial', 'wrong' or None). Returns the numbers the report needs, per category.
def summarize(rows: list[dict], k: int = 5) -> dict:
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        groups[row['category']].append(row)
    groups['all'] = list(rows)
    out = {}
    for category, items in groups.items():
        answerable = [r for r in items if r['category'] != 'unanswerable']
        unanswerable = [r for r in items if r['category'] == 'unanswerable']
        out[category] = {
            'questions': len(items),
            f'recall_at_{k}': rate(
                sum(hit_at_k(r['expected_urls'], r['retrieved_urls'], k) for r in answerable),
                len(answerable),
            ),
            f'coverage_at_{k}': rate_mean(
                [coverage_at_k(r['expected_urls'], r['retrieved_urls'], k) for r in answerable]
            ),
            'correct': rate(sum(r['verdict'] == 'correct' for r in answerable), len(answerable)),
            'partial': rate(sum(r['verdict'] == 'partial' for r in answerable), len(answerable)),
            'refused_correctly': rate(
                sum(not r['answered'] for r in unanswerable), len(unanswerable)
            ),
            'refused_wrongly': rate(sum(not r['answered'] for r in answerable), len(answerable)),
        }
    return out


def percent(value: float | None) -> str:
    return '-' if value is None else f'{value * 100:.0f}%'


# The summary as a Markdown table, ready to paste into the report.
def to_markdown(summary: dict, k: int = 5) -> str:
    lines = [
        f'| Category | Questions | Recall@{k} | Coverage@{k} | Correct | Partial | Refused wrongly | Refused correctly |',
        '| --- | --- | --- | --- | --- | --- | --- | --- |',
    ]
    for category, s in summary.items():
        lines.append(
            f'| {category} | {s["questions"]} | {percent(s[f"recall_at_{k}"])} | {percent(s[f"coverage_at_{k}"])} | '
            f'{percent(s["correct"])} | {percent(s["partial"])} | {percent(s["refused_wrongly"])} | '
            f'{percent(s["refused_correctly"])} |'
        )
    return '\n'.join(lines)
