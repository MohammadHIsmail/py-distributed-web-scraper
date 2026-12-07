import re
from urllib.parse import urlsplit

# A package page is recognised by its URL, per site. Listing and category pages are not packages.
PACKAGE_URL = {
    'homebrew': re.compile(r'/formula/[^/]+/?$'),
    'crates': re.compile(r'/crates/[^/]+/?$'),
    'fdroid': re.compile(r'/packages/[^/]+/?$'),
}
VERSION_SUFFIX = re.compile(r'\s+v?\d[\w.+-]*$')  # 'ahash v0.8.15' -> 'ahash'
JUNK_LICENSE = {'Issue Tracker', 'Website', 'Source Code', 'Changelog', 'Donate'}
REPO_HOSTS = ('github.com', 'gitlab.com', 'codeberg.org', 'bitbucket.org')
URL = re.compile(r'https?://[^\s)>\]]+')


def is_package_page(site: str, url: str) -> bool:
    pattern = PACKAGE_URL.get(site)
    return bool(pattern and pattern.search(urlsplit(url).path))


def package_name(site: str, title: str, url: str) -> str:
    if site == 'fdroid':  # the app id in the URL is the stable name
        return urlsplit(url).path.rstrip('/').split('/')[-1]
    return VERSION_SUFFIX.sub('', title).strip()


def lines_of(block: dict) -> list[str]:
    if block['type'] == 'list':
        return list(block['data'].get('items', []))
    return block['text'].split('\n') if block['text'] else []


def find_license(blocks: list[dict]) -> str | None:
    for block in blocks:
        if block['type'] not in ('paragraph', 'list'):
            continue
        for line in lines_of(block):
            match = re.match(r'\s*License\s*:\s*(\S.*)$', line)
            if match:
                return match.group(1).strip()[:200]
    return None


def find_description(blocks: list[dict]) -> str | None:
    for block in blocks:
        text = block['text'].strip()
        if block['type'] == 'paragraph' and len(text) >= 30 and not re.match(r'\w+ ?:', text):
            return text[:500]
    return None


def after_heading(blocks: list[dict], names: set[str]) -> list[dict]:
    """The blocks between a heading whose text is in `names` and the next heading."""
    out, inside = [], False
    for block in blocks:
        if block['type'] == 'heading':
            inside = block['text'].strip().casefold() in names
        elif inside:
            out.append(block)
    return out


def find_keywords(blocks: list[dict]) -> list[str]:
    for block in blocks:
        if block['type'] == 'list':  # crates keywords look like '# hash'
            items = block['data'].get('items', [])
            if items and all(i.startswith('# ') for i in items):
                return [i[2:].strip() for i in items if i[2:].strip()]
    return []


def find_categories(blocks: list[dict]) -> list[str]:
    found: list[str] = []
    for block in after_heading(blocks, {'categories'}):
        if block['type'] == 'list':
            found += [i.strip() for i in block['data'].get('items', []) if i.strip()]
    return found


def find_tags(blocks: list[dict]) -> list[str]:
    return list(dict.fromkeys(find_keywords(blocks) + find_categories(blocks)))  # no duplicates


def find_dependencies(blocks: list[dict]) -> list[str]:
    names: list[str] = []
    waiting = False  # a 'Depends on:' paragraph announces the next table (Homebrew)
    for block in blocks:
        if block['type'] == 'paragraph':
            waiting = block['text'].strip().casefold().startswith('depends on')
        elif block['type'] == 'table' and waiting:
            names += [row[0].strip() for row in block['data']['rows'] if row and row[0].strip()]
            waiting = False
        else:
            waiting = False
    for block in after_heading(blocks, {'dependencies'}):  # crates
        if block['type'] == 'table':
            names += [row[0].strip() for row in block['data']['rows'] if row and row[0].strip()]
        elif block['type'] == 'list':
            names += [i.split()[0] for i in block['data'].get('items', []) if i.strip()]
    return list(dict.fromkeys(names))


def find_repository(links: list[dict]) -> str | None:
    for link in links:
        host = urlsplit(link['target_url']).netloc.lower()
        if host.removeprefix('www.') in REPO_HOSTS:
            return link['target_url']
    return None


def find_homepage(blocks: list[dict]) -> str | None:
    for block in blocks:
        if block['type'] == 'paragraph':
            match = URL.search(block['text'])
            if match:
                return match.group(0)
    return None


# Adds the same fields to every site's pages: name, description, license, tags, dependencies,
# repository, homepage. Only real package pages get them. A value the site's own selector found is
# kept unless it is clearly not a value (a link label like 'Issue Tracker').
def derive_fields(
    site: str, url: str, title: str, blocks: list[dict], links: list[dict], fields: dict
) -> dict:
    out = dict(fields)
    if out.get('license') in JUNK_LICENSE or ':' in out.get('license', ''):
        del out['license']
    if not is_package_page(site, url):
        return out
    found = {
        'name': package_name(site, title, url),
        'description': find_description(blocks),
        'license': find_license(blocks),
        'keywords': find_keywords(blocks),
        'categories': find_categories(blocks),
        'tags': find_tags(blocks),
        'dependencies': find_dependencies(blocks),
        'repository': find_repository(links),
        'homepage': find_homepage(blocks),
    }
    for key, value in found.items():
        if value and key not in out:
            out[key] = value
        elif value and key == 'license':
            out[key] = value  # the text on the page beats a selector guess
    return out
