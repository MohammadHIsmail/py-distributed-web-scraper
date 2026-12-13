from collections import Counter
from itertools import groupby

MAX_FACTS = 25
# Edges that share one evidence quote are told as one fact; at most this many relations in one of them.
MAX_MERGED = 30
# An edge's node with more links than this counts as a hub (the same idea as HUB_DEGREE in retrieval.py).
HUB_EDGES = 50

# How each relation reads in a sentence. The model gets facts as sentences, each with its evidence quote.
RELATION = {
    'LICENSED_UNDER': 'is licensed under',
    'DEPENDS_ON': 'depends on',
    'HAS_KEYWORD': 'has the keyword',
    'IN_CATEGORY': 'is in the category',
    'AVAILABLE_ON': 'is available on',
    'SAME_PROJECT_AS': 'is the same project as',
    'LINKS_TO': 'links to',
}


# 'wget (homebrew)' for a package, the plain name for everything else.
def label(node: dict) -> str:
    if node['type'] == 'Package' and ':' in node['key']:
        return f'{node["name"]} ({node["key"].split(":", 1)[0]})'
    return node['name']


# Joins the subgraphs found around several starting nodes into one. A node keeps its smallest depth.
def merge_subgraphs(parts: list[dict]) -> dict:
    nodes: dict[int, dict] = {}
    edges: dict[int, dict] = {}
    for part in parts:
        for node in part['nodes']:
            old = nodes.get(node['id'])
            if old is None or node['depth'] < old['depth']:
                nodes[node['id']] = node
        for edge in part['edges']:
            edges.setdefault(edge['id'], edge)
    return {
        'nodes': sorted(nodes.values(), key=lambda n: (n['depth'], n['id'])),
        'edges': list(edges.values()),
        'truncated': any(p.get('truncated') for p in parts),
    }


# The walk from a seed the question did not name (a package the retrieved chunks are about), moved `steps`
# further from the question: its nodes count as that much farther away, so the facts around a package the
# question names come first. A node the walk from a named seed also reaches keeps its smaller depth when
# the parts are joined.
def push_back(part: dict, steps: int = 1) -> dict:
    return {**part, 'nodes': [{**n, 'depth': n['depth'] + steps} for n in part['nodes']]}


# Turns the edges of a subgraph into numbered-source material for the answer step: one sentence per edge,
# nearest to the question first, each with the quote that is its evidence and the URL of the page.
# An edge with no evidence is never shown (it cannot be cited).
def fact_sources(subgraph: dict, limit: int = MAX_FACTS) -> list[dict]:
    nodes = {n['id']: n for n in subgraph['nodes']}
    degree: Counter = Counter()
    for e in subgraph['edges']:
        degree[e['src']] += 1
        degree[e['dst']] += 1

    # Nearest first. At the same depth, the edges of hubs come last, and among hubs the smaller one first,
    # so a rare name in the question (Unlicense) is not crowded out by a common one (MIT).
    # Ordinary nodes keep the order of their edge ids.
    def order(e):
        near = min((e['src'], e['dst']), key=lambda n: (nodes[n]['depth'], degree[n]))
        hub = degree[near] > HUB_EDGES
        return (nodes[near]['depth'], hub, degree[near] if hub else 0, e['id'])

    ranked = sorted(
        (e for e in subgraph['edges'] if e['evidence'] and e['src'] in nodes and e['dst'] in nodes),
        key=order,
    )

    # The registry of the package an edge is about ('' when it has none).
    def registry(e):
        for n in (e['src'], e['dst']):
            if nodes[n]['type'] == 'Package':
                return nodes[n]['key'].split(':', 1)[0]
        return ''

    # The facts of one hub (MIT: 430 links) are taken one registry at a time, so 25 facts cover formulae,
    # crates and apps, not only the registry with the lowest ids. Ordinary nodes keep their order.
    def spread(group):
        queues: dict[str, list] = {}
        for e in group:
            queues.setdefault(registry(e), []).append(e)
        out = []
        while any(queues.values()):
            out += [q.pop(0) for q in queues.values() if q]
        return out

    ordered = []
    for key, group in groupby(ranked, key=lambda e: order(e)[:3]):
        batch = list(group)
        ordered += spread(batch) if key[1] else batch
    ranked = ordered
    # Edges made from one page field share their quote: 'Depends on: a, b, c' is the evidence of three edges.
    # They are told as one fact, so the long quote is sent once and takes one place of the limit. Each relation
    # stays its own sentence, so a claim can still quote any one of them.
    groups: list[list[dict]] = []
    open_group: dict[tuple, list[dict]] = {}
    for edge in ranked:
        proof = edge['evidence'][0]
        key = (
            edge['type'],
            edge['src'],
            edge['props'].get('kind'),
            proof['url'],
            proof['span'],
            edge.get('strength'),
        )
        group = open_group.get(key)
        if group is None or len(group) >= MAX_MERGED:
            group = open_group[key] = []
            groups.append(group)
        group.append(edge)
    facts = []
    for group in groups[:limit]:
        first = group[0]
        proof = first['evidence'][0]
        sentences = []
        for edge in group:
            kind = edge['props'].get('kind')
            sentence = (
                f'{label(nodes[edge["src"]])} {RELATION[edge["type"]]} {label(nodes[edge["dst"]])}'
            )
            sentences.append(sentence + (f' ({kind} dependency).' if kind else '.'))
        text = ' '.join(sentences)
        strength = first.get('strength')
        # A relation the model found carries its own rating (1 to 10); one made from a page field is exact.
        if strength:
            text += f' The model rated how clearly the page states this {strength}/10.'
        proofs = [p for edge in group for p in edge['evidence']]
        facts.append(
            {
                'id': f'edge:{first["id"]}',
                'kind': 'fact',
                'edge_id': first['id'],
                'edge_ids': [edge['id'] for edge in group],
                'strength': strength,
                'url': proof['url'],
                'urls': list(dict.fromkeys(p['url'] for p in proofs)),
                # the chunks the evidence was found in, so the chunks behind a fact can be sent with it
                'chunk_ids': list(
                    dict.fromkeys(p['chunk_id'] for p in proofs if p.get('chunk_id'))
                ),
                'text': f'{text} Evidence on the page: "{proof["span"]}"',
            }
        )
    return facts


# What the API and the UI see of a fact. The number matches the citation number in the answer.
def fact_view(number: int, fact: dict) -> dict:
    return {
        'number': number,
        'kind': 'fact',
        'edge_id': fact['edge_id'],
        'edge_ids': fact.get('edge_ids', [fact['edge_id']]),
        'strength': fact.get('strength'),
        'url': fact['url'],
        'urls': fact['urls'],
        'text': fact['text'],
    }


# Every page behind the material shown to the model: used by the evaluation to see what was retrieved.
def source_urls(material: list[dict]) -> list[str]:
    urls: list[str] = []
    for item in material:
        urls.extend(item['urls'] if item.get('kind') in ('fact', 'report') else [item['url']])
    return list(dict.fromkeys(urls))


# The small version of a subgraph that is stored with the answer and drawn by the UI.
def slim(subgraph: dict) -> dict:
    return {
        'nodes': [{k: n[k] for k in ('id', 'type', 'name', 'depth')} for n in subgraph['nodes']],
        'edges': [
            {
                **{k: e[k] for k in ('id', 'type', 'src', 'dst', 'props')},
                **({'strength': e['strength']} if e.get('strength') else {}),
            }
            for e in subgraph['edges']
        ],
        'truncated': subgraph.get('truncated', False),
    }
