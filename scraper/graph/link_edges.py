from scraper.common.db import pool
from scraper.graph import store
from scraper.graph.from_fields import package_name
from scraper.graph.resolve import resolve_node

# Pairs of current pages where the first links to the second, using the links of the very fetch that
# produced the current version (so a link removed from the page is gone from here too). The package names
# are worked out in Python with package_name(), the rule the fields pass uses: a Homebrew name comes
# from the URL, and a listing page has none.
SQL = """
SELECT sd.id AS src_doc, sv.version_number AS src_version, sd.url AS src_url, sd.site_key AS src_site,
       sv.fields AS src_fields, td.url AS dst_url, td.site_key AS dst_site, tv.fields AS dst_fields,
       l.link_text
FROM document_versions sv
JOIN documents sd ON sd.current_version_id = sv.id AND sd.status = 'active'
JOIN links l ON l.fetch_id = sv.fetch_id
JOIN pages tp ON tp.url_hash = l.target_url_hash
JOIN documents td ON td.page_id = tp.id AND td.status = 'active' AND td.id <> sd.id
JOIN document_versions tv ON tv.id = td.current_version_id
ORDER BY sd.id, l.position
"""


# One row per pair of packages, with src_name and dst_name added. A page without a package name is dropped,
# and so are a page linking to itself and the same pair linked twice.
def named_pairs(rows: list[dict]) -> list[dict]:
    seen: set[tuple] = set()
    out = []
    for row in rows:
        src_name = package_name(row['src_site'], row['src_fields'] or {}, row['src_url'])
        dst_name = package_name(row['dst_site'], row['dst_fields'] or {}, row['dst_url'])
        if not src_name or not dst_name:
            continue
        src = (row['src_site'], src_name.strip().casefold())
        dst = (row['dst_site'], dst_name.strip().casefold())
        if src == dst or (src, dst) in seen:
            continue
        seen.add((src, dst))
        out.append({**row, 'src_name': src_name, 'dst_name': dst_name})
    return out


def link_pages(conn) -> int:
    rows = named_pairs(conn.execute(SQL).fetchall())
    for row in rows:
        src = resolve_node(conn, 'Package', row['src_name'], row['src_site'], row['src_url'])
        dst = resolve_node(conn, 'Package', row['dst_name'], row['dst_site'], row['src_url'])
        if src == dst:  # two spellings of one package, as apply.py also skips
            continue
        quote = (row['link_text'] or '').strip() or row['dst_url']
        edge = store.upsert_edge(conn, 'LINKS_TO', src, dst, {})
        common = dict(
            document_id=row['src_doc'],
            document_version=row['src_version'],
            chunk_id=None,
            source_url=row['src_url'],
        )
        store.add_evidence(conn, edge_id=edge, span=quote, **common)
        store.add_evidence(conn, node_id=src, span=row['src_name'], **common)
        store.add_evidence(conn, node_id=dst, span=quote, **common)
    return len(rows)


def main() -> None:
    with pool().connection() as conn:
        print(f'{link_pages(conn)} package links written')


if __name__ == '__main__':
    main()
