from scraper.rag.cache import text_key, to_literal


def test_key_changes_with_model_dimension_and_text():
    base = text_key('m', 1024, 'hello')
    assert base == text_key('m', 1024, 'hello')
    assert (
        len(
            {
                base,
                text_key('m2', 1024, 'hello'),
                text_key('m', 256, 'hello'),
                text_key('m', 1024, 'hi'),
            }
        )
        == 4
    )


def test_vector_literal_format():
    assert to_literal([0.5, 1.0, -2.25]) == '[0.5,1,-2.25]'
