from scraper.graph.from_fields import facts_from_fields

CHUNKS = [
    {'id': 1, 'text': 'wget > Overview\nInternet file retriever. License: MIT OR Apache-2.0'},
    {'id': 2, 'text': 'wget > Dependencies\nopenssl required'},
]
FIELDS = {
    'name': 'wget',
    'license': 'MIT OR Apache-2.0',
    'keywords': ['downloader'],
    'categories': ['net'],
    'dependencies': ['openssl'],
    'description': 'Retriever',
}


def pairs(items, *keys):
    return {tuple(i[k] for k in keys) for i in items}


def test_fields_become_nodes_and_edges_with_their_chunk():
    facts = facts_from_fields(
        'homebrew', FIELDS, CHUNKS, url='https://formulae.brew.sh/formula/wget'
    )
    assert pairs(facts['edges'], 'type', 'dst') == {
        ('AVAILABLE_ON', 'homebrew'),
        ('LICENSED_UNDER', 'MIT'),
        ('LICENSED_UNDER', 'Apache-2.0'),
        ('HAS_KEYWORD', 'downloader'),
        ('IN_CATEGORY', 'net'),
        ('DEPENDS_ON', 'openssl'),
    }
    dependency = next(e for e in facts['edges'] if e['type'] == 'DEPENDS_ON')
    assert dependency['chunk_id'] == 2
    assert next(n for n in facts['nodes'] if n['type'] == 'Package' and n['name'] == 'wget')[
        'props'
    ] == {'description': 'Retriever'}


def test_page_without_a_package_name_gives_nothing():
    assert facts_from_fields('fdroid', {'license': 'MIT'}, CHUNKS) == {'nodes': [], 'edges': []}


def test_no_chunks_means_no_chunk_id_but_still_facts():
    facts = facts_from_fields('crates', {'name': 'serde'}, [])
    assert facts['nodes'][0]['chunk_id'] is None


def test_homebrew_name_comes_from_the_url_not_the_stored_field():
    fields = {**FIELDS, 'name': 'Homebrew Formulae'}
    facts = facts_from_fields(
        'homebrew', fields, CHUNKS, url='https://formulae.brew.sh/formula/wget'
    )
    assert next(e for e in facts['edges'] if e['type'] == 'AVAILABLE_ON')['src'] == 'wget'


def test_homebrew_index_page_gives_nothing():
    index = 'https://formulae.brew.sh/formula/'
    assert facts_from_fields('homebrew', {'name': 'Homebrew Formulae'}, CHUNKS, url=index) == {
        'nodes': [],
        'edges': [],
    }
