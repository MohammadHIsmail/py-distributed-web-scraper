import hashlib
import json
from dataclasses import dataclass, field

from bs4 import BeautifulSoup, NavigableString, Tag

from scraper.crawler.common_fields import derive_fields
from scraper.crawler.urlnorm import normalize_url

# Navigation, ads and scripts are not content; they are removed before blocks are extracted.
BOILERPLATE_TAGS = [
    'script',
    'style',
    'noscript',
    'template',
    'iframe',
    'svg',
    'nav',
    'footer',
    'aside',
    'form',
]
DEFAULT_REMOVE = [
    '.ads',
    '.advert',
    '.advertisement',
    '.ad-banner',
    '.sponsored',
    '.cookie-banner',
    '[id^=google_ads]',
    '[aria-label=advertisement]',
]
BLOCK_TAGS = ['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'ul', 'ol', 'table', 'pre', 'blockquote']
CONTAINER_TAGS = {'ul', 'ol', 'table', 'pre', 'blockquote'}


@dataclass
class CleanResult:
    title: str
    blocks: list[dict]
    body_text: str
    fields: dict
    links: list[dict]
    content_hash: str = ''
    meta: dict = field(default_factory=dict)


def text_of(node) -> str:
    return ' '.join(node.get_text(' ', strip=True).split())


def labeled_value(scope, label: str) -> str | None:
    # finds the text that starts with the label, returns what follows it
    node = scope.find(string=lambda s: bool(s) and s.strip().startswith(label))
    if node is None:
        return None
    rest = node.strip()[len(label) :].lstrip(' :').strip()
    if rest:
        return rest
    sibling = node.parent.next_sibling
    while isinstance(sibling, NavigableString) and not sibling.strip():
        sibling = sibling.next_sibling
    if sibling is None:
        return None
    value = text_of(sibling) if isinstance(sibling, Tag) else ' '.join(str(sibling).split())
    return value or None


def parse_table(table: Tag) -> dict:
    headers: list[str] = []
    rows: list[list[str]] = []
    for tr in table.find_all('tr'):
        cells = tr.find_all(['th', 'td'])
        values = [text_of(c) for c in cells]
        if not values:
            continue
        if not headers and all(c.name == 'th' for c in cells):
            headers = values
        else:
            rows.append(values)
    return {'headers': headers, 'rows': rows}


# Walks the cleaned page in order and turns it into typed blocks: heading, paragraph, list, table, code.
def extract_blocks(root: Tag) -> list[dict]:
    blocks: list[dict] = []
    for el in root.find_all(BLOCK_TAGS):
        if any(
            isinstance(p, Tag) and p is not root and p.name in CONTAINER_TAGS for p in el.parents
        ):
            continue  # nested inside a list, table, code or quote that is already captured
        if el.name.startswith('h') and len(el.name) == 2:
            text = text_of(el)
            if text:
                blocks.append(
                    {'type': 'heading', 'level': int(el.name[1]), 'text': text, 'data': {}}
                )
        elif el.name in ('p', 'blockquote'):
            text = text_of(el)
            if text:
                blocks.append({'type': 'paragraph', 'level': None, 'text': text, 'data': {}})
        elif el.name in ('ul', 'ol'):
            items = [text_of(li) for li in el.find_all('li', recursive=False)]
            items = [i for i in items if i]
            if items:
                blocks.append(
                    {
                        'type': 'list',
                        'level': None,
                        'text': '\n'.join(items),
                        'data': {'ordered': el.name == 'ol', 'items': items},
                    }
                )
        elif el.name == 'table':
            data = parse_table(el)
            if data['rows'] or data['headers']:
                caption = el.find('caption')
                blocks.append(
                    {
                        'type': 'table',
                        'level': None,
                        'text': text_of(caption) if caption else '',
                        'data': data,
                    }
                )
        elif el.name == 'pre':
            text = el.get_text().strip('\n')
            if text.strip():
                blocks.append({'type': 'code', 'level': None, 'text': text, 'data': {}})
    return blocks


# All block text joined into one plain string, used for full-text search.
def body_text_of(blocks: list[dict]) -> str:
    parts = []
    for b in blocks:
        if b['type'] == 'table':
            parts.append(b['text'])
            parts += [' | '.join(row) for row in b['data']['rows']]
        else:
            parts.append(b['text'])
    return '\n'.join(p for p in parts if p)


# Normalizes every href and drops duplicates (same target and text), skipping #anchors and non-web schemes.
def extract_links(scope, base_url: str) -> list[dict]:
    links, seen = [], set()
    for a in scope.find_all('a', href=True):
        href = a['href'].strip()
        if not href or href.startswith('#'):
            continue
        try:
            target = normalize_url(href, base=base_url)
        except ValueError:
            continue  # mailto:, javascript:, tel: and similar
        key = (target, text_of(a))
        if key not in seen:
            seen.add(key)
            links.append({'target_url': target, 'link_text': key[1]})
    return links


# The hash covers only the meaningful content, with sorted keys, so cosmetic changes (spacing, ads,
# markup) do not create a new version.
def canonical_hash(title: str, blocks: list[dict], fields: dict) -> str:
    canonical = json.dumps(
        {'title': title, 'blocks': blocks, 'fields': fields},
        sort_keys=True,
        ensure_ascii=False,
        separators=(',', ':'),
    )
    return hashlib.sha256(canonical.encode('utf-8')).hexdigest()


# Turns raw HTML into a CleanResult: title, typed blocks, extra fields, links and a content hash.
# What counts as main content comes from each site's selectors in sites.yaml.
def clean_html(html: str, selectors: dict, base_url: str, site: str = '') -> CleanResult:
    soup = BeautifulSoup(html, 'lxml')
    # Prefer the site's configured main-content selector, falling back to <body>.
    root = (
        (soup.select_one(selectors['main']) if selectors.get('main') else None) or soup.body or soup
    )
    title_node = soup.select_one(selectors['title']) if selectors.get('title') else None
    title = text_of(title_node) if title_node else (text_of(soup.title) if soup.title else '')
    fields = {}
    # Extra fields come from a CSS selector, or from a 'Label: value' pair when the spec has a label.
    for name, spec in (selectors.get('fields') or {}).items():
        if isinstance(spec, dict):
            value = labeled_value(soup, spec['label'])
        else:
            node = soup.select_one(spec)
            value = text_of(node) if node is not None else None
        if value:
            fields[name] = value
    link_scope = root if selectors.get('links_from', 'main') == 'main' else soup
    links = extract_links(link_scope, base_url)  # before boilerplate is removed
    # Boilerplate is removed only now, after the links were collected.
    for tag in root.find_all(BOILERPLATE_TAGS):
        tag.decompose()
    for css in DEFAULT_REMOVE + list(selectors.get('remove') or []):
        for node in root.select(css):
            node.decompose()
    blocks = extract_blocks(root)
    fields = derive_fields(site, base_url, title, blocks, links, fields)
    result = CleanResult(title, blocks, body_text_of(blocks), fields, links)
    result.content_hash = canonical_hash(title, blocks, fields)
    return result
