import json

from scraper.graph.global_search import (
    batches,
    format_report,
    global_sources,
    is_broad,
    parse_points,
    reduce_points,
    report_view,
)
from scraper.rag.models.fake import FakeChat


def report(i, size=10, urls=('https://x.test/a',)):
    return {
        'id': i,
        'size': size,
        'title': f'Group {i}',
        'summary': 'Tools for networking.',
        'findings': ['curl and wget fetch files'],
        'urls': list(urls),
    }


def test_broad_questions_are_told_apart_from_questions_about_one_package():
    assert is_broad('What are the main kinds of Rust crates?')
    assert is_broad('Give me an overview of the packages')
    assert is_broad('What themes appear across all the formulae?')
    assert not is_broad('What license does wget use?')
    assert not is_broad('Which formulae depend on openssl?')
    assert is_broad('What are the main kinds of Rust crates in the data?')


def test_a_word_inside_a_package_name_does_not_make_a_question_broad():
    assert not is_broad(
        'Which license covers adwaita-icon-theme, a dependency of the aravis formula?'
    )
    assert is_broad('Which themes are common in the formulae?')


def test_reports_are_split_into_a_limited_number_of_batches():
    many = [report(i) for i in range(1, 400)]
    out = batches(many)
    assert 1 < len(out) <= 5
    assert all(sum(len(format_report(r)) for r in b) <= 16000 + 500 for b in out)
    assert out[0][0]['id'] == 1  # the order of the reports is kept


def test_points_of_unknown_reports_empty_text_and_zero_scores_are_dropped():
    reply = json.dumps(
        {
            'points': [
                {'report': 1, 'text': 'good', 'score': 90},
                {'report': 2, 'text': 'not in the batch', 'score': 80},
                {'report': 1, 'text': '', 'score': 70},
                {'report': 1, 'text': 'useless', 'score': 0},
                {'report': 'x', 'text': 'bad id', 'score': 50},
                'junk',
            ]
        }
    )
    assert parse_points(reply, {1}) == [{'report': 1, 'text': 'good', 'score': 90.0}]
    assert parse_points('not json', {1}) == []


def test_reduce_keeps_the_best_points_first():
    points = [{'report': i, 'text': 't', 'score': s} for i, s in [(1, 10), (2, 90), (3, 50)]]
    assert [p['report'] for p in reduce_points(points, keep=2)] == [2, 3]


def test_global_sources_turn_points_into_citable_sources_with_pages():
    reply = json.dumps(
        {'points': [{'report': 1, 'text': 'curl and wget fetch files', 'score': 80}]}
    )
    chat = FakeChat([reply])
    sources, used = global_sources([report(1), report(2, urls=())], 'overview of tools', chat)
    assert len(sources) == 1 and len(used) == 1
    first = sources[0]
    assert first['kind'] == 'report' and first['url'] == 'https://x.test/a'
    assert 'curl and wget fetch files' in first['text']
    assert report_view(3, first)['number'] == 3


def test_a_point_of_a_report_with_no_page_is_not_used():
    reply = json.dumps({'points': [{'report': 2, 'text': 'something', 'score': 80}]})
    sources, _ = global_sources([report(2, urls=())], 'overview', FakeChat([reply]))
    assert sources == []


def test_the_cited_page_skips_a_listing_page_that_many_reports_share():
    listing = 'https://x.test/packages/'
    reports = [report(i, urls=(listing, f'https://x.test/p{i}')) for i in range(1, 7)]
    reply = json.dumps({'points': [{'report': 2, 'text': 'a camera app', 'score': 80}]})
    sources, _ = global_sources(reports, 'overview', FakeChat([reply]))
    assert sources[0]['url'] == 'https://x.test/p2'
    assert sources[0]['urls'][0] == listing  # the list of pages is left as it was


def test_a_report_whose_pages_are_all_listings_keeps_its_first_page():
    listing = 'https://x.test/packages/'
    reports = [report(i, urls=(listing,)) for i in range(1, 7)]
    reply = json.dumps({'points': [{'report': 1, 'text': 'something', 'score': 80}]})
    sources, _ = global_sources(reports, 'overview', FakeChat([reply]))
    assert sources[0]['url'] == listing
