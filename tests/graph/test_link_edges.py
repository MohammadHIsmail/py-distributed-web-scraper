from scraper.graph.link_edges import named_pairs

BREW = 'https://formulae.brew.sh/formula/'


def row(
    src_url, dst_url, src_site='homebrew', dst_site='homebrew', src_fields=None, dst_fields=None
):
    return {
        'src_site': src_site,
        'src_url': src_url,
        'src_fields': src_fields or {},
        'dst_site': dst_site,
        'dst_url': dst_url,
        'dst_fields': dst_fields or {},
    }


def test_homebrew_names_come_from_the_url():
    out = named_pairs([row(BREW + 'wget', BREW + 'openssl@3')])
    assert [(r['src_name'], r['dst_name']) for r in out] == [('wget', 'openssl@3')]


def test_pages_without_a_package_name_are_skipped():
    rows = [
        row(BREW + 'wget', BREW),
        row(BREW + 'wget', 'https://crates.io/crates/x', dst_site='crates'),
    ]
    assert named_pairs(rows) == []


def test_duplicates_and_self_links_are_dropped_but_other_registries_are_kept():
    crate = {'name': 'openssl'}
    rows = [
        row(BREW + 'wget', BREW + 'openssl'),
        row(BREW + 'wget', BREW + 'OpenSSL'),
        row(BREW + 'wget', BREW + 'wget'),
        row(BREW + 'wget', 'https://crates.io/crates/openssl', dst_site='crates', dst_fields=crate),
    ]
    assert [(r['dst_site'], r['dst_name']) for r in named_pairs(rows)] == [
        ('homebrew', 'openssl'),
        ('crates', 'openssl'),
    ]
