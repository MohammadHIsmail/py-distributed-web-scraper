from scraper.rag.retrieval import name_words


def test_the_word_that_names_the_page_is_kept():
    assert name_words('What license does the Homebrew formula for a2ps use?') == ['a2ps']
    assert name_words('Under what terms is the bytes crate published?') == ['bytes']


def test_names_keep_their_punctuation():
    words = name_words('Which license applies to clap_derive and openssl@3?')
    assert 'clap_derive' in words and 'openssl@3' in words
    assert 'which' not in words and 'and' not in words


def test_order_is_kept_and_repeats_are_dropped():
    assert name_words('ant, which the abcl formula lists')[:2] == ['ant', 'abcl']
    assert name_words('a2ps A2PS a2ps.') == ['a2ps']


def test_a_question_without_a_name_gives_nothing():
    assert name_words('What is the license of the formula?') == []
