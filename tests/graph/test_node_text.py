from scraper.graph.node_text import card_title, node_text

WGET = {
    'type': 'Package',
    'key': 'homebrew:wget',
    'name': 'wget',
    'props': {'description': 'Internet file retriever'},
    'aliases': ['wget formula'],
}


def test_a_package_card_names_the_registry_description_and_neighbours():
    text = node_text(
        WGET, {'LICENSED_UNDER': ['GPL-3.0'], 'DEPENDS_ON': ['openssl', 'libidn2', 'openssl']}
    )
    assert text.startswith('Package: wget (homebrew). Internet file retriever.')
    assert 'Licensed under: GPL-3.0.' in text
    assert 'Depends on: openssl, libidn2.' in text  # a repeat is named once
    assert 'Also written as: wget formula.' in text


def test_the_card_is_the_same_text_every_time_and_other_nodes_have_short_cards():
    links = {'IN_CATEGORY': ['Command line utilities']}
    assert node_text(WGET, links) == node_text(WGET, links)
    mit = {'type': 'License', 'key': 'mit', 'name': 'MIT', 'props': {}, 'aliases': []}
    assert node_text(mit, {}) == 'License: MIT.'
    assert card_title(mit) == 'License: MIT'


def test_long_lists_and_descriptions_are_cut():
    node = {**WGET, 'props': {'description': 'x' * 1000}}
    text = node_text(node, {'DEPENDS_ON': [f'dep{i}' for i in range(20)]})
    assert 'dep5' in text and 'dep6' not in text
    assert len(text) < 450
