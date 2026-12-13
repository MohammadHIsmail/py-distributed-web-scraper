from scraper.graph.communities import best_connected, detect


def test_two_dense_groups_joined_by_one_edge_stay_two_communities():
    nodes = list(range(1, 9))
    left = [(1, 2), (1, 3), (2, 3), (3, 4), (2, 4), (1, 4)]
    right = [(5, 6), (5, 7), (6, 7), (7, 8), (6, 8), (5, 8)]
    groups = detect(nodes, left + right + [(4, 5)], min_size=3)
    assert sorted(groups) == [[1, 2, 3, 4], [5, 6, 7, 8]]


def test_small_groups_and_loose_nodes_are_left_out():
    groups = detect([1, 2, 3, 4, 5, 6], [(1, 2), (3, 4), (4, 5), (3, 5)], min_size=3)
    assert groups == [[3, 4, 5]]  # the pair (1, 2) and the loose node 6 are below min_size


def test_the_result_does_not_depend_on_the_order_of_the_input():
    nodes = list(range(1, 8))
    edges = [(1, 2), (2, 3), (1, 3), (4, 5), (5, 6), (4, 6), (6, 7), (3, 7)]
    assert detect(nodes, edges) == detect(nodes[::-1], edges[::-1])


def test_an_edge_to_a_node_that_is_not_given_is_ignored():
    assert detect([1, 2, 3], [(1, 2), (2, 3), (1, 3), (3, 99)]) == [[1, 2, 3]]


def test_biggest_group_comes_first_and_best_connected_members_are_chosen_first():
    groups = detect(
        list(range(1, 10)),
        [(1, 2), (2, 3), (1, 3), (4, 5), (5, 6), (4, 6), (6, 7), (7, 8), (8, 9), (6, 9), (7, 9)],
        min_size=3,
    )
    assert len(groups[0]) >= len(groups[-1])
    assert best_connected([3, 1, 2], {1: 5, 2: 9, 3: 5}, 2) == [2, 1]
