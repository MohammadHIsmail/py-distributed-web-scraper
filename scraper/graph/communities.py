# Session 18, step 5: community detection is graph math, not a model. The handbook names Leiden; this is the
# first phase of Louvain, the method Leiden improves on: every node starts alone and moves to the neighbouring
# group that raises modularity most (the number of its links into the group, minus what chance alone would give),
# until no move helps. One level only, as the handbook advises to start. A plain "take the most common
# neighbour label" rule was tried first and merged two dense groups joined by a single link.
# It is deterministic: nodes are visited in id order and ties go to the smaller group id, so the same graph
# always gives the same communities.
# `nodes` are the ids to group; `edges` are pairs of ids (a repeat counts twice); an edge to a node not in
# `nodes` is ignored. Groups smaller than `min_size` are dropped. The result is the groups, biggest first,
# members sorted.
def detect(
    nodes: list[int], edges: list[tuple[int, int]], *, min_size: int = 3, max_rounds: int = 30
) -> list[list[int]]:
    neighbours: dict[int, list[int]] = {n: [] for n in nodes}
    for a, b in edges:
        if a != b and a in neighbours and b in neighbours:
            neighbours[a].append(b)
            neighbours[b].append(a)
    two_m = sum(len(v) for v in neighbours.values())
    order = sorted(neighbours)
    group = {n: n for n in order}
    total = {n: len(neighbours[n]) for n in order}  # the sum of the degrees in each group
    if two_m:
        for _ in range(max_rounds):
            moved = False
            for n in order:
                if not neighbours[n]:
                    continue
                k = len(neighbours[n])
                links: dict[int, int] = {}
                for m in neighbours[n]:
                    links[group[m]] = links.get(group[m], 0) + 1
                home = group[n]
                total[home] -= k  # take the node out, then ask where it fits best
                links.setdefault(home, 0)

                def gain(g: int, k: int = k, links: dict[int, int] = links) -> float:
                    return links[g] - total[g] * k / two_m

                best = max(sorted(links), key=lambda g: (gain(g), -g))
                if gain(best) <= gain(home) + 1e-12:
                    best = home  # stay unless another group is really better
                total[best] += k
                if best != home:
                    group[n] = best
                    moved = True
            if not moved:
                break
    groups: dict[int, list[int]] = {}
    for n in order:
        groups.setdefault(group[n], []).append(n)
    found = [sorted(g) for g in groups.values() if len(g) >= min_size]
    return sorted(found, key=lambda g: (-len(g), g[0]))


# The members a report is written from: the best connected ones first, at most `cap`, ties by id.
def best_connected(members: list[int], degree: dict[int, int], cap: int) -> list[int]:
    return sorted(members, key=lambda n: (-degree.get(n, 0), n))[:cap]
