from urllib.parse import urlsplit

from scraper.crawler.common_fields import is_package_page

KIND = {'homebrew': 'Homebrew formula', 'crates': 'Rust crate', 'fdroid': 'F-Droid app'}
LISTS = (('Keywords', 'keywords'), ('Categories', 'categories'), ('Depends on', 'dependencies'))
MAX_LISTED = 30  # a formula can have dozens of dependencies; the card stays short
MAX_DESCRIPTION = 300


# The name a package has in its URL: 'a2ps', 'bytes', 'bim.app'. The stored name field is not used,
# because on Homebrew it holds the site title for every page.
def slug(url: str) -> str:
    return urlsplit(url).path.rstrip('/').split('/')[-1]


# A few plain lines with the page's own facts, from the fields stored in P2-1. Returns (name, lines),
# or None for a page that is not a package page or has no fields worth a card.
def card(version: dict) -> tuple[str, list[str]] | None:
    fields = version.get('fields') or {}
    site, url = version.get('site_key'), version.get('url')
    if not fields or not url or not is_package_page(site, url):
        return None
    lines = ['Kind: ' + KIND.get(site, site)]
    if fields.get('license'):
        lines.append('License: ' + str(fields['license']))
    for label, key in LISTS:
        values = fields.get(key) or []
        if values:
            lines.append(label + ': ' + ', '.join(str(v) for v in values[:MAX_LISTED]))
    if fields.get('description'):
        lines.append('Description: ' + fields['description'][:MAX_DESCRIPTION])
    return (slug(url), lines) if len(lines) > 1 else None
