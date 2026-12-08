from scraper.common.db import pool

SQL = """
SELECT d.site_key,
  count(*) AS documents,
  count(*) FILTER (WHERE v.fields ? 'name') AS package_pages,
  count(*) FILTER (WHERE v.fields ? 'name' AND v.fields ? 'license') AS with_license,
  count(*) FILTER (WHERE v.fields ? 'license' AND NOT v.fields ? 'name') AS license_without_name,
  count(*) FILTER (WHERE v.fields ? 'name' AND jsonb_array_length(coalesce(v.fields->'dependencies', '[]'::jsonb)) > 0) AS with_dependencies,
  count(*) FILTER (WHERE v.fields ? 'name' AND jsonb_array_length(coalesce(v.fields->'keywords', '[]'::jsonb)) > 0) AS with_keywords,
  count(*) FILTER (WHERE v.fields ? 'name' AND jsonb_array_length(coalesce(v.fields->'categories', '[]'::jsonb)) > 0) AS with_categories
FROM documents d JOIN document_versions v ON v.id = d.current_version_id
WHERE d.status = 'active'
GROUP BY d.site_key
HAVING count(*) FILTER (WHERE v.fields ? 'name') > 0
ORDER BY d.site_key
"""


def main() -> None:
    with pool().connection() as conn:
        for row in conn.execute(SQL).fetchall():
            print(dict(row))


if __name__ == '__main__':
    main()
