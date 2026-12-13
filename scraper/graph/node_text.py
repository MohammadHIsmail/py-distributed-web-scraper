# The card of a node: a few plain sentences about it, built from what the graph already knows. It is what is
# embedded to find the starting nodes of a question by meaning (Session 18, local search), and what a community
# report is written from. No model is used, so the card of an unchanged node is always the same text.

PER_RELATION = 6  # at most this many neighbours are named per relation
DESCRIPTION_CHARS = 300

# (edge type, how the card says it), in the order they appear. Only edges that start at the node are used.
RELATIONS = (
    ('LICENSED_UNDER', 'Licensed under'),
    ('IN_CATEGORY', 'Categories'),
    ('HAS_KEYWORD', 'Keywords'),
    ('DEPENDS_ON', 'Depends on'),
)


def card_title(node: dict) -> str:
    if node['type'] == 'Package' and ':' in node['key']:
        return f'Package: {node["name"]} ({node["key"].split(":", 1)[0]})'
    return f'{node["type"]}: {node["name"]}'


# node: type, key, name, props, aliases. links: edge type -> names of the nodes it points to.
def node_text(node: dict, links: dict[str, list[str]]) -> str:
    parts = [card_title(node) + '.']
    description = ' '.join(str(node.get('props', {}).get('description') or '').split())
    if description:
        parts.append(description[:DESCRIPTION_CHARS].rstrip('. ') + '.')
    for edge_type, phrase in RELATIONS:
        names = list(dict.fromkeys(links.get(edge_type, [])))[:PER_RELATION]
        if names:
            parts.append(f'{phrase}: {", ".join(names)}.')
    aliases = [a for a in node.get('aliases', []) if a != node['name']][:PER_RELATION]
    if aliases:
        parts.append(f'Also written as: {", ".join(aliases)}.')
    return ' '.join(parts)
