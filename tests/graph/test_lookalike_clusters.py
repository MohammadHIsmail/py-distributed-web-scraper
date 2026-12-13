import json

from scraper.graph.lookalike_clusters import find_clusters, parse_merges


def node(i, type_, squeezed):
    return {'id': i, 'type': type_, 'squeezed': squeezed}


def test_names_that_look_alike_are_grouped_by_type_and_unlike_ones_are_not():
    nodes = [
        node(1, 'Keyword', 'commandlinetool'),
        node(2, 'Keyword', 'commandlinetools2'),
        node(3, 'Keyword', 'parser'),
        node(4, 'Category', 'commandlinetool'),  # another type: never grouped with the keywords
        node(5, 'Keyword', 'cli'),
        node(6, 'Keyword', 'cly'),  # too short to be compared
    ]
    assert find_clusters(nodes) == [[1, 2]]


def test_a_chain_of_resemblances_that_is_too_long_is_not_sent():
    names = [f'networkingtool{c}' for c in 'abcdefgh']
    assert find_clusters([node(i, 'Keyword', n) for i, n in enumerate(names, 1)]) == []


def reply(*merges):
    return json.dumps({'merges': list(merges)})


def test_a_merge_is_kept_only_inside_the_group_that_was_sent():
    groups = [[1, 2], [7, 8, 9]]
    good = {'keep': 1, 'merge': [2], 'reason': 'same word'}
    assert parse_merges(reply(good), groups) == [{'keep': 1, 'merge': [2], 'reason': 'same word'}]
    across = {'keep': 1, 'merge': [8]}  # two different groups
    unknown = {'keep': 99, 'merge': [2]}
    itself = {'keep': 1, 'merge': [1]}
    empty = {'keep': 1, 'merge': []}
    assert parse_merges(reply(across, unknown, itself, empty, 'junk'), groups) == []


def test_a_node_is_merged_at_most_once_and_bad_replies_give_nothing():
    groups = [[7, 8, 9]]
    first = {'keep': 7, 'merge': [8]}
    second = {'keep': 9, 'merge': [8]}  # 8 is already taken
    assert [m['merge'] for m in parse_merges(reply(first, second), groups)] == [[8]]
    assert parse_merges('not json', groups) == []
    assert parse_merges(json.dumps({'merges': 'x'}), groups) == []
