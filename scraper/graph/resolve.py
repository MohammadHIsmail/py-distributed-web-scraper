from scraper.graph import store
from scraper.graph.normalize import canonical_license, clean, make_key, normalize_name, squeeze


# Returns the id of the node a name stands for, creating it only when no rule matches.
# Rules, in order (see graph/ontology.md):
#   1. exact alias   : this spelling was already merged into a node
#   2. normalized key: same normalized name ('Wget Formula' = 'wget', 'MIT License' = 'MIT')
#   3. loose         : same letters and digits, ignoring case, punctuation and a plural 's'
#                      (never the plural for Package, and a Package only matches inside its own registry)
# A merge made by rule 2 with another spelling, or by rule 3, is written to kg_merge_log and the new
# spelling is kept as an alias, so rule 1 finds it next time.
def resolve_node(conn, node_type: str, name: str, registry: str, source_url: str) -> int:
    name = clean(name)
    is_package = node_type == 'Package'
    prefix = f'{registry}:' if is_package else None
    key = make_key(node_type, name, registry)
    squeezed = squeeze(normalize_name(node_type, name), fold_plural=not is_package)

    found = store.find_by_alias(conn, node_type, name, prefix)
    if found:
        return found['id']
    found = store.find_by_key(conn, node_type, key)
    if found:
        if found['name'] != name:
            store.add_alias(conn, found['id'], name)
            store.log_merge(conn, found['id'], name, 'key', source_url)
        return found['id']
    found = store.find_by_squeezed(conn, node_type, squeezed, prefix)
    if found:
        store.add_alias(conn, found['id'], name)
        store.log_merge(conn, found['id'], name, 'loose', source_url)
        return found['id']
    shown = canonical_license(name) if node_type == 'License' else name
    return store.insert_node(conn, node_type, key, shown, squeezed, {})
