import pytest

from scraper.evaluation.handcheck import pick, score_sheet, write_sheet


def rows():
    cats = ['single_fact'] * 6 + ['multi_hop'] * 6 + ['listing'] * 2
    return [
        {
            'id': f'q{i:02d}',
            'category': c,
            'question': f'q{i}',
            'expected_answer': 'e',
            'answer': 'a',
            'verdict': ['correct', 'wrong', 'partial'][i % 3],
        }
        for i, c in enumerate(cats)
    ]


def test_pick_spreads_over_categories_and_is_repeatable():
    first = pick(rows(), 10)
    assert len(first) == 10 and {r['category'] for r in first} == {
        'single_fact',
        'multi_hop',
        'listing',
    }
    assert [r['id'] for r in first] == [r['id'] for r in pick(rows(), 10)]
    assert pick([{'id': 'x', 'category': 'a', 'verdict': 'unjudged'}], 5) == []


def test_sheet_round_trip_and_score(tmp_path):
    sheet = tmp_path / 'r.handcheck.csv'
    chosen = pick(rows(), 4)
    write_sheet(chosen, sheet)
    with pytest.raises(ValueError):
        score_sheet(sheet)  # nothing filled in yet
    text = sheet.read_text(encoding='utf-8-sig').splitlines()
    filled = [text[0]] + [line + chosen[i]['verdict'] for i, line in enumerate(text[1:])]
    sheet.write_text('\n'.join(filled), encoding='utf-8-sig')
    assert score_sheet(sheet) == {'answers': 4, 'agreement': 1.0, 'disagreements': []}
