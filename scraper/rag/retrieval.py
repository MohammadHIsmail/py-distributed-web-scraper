import re

from scraper.rag.cache import to_literal
from scraper.rag.fusion import rrf

CANDIDATES = 30  # how many results each of the two searches contributes before fusion
COMPARE = re.compile(
    r'\b(compare|comparison|versus|vs|both|differ\w*|difference|between|same|common)\b', re.I
)


def squeeze(text: str) -> str:
    return re.sub(r'[^a-z0-9]', '', text.casefold())


# Turns a question into a keyword query where any word may match ('wget | license | gpl').
# Only letters and digits survive, so the text can never break the tsquery syntax.
def or_query(question: str) -> str:
    return ' | '.join(dict.fromkeys(re.findall(r'[A-Za-z0-9_]+', question)))


# Which sites should be searched separately? Two or more sites named in the question, or a comparison
# word when several sites exist. Otherwise one search over everything.
def target_sites(question: str, sites: list[dict]) -> list[str]:
    flat = squeeze(question)
    named = [s['key'] for s in sites if squeeze(s['key']) in flat or squeeze(s['name']) in flat]
    if len(named) >= 2:
        return named
    if len(sites) >= 2 and COMPARE.search(question):
        return [s['key'] for s in sites]
    return []


def interleave(lists: list[list[dict]], k: int) -> list[dict]:
    out, seen = [], set()
    for rank in range(max((len(x) for x in lists), default=0)):
        for items in lists:
            if rank < len(items) and items[rank]['id'] not in seen:
                seen.add(items[rank]['id'])
                out.append(items[rank])
    return out[:k]


CURRENT = (
    'JOIN documents d ON d.id = c.document_id AND d.current_version_id = c.document_version_id'
)

# Page-name match (optional, used from P2-19): the words of a question that could be the name of a page.
NAME_WORD = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.@+-]*')
NAME_LIMIT = 10
STOP = set(
    'the and for what which who how does did are was were with from that this use uses used under than any all '
    'list name one both same between is of to in on by at or as it do be an a license licence version latest '
    'current stable formula formulae crate crates package packages app apps homebrew rust released published '
    'terms filed categories category keyword keywords depends dependency dependencies'.split()
)


# 'What license does the Homebrew formula for a2ps use?' -> ['a2ps']. Words that only belong to the question
# or to the site are dropped, because a page could have any word as its name.
def name_words(question: str) -> list[str]:
    words = (w.rstrip('.-+').lower() for w in NAME_WORD.findall(question))
    return list(dict.fromkeys(w for w in words if len(w) >= 2 and w not in STOP))


NAME_SQL = (
    f'SELECT c.id FROM chunks c {CURRENT} WHERE c.profile = %s '
    'AND (%s::text IS NULL OR c.site_key = %s) AND c.position < 2 '
    "AND lower(substring(rtrim(c.url, '/') from '[^/]+$')) = ANY(%s) "
    'ORDER BY c.position, c.id LIMIT %s'
)


# Keyword search and vector search, each filtered to the current versions (and one site if asked),
# merged with reciprocal rank fusion.
def hybrid(
    conn, question: str, qvec: list[float], *, profile='A', site=None, k=10, rrf_k=60, names=False
) -> list[dict]:
    words = or_query(question)
    keyword = []
    if words:
        keyword = conn.execute(
            f'SELECT c.id FROM chunks c {CURRENT} WHERE c.profile = %s '
            'AND (%s::text IS NULL OR c.site_key = %s) '
            "AND c.search_tsv @@ to_tsquery('english', %s) "
            "ORDER BY ts_rank_cd(c.search_tsv, to_tsquery('english', %s)) DESC, c.id LIMIT %s",
            (profile, site, site, words, words, CANDIDATES),
        ).fetchall()
    vector = conn.execute(
        f'SELECT c.id FROM chunks c {CURRENT} WHERE c.profile = %s '
        'AND (%s::text IS NULL OR c.site_key = %s) AND c.embedding IS NOT NULL '
        'ORDER BY c.embedding <=> %s::vector, c.id LIMIT %s',
        (profile, site, site, to_literal(qvec), CANDIDATES),
    ).fetchall()
    kw_rank = {str(r['id']): i for i, r in enumerate(keyword, 1)}
    vec_rank = {str(r['id']): i for i, r in enumerate(vector, 1)}
    name_rank = {}
    if names and (
        candidates := name_words(question)
    ):  # pages whose last URL part is a word of the question
        found = conn.execute(NAME_SQL, (profile, site, site, candidates, NAME_LIMIT)).fetchall()
        name_rank = {str(r['id']): i for i, r in enumerate(found, 1)}
    lists = [list(kw_rank), list(vec_rank)] + ([list(name_rank)] if name_rank else [])
    fused = rrf(lists, rrf_k)[:k]
    if not fused:
        return []
    rows = {
        r['id']: r
        for r in conn.execute(
            'SELECT c.id, c.url, c.site_key, c.heading_path, c.text, c.document_id, c.document_version, '
            'v.crawled_at AS fetched_at '  # when this version of the page was fetched (traceability)
            'FROM chunks c JOIN document_versions v ON v.id = c.document_version_id '
            'WHERE c.id = ANY(%s)',
            ([int(i) for i, _ in fused],),
        ).fetchall()
    }
    return [
        {
            **rows[int(i)],
            'score': score,
            'keyword_rank': kw_rank.get(i),
            'vector_rank': vec_rank.get(i),
            'name_rank': name_rank.get(i),
        }
        for i, score in fused
    ]


# The entry point used by the API and the QA worker.
def retrieve(
    conn, question: str, qvec: list[float], *, profile='A', site=None, k=10, rrf_k=60, names=False
) -> list[dict]:
    if site:
        return hybrid(
            conn, question, qvec, profile=profile, site=site, k=k, rrf_k=rrf_k, names=names
        )
    sites = conn.execute(
        'SELECT s.key, s.name FROM sites s WHERE EXISTS (SELECT 1 FROM chunks c '
        'WHERE c.site_key = s.key AND c.profile = %s)',
        (profile,),
    ).fetchall()
    targets = target_sites(question, sites)
    if not targets:
        return hybrid(conn, question, qvec, profile=profile, k=k, rrf_k=rrf_k, names=names)
    per_site = max(2, -(-k // len(targets)))  # ceiling division, at least two per site
    lists = [
        hybrid(conn, question, qvec, profile=profile, site=t, k=per_site, rrf_k=rrf_k, names=names)
        for t in targets
    ]
    return interleave(lists, k)
