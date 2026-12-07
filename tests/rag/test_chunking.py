from scraper.rag.chunking import approx_tokens, chunk_version


def block(kind, text='', level=None, **data):
    return {'type': kind, 'level': level, 'text': text, 'data': data}


VERSION = {
    'version_id': 7,
    'title': 'wget',
    'blocks': [
        block('heading', 'wget', 1),
        block('paragraph', 'Internet file retriever. Supports HTTP and FTP. ' * 3),
        block('heading', 'Dependencies', 2),
        block(
            'table',
            '',
            headers=['name', 'type'],
            rows=[['openssl', 'required'], ['libidn2', 'required']],
        ),
        block('heading', 'Install', 2),
        block('list', '', items=['brew install wget', 'wget --version']),
    ],
}


def test_heading_path_and_title_not_repeated():
    chunks = chunk_version(VERSION)
    assert [c.heading_path for c in chunks] == [
        ('wget',),
        ('wget', 'Dependencies'),
        ('wget', 'Install'),
    ]
    assert chunks[1].text.startswith('wget > Dependencies\n')


def test_table_rows_are_never_split():
    big = block(
        'table', '', headers=['name', 'note'], rows=[[f'pkg{i}', 'x' * 120] for i in range(40)]
    )
    chunks = chunk_version({'version_id': 1, 'title': 'T', 'blocks': [big]})
    assert len(chunks) > 1
    for i in range(40):
        row = f'name: pkg{i}; note: ' + 'x' * 120
        assert sum(row in c.text for c in chunks) == 1


def test_keys_are_stable_and_positions_count_from_zero():
    first, second = chunk_version(VERSION), chunk_version(VERSION)
    assert [c.chunk_key for c in first] == [c.chunk_key for c in second]
    assert [c.position for c in first] == [0, 1, 2]


def test_profile_b_overlaps_and_never_makes_an_overlap_only_chunk():
    para = block('paragraph', ' '.join(f'Sentence number {i} is here.' for i in range(120)))
    a = chunk_version({'version_id': 1, 'title': 'T', 'blocks': [para]}, 'A')
    b = chunk_version({'version_id': 1, 'title': 'T', 'blocks': [para]}, 'B')
    assert len(a) > len(b) >= 1
    assert all(c.text.strip() for c in a + b)


def test_empty_document_gives_no_chunks():
    assert chunk_version({'version_id': 1, 'title': 'T', 'blocks': []}) == []
    assert approx_tokens('') == 1
