DEFAULT_K = 60


# Reciprocal rank fusion: an item scores 1 / (k + rank) in each list that contains it, and the scores
# add up. Only ranks matter, so keyword scores and vector distances never need to be compared.
# Ties are broken by the item id, so the result is always the same for the same input.
def rrf(rankings: list[list[str]], k: int = DEFAULT_K) -> list[tuple[str, float]]:
    scores: dict[str, float] = {}
    for ranking in rankings:
        seen: set[str] = set()
        for rank, item in enumerate(ranking, start=1):
            if item in seen:  # an item repeated inside one list counts once
                continue
            seen.add(item)
            scores[item] = scores.get(item, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda pair: (-pair[1], pair[0]))
