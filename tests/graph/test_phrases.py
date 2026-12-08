from scraper.graph.retrieval import phrases


def test_phrases_cover_words_runs_and_hyphenated_forms():
    found = phrases('Which command line tools depend on OpenSSL?')
    assert 'openssl' in found and 'command line' in found and 'command-line' in found
    assert 'command-line-tools' in found and 'on' not in found  # one-word phrases need 3 letters
    assert len(found) == len(set(found))


def test_empty_question_gives_nothing():
    assert phrases('?!') == []
