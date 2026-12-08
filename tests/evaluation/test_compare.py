from scraper.evaluation.compare import compare


def run(label, recall, correct):
    return {
        'label': label,
        'summary': {'all': {'recall_at_5': recall, 'correct': correct, 'partial': 0.1}},
    }


def test_two_runs_side_by_side():
    lines = compare([run('A', 0.5, 0.4), run('B', 0.75, None)]).splitlines()
    assert 'Recall@5 A' in lines[0] and 'Correct B' in lines[0]
    assert lines[2] == '| all | 50% | 40% | 10% | 75% | - | 10% |'
