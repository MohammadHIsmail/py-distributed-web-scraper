from scraper.graph.normalize import repo_key


def test_one_repository_written_in_different_ways_has_one_key():
    same = [
        'https://github.com/tower-rs/tower',
        'http://www.GitHub.com/tower-rs/tower.git',
        'https://github.com/tower-rs/tower/issues',
    ]
    assert {repo_key(u) for u in same} == {'github.com/tower-rs/tower'}


def test_what_is_not_a_repository_has_no_key():
    assert repo_key(None) is None and repo_key('') is None
    assert (
        repo_key('https://github.com/') is None and repo_key('https://github.com/tower-rs') is None
    )
