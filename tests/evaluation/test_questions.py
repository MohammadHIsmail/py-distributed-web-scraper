from pathlib import Path

from scraper.evaluation.questions import REQUIRED, fingerprint, load, validate


def make():
    items = []
    for category, count in REQUIRED.items():
        for i in range(count):
            if category == 'unanswerable':
                urls = []
            elif category == 'multi_source':
                urls = ['https://a.test/1', 'https://b.test/2']
            else:
                urls = ['https://a.test/1']
            items.append(
                {
                    'id': f'{category}-{i}',
                    'category': category,
                    'question': 'q',
                    'expected_answer': 'a',
                    'source_urls': urls,
                    'sites': ['a', 'b'] if category == 'multi_source' else ['a'],
                    'checked_on': '2026-12-01',
                }
            )
    return items


def test_valid_set_has_no_problems():
    assert validate(make()) == []


def test_each_rule_has_a_failing_case():
    items = make()
    assert any('single_fact: need 10' in p for p in validate(items[1:]))
    broken = make()
    broken[0]['id'] = broken[1]['id']
    assert any('duplicate' in p for p in validate(broken))
    broken = make()
    next(i for i in broken if i['category'] == 'unanswerable')['source_urls'] = ['https://x']
    assert any('unanswerable question has no source' in p for p in validate(broken))
    broken = make()
    next(i for i in broken if i['category'] == 'multi_source')['sites'] = ['a']
    assert any('needs two sites' in p for p in validate(broken))
    broken = make()
    del broken[0]['question']
    assert any('missing question' in p for p in validate(broken))


def test_fingerprint_changes_with_content():
    a, b = make(), make()
    b[0]['question'] = 'other'
    assert fingerprint(a) != fingerprint(b) and fingerprint(a) == fingerprint(make())


# The real file you commit must follow the rules too.
def test_the_committed_question_file_is_valid():
    path = Path('eval/questions.json')
    assert path.exists() and validate(load(path)) == []
