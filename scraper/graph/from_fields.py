from scraper.graph.normalize import split_license


# The chunk that contains `needle`, so the evidence points at the right text. Falls back to the first chunk.
def find_chunk_id(chunks: list[dict], needle: str) -> int | None:
    low = needle.casefold()
    for chunk in chunks:
        if low in chunk['text'].casefold():
            return chunk['id']
    return chunks[0]['id'] if chunks else None


# Homebrew's stored 'name' field is the same on every page, so its formula name comes from the URL.
def package_name(site_key: str, fields: dict, url: str) -> str | None:
    if site_key == 'homebrew':
        slug = url.rstrip('/').rsplit('/', 1)[-1] if url else ''
        return slug if slug and slug != 'formula' else None  # no formula name: the index page
    return fields.get('name')


# Builds nodes and edges from the clean fields of P2-1. No model is involved, so this part is exact and free.
# Output items look like the validated model output, plus the id of the chunk that holds their evidence.
# Only a page with a package name gets anything: listing pages produce no graph facts.
def facts_from_fields(site_key: str, fields: dict, chunks: list[dict], url: str = '') -> dict:
    name = package_name(site_key, fields, url)
    if not name:
        return {'nodes': [], 'edges': []}
    nodes: list[dict] = []
    edges: list[dict] = []

    def node(node_type: str, label: str, span: str, props: dict | None = None) -> None:
        nodes.append(
            {
                'type': node_type,
                'name': label,
                'props': props or {},
                'span': span,
                'chunk_id': find_chunk_id(chunks, span),
            }
        )

    def edge(edge_type: str, dst: str, span: str, props: dict | None = None) -> None:
        edges.append(
            {
                'type': edge_type,
                'src': name,
                'dst': dst,
                'props': props or {},
                'span': span,
                'chunk_id': find_chunk_id(chunks, span),
            }
        )

    package_props = {
        k: fields[k] for k in ('description', 'homepage', 'repository') if fields.get(k)
    }
    node('Package', name, name, package_props)
    node('Registry', site_key, site_key)
    edge('AVAILABLE_ON', site_key, name)
    if fields.get('license'):
        for license_name in split_license(fields['license']):
            node('License', license_name, fields['license'])
            edge('LICENSED_UNDER', license_name, fields['license'])
    for keyword in fields.get('keywords') or []:
        node('Keyword', keyword, keyword)
        edge('HAS_KEYWORD', keyword, keyword)
    for category in fields.get('categories') or []:
        node('Category', category, category)
        edge('IN_CATEGORY', category, category)
    for dependency in fields.get('dependencies') or []:
        node('Package', dependency, dependency)
        edge('DEPENDS_ON', dependency, dependency)
    return {'nodes': nodes, 'edges': edges}
