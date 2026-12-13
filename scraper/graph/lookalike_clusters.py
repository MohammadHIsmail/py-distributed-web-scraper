from difflib import SequenceMatcher

from scraper.rag.citations import AnswerFormatError, parse_answer

MAX_CLUSTER = 6  # a bigger group is a chain of loose resemblances, not one thing: it is not sent
MIN_LENGTH = 4  # two short names ('cli', 'cl') look alike by chance
THRESHOLD = 0.8


# Groups of nodes of the same type whose names look alike after the rules have run (Session 18, entity
# resolution, final resort). `nodes` are dicts with id, type and squeezed (the letters and digits of the name).
# Names are compared inside blocks that share a type and their first three letters, so a thousand keywords
# are not compared with each other. Only types where the name is free text come in, never Package.
# Returns groups of 2 to MAX_CLUSTER ids, the biggest first.
def find_clusters(nodes: list[dict], threshold: float = THRESHOLD) -> list[list[int]]:
    blocks: dict[tuple[str, str], list[dict]] = {}
    for node in nodes:
        if len(node['squeezed']) >= MIN_LENGTH:
            blocks.setdefault((node['type'], node['squeezed'][:3]), []).append(node)
    parent = {n['id']: n['id'] for n in nodes}

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for block in blocks.values():
        for i, a in enumerate(block):
            for b in block[i + 1 :]:
                if a['squeezed'] != b['squeezed']:
                    if SequenceMatcher(None, a['squeezed'], b['squeezed']).ratio() >= threshold:
                        low, high = sorted((find(a['id']), find(b['id'])))
                        parent[high] = low
    groups: dict[int, list[int]] = {}
    for node in sorted(nodes, key=lambda n: n['id']):
        groups.setdefault(find(node['id']), []).append(node['id'])
    found = [g for g in groups.values() if 2 <= len(g) <= MAX_CLUSTER]
    return sorted(found, key=lambda g: (-len(g), g[0]))


# What the model decided, checked: a merge is kept only when every id belongs to the same group that was sent,
# the node to keep is not in the list to merge, and nothing is merged twice. Anything else is dropped,
# because over-merging makes a link that is not real (Session 18, 6.2).
def parse_merges(text: str, clusters: list[list[int]]) -> list[dict]:
    try:
        raw = parse_answer(text)
    except AnswerFormatError:
        return []
    merges, used = [], set()
    for item in raw.get('merges') if isinstance(raw.get('merges'), list) else []:
        if not isinstance(item, dict) or not isinstance(item.get('merge'), list):
            continue
        try:
            keep = int(item.get('keep'))
            drop = [int(i) for i in item['merge']]
        except (TypeError, ValueError):
            continue
        group = next((c for c in clusters if keep in c), None)
        if group is None or not drop or keep in drop or any(i not in group for i in drop):
            continue
        if keep in used or any(i in used for i in drop):
            continue
        used.update([keep, *drop])
        merges.append({'keep': keep, 'merge': drop, 'reason': str(item.get('reason') or '')[:200]})
    return merges
