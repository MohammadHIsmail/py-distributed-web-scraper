from scraper.evaluation.diff import differences, points, to_markdown


def row(i, category='multi_hop', verdict='correct', answered=True, reason=''):
    return {
        'id': i,
        'category': category,
        'question': f'q{i}',
        'verdict': verdict,
        'answered': answered,
        'reason': reason,
    }


def test_points_for_answerable_and_unanswerable_questions():
    assert points(row('a', verdict='partial')) == 1 and points(row('a', verdict='unjudged')) is None
    assert points(row('u', 'unanswerable', None, answered=False)) == 2
    assert points(row('u', 'unanswerable', None, answered=True)) == 0


def test_better_worse_same_and_unjudged_are_left_out():
    first = [
        row('a', verdict='wrong'),
        row('b'),
        row('c', verdict='partial'),
        row('d', verdict='unjudged'),
    ]
    second = [
        row('a'),
        row('b', verdict='wrong', reason='missed the second hop | x'),
        row('c', verdict='partial'),
        row('d'),
    ]
    diff = differences(first, second)
    assert [i['id'] for i in diff['better']] == ['a'] and [i['id'] for i in diff['worse']] == ['b']
    assert [i['id'] for i in diff['same']] == ['c']
    text = to_markdown('rag', 'graph', diff)
    assert 'Better: 1. Worse: 1. Same: 1.' in text and 'missed the second hop / x' in text
