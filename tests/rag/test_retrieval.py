from scraper.rag.fusion import rrf
from scraper.rag.retrieval import interleave, or_query, target_sites

SITES = [
    {'key': 'homebrew', 'name': 'Homebrew'},
    {'key': 'crates', 'name': 'crates.io'},
    {'key': 'fdroid', 'name': 'F-Droid'},
]


def test_rrf_orders_by_combined_rank_and_breaks_ties_by_id():
    ranked = rrf([['a', 'b', 'c'], ['b', 'a', 'd']])
    assert [i for i, _ in ranked] == ['a', 'b', 'c', 'd']
    assert rrf([]) == [] and rrf([[], []]) == []
    assert rrf([['x', 'x']]) == [('x', 1 / 61)]


def test_or_query_keeps_only_safe_words():
    assert (
        or_query("What's the license of openssl@3?")
        == 'What | s | the | license | of | openssl | 3'
    )
    assert or_query('!!!') == ''


def test_two_named_sites_are_searched_separately():
    q = 'Compare the license of wget on Homebrew and F-Droid'
    assert target_sites(q, SITES) == ['homebrew', 'fdroid']


def test_a_comparison_word_searches_every_site():
    assert target_sites('Which packages differ in license?', SITES) == [
        'homebrew',
        'crates',
        'fdroid',
    ]


def test_plain_question_is_one_search():
    assert target_sites('What is the license of wget?', SITES) == []
    assert target_sites('Tell me about Homebrew wget', SITES) == []


def test_interleave_alternates_and_dedupes():
    a, b = [{'id': 1}, {'id': 2}], [{'id': 3}, {'id': 1}]
    assert [x['id'] for x in interleave([a, b], 10)] == [1, 3, 2]
