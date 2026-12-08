import pytest

from scraper.evaluation.metrics import agreement, coverage_at_k, hit_at_k, summarize, to_markdown


def test_hit_and_coverage():
    assert hit_at_k(['u1', 'u2'], ['x', 'u2'], 5) and not hit_at_k(['u1'], ['x', 'y', 'u1'], 2)
    assert coverage_at_k(['u1', 'u2'], ['u1', 'x'], 5) == 0.5 and coverage_at_k([], ['x']) == 0.0


def test_agreement():
    assert agreement(['correct', 'wrong'], ['correct', 'correct']) == 0.5
    with pytest.raises(ValueError):
        agreement([], [])


ROWS = [
    {
        'category': 'single_fact',
        'expected_urls': ['u1'],
        'retrieved_urls': ['u1'],
        'answered': True,
        'verdict': 'correct',
    },
    {
        'category': 'single_fact',
        'expected_urls': ['u2'],
        'retrieved_urls': ['z'],
        'answered': False,
        'verdict': 'wrong',
    },
    {
        'category': 'unanswerable',
        'expected_urls': [],
        'retrieved_urls': ['z'],
        'answered': False,
        'verdict': None,
    },
    {
        'category': 'unanswerable',
        'expected_urls': [],
        'retrieved_urls': ['z'],
        'answered': True,
        'verdict': None,
    },
]


def test_summary_per_category_and_refusals():
    out = summarize(ROWS)
    assert out['single_fact']['recall_at_5'] == 0.5 and out['single_fact']['correct'] == 0.5
    assert (
        out['single_fact']['refused_wrongly'] == 0.5
        and out['unanswerable']['refused_correctly'] == 0.5
    )
    assert out['all']['questions'] == 4


def test_markdown_table_has_a_row_per_category():
    table = to_markdown(summarize(ROWS[:1]))
    assert table.count('\n') == 3 and '| single_fact | 1 | 100% |' in table
