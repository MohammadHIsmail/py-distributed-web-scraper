from scraper.common.db import pool

CURRENT = 'JOIN document_versions v ON v.id = d.current_version_id'

QUERIES = {
    'single-fact candidates (a package with a license)': (
        f"SELECT d.site_key, d.url, v.fields->>'name' AS name, v.fields->>'license' AS license "
        f"FROM documents d {CURRENT} WHERE v.fields ? 'license' AND d.status = 'active' ORDER BY d.url LIMIT 40"
    ),
    'multi-source candidates (the same package name on two sites)': (
        f"SELECT lower(v.fields->>'name') AS name, array_agg(DISTINCT d.site_key) AS sites, "
        f'array_agg(d.url ORDER BY d.url) AS urls FROM documents d {CURRENT} '
        f"WHERE v.fields ? 'name' AND d.status = 'active' GROUP BY 1 HAVING count(DISTINCT d.site_key) > 1 LIMIT 30"
    ),
    'multi-hop candidates (A depends on B, and B has a license)': (
        f"SELECT v.fields->>'name' AS package, dep.value AS depends_on, b.fields->>'license' AS dep_license, "
        f'd.url AS package_url, bd.url AS dependency_url '
        f"FROM documents d {CURRENT}, jsonb_array_elements_text(v.fields->'dependencies') AS dep(value) "
        f"JOIN document_versions b ON lower(b.fields->>'name') = lower(dep.value) "
        f"JOIN documents bd ON bd.current_version_id = b.id WHERE d.status = 'active' LIMIT 40"
    ),
    'listing candidates (a license shared by several packages)': (
        f"SELECT v.fields->>'license' AS license, count(*) AS packages, (array_agg(d.url))[1:3] AS examples "
        f"FROM documents d {CURRENT} WHERE v.fields ? 'license' AND d.status = 'active' "
        f'GROUP BY 1 HAVING count(*) >= 3 ORDER BY 2 DESC LIMIT 15'
    ),
}


def main() -> None:
    with pool().connection() as conn:
        for title, sql in QUERIES.items():
            print(f'\n== {title} ==')
            for row in conn.execute(sql).fetchall():
                print(dict(row))


if __name__ == '__main__':
    main()
