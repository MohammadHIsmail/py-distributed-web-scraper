from scraper.crawler.common_fields import derive_fields, is_package_page, package_name


def b(kind, text='', level=None, **data):
    return {'type': kind, 'level': level, 'text': text, 'data': data}


CRATE = [
    b('heading', 'ahash v0.8.15', 1),
    b('list', '# aes\n# hash', items=['# aes', '# hash']),
    b('paragraph', 'A non-cryptographic hash function using AES-NI for high performance.'),
    b('heading', 'Categories', 2),
    b('list', '', items=['No standard library', 'Algorithms']),
]
BREW = [
    b('heading', 'wget', 1),
    b('paragraph', 'Internet file retriever. https://www.gnu.org/software/wget/'),
    b('paragraph', 'License: GPL-3.0-or-later'),
    b('paragraph', 'Depends on:'),
    b(
        'table',
        '',
        headers=['name', 'version', 'description'],
        rows=[['openssl@3', '3.4', 'TLS'], ['libidn2', '2.3', 'idn']],
    ),
]


def test_package_pages_only():
    assert is_package_page('crates', 'https://crates.io/crates/ahash')
    assert not is_package_page('crates', 'https://crates.io/categories/algorithms')
    assert not is_package_page('fdroid', 'https://f-droid.org/en/categories/games/')
    assert is_package_page('fdroid', 'https://f-droid.org/en/packages/ac.mdiq.Podcini.A/')


def test_names():
    assert package_name('crates', 'ahash v0.8.15', 'u') == 'ahash'
    assert package_name('fdroid', 'x', 'https://f-droid.org/en/packages/a.b.c/') == 'a.b.c'


def test_crate_fields():
    links = [{'target_url': 'https://github.com/tkaitchuck/ahash', 'link_text': 'x'}]
    out = derive_fields(
        'crates',
        'https://crates.io/crates/ahash',
        'ahash v0.8.15',
        CRATE,
        links,
        {'license': 'MIT OR Apache-2.0'},
    )
    assert out['name'] == 'ahash'
    assert out['keywords'] == ['aes', 'hash'] and out['categories'] == [
        'No standard library',
        'Algorithms',
    ]
    assert out['tags'] == ['aes', 'hash', 'No standard library', 'Algorithms']
    assert out['license'] == 'MIT OR Apache-2.0' and out['repository'].endswith('tkaitchuck/ahash')


def test_homebrew_fields_and_junk_license_dropped():
    out = derive_fields(
        'homebrew',
        'https://formulae.brew.sh/formula/wget',
        'wget',
        BREW,
        [],
        {'license': 'Development: Pull requests'},
    )
    assert out['license'] == 'GPL-3.0-or-later'
    assert out['dependencies'] == ['openssl@3', 'libidn2']
    assert out['homepage'].startswith('https://www.gnu.org')


def test_listing_page_gets_no_package_fields():
    out = derive_fields(
        'fdroid',
        'https://f-droid.org/en/categories/games/',
        'Games',
        BREW,
        [],
        {'license': 'Website'},
    )
    assert out == {}
