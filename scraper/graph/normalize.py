import re
import unicodedata
from urllib.parse import urlsplit

# Identifiers that mean the same license. The key is the normalized text, the value the name that is kept.
LICENSE_ALIASES = {
    'mit': 'MIT',
    'apache 2.0': 'Apache-2.0',
    'apache-2.0': 'Apache-2.0',
    'apache2': 'Apache-2.0',
    'apache 2': 'Apache-2.0',
    'bsd 2 clause': 'BSD-2-Clause',
    'bsd-2-clause': 'BSD-2-Clause',
    'bsd 3 clause': 'BSD-3-Clause',
    'bsd-3-clause': 'BSD-3-Clause',
    'isc': 'ISC',
    'mpl 2.0': 'MPL-2.0',
    'mpl-2.0': 'MPL-2.0',
    'gpl 3.0': 'GPL-3.0',
    'gpl-3.0': 'GPL-3.0',
    'gplv3': 'GPL-3.0',
    'gpl v3': 'GPL-3.0',
    'gpl 2.0': 'GPL-2.0',
    'gpl-2.0': 'GPL-2.0',
    'gplv2': 'GPL-2.0',
    'lgpl 2.1': 'LGPL-2.1',
    'lgpl-2.1': 'LGPL-2.1',
    'lgpl 3.0': 'LGPL-3.0',
    'lgpl-3.0': 'LGPL-3.0',
    'unlicense': 'Unlicense',
    'cc0 1.0': 'CC0-1.0',
    'cc0-1.0': 'CC0-1.0',
    'gnu general public v3.0 only': 'GPL-3.0-only',
    'gnu general public v3.0 or later': 'GPL-3.0-or-later',
    'gnu general public v2.0 only': 'GPL-2.0-only',
    'gnu general public v2.0 or later': 'GPL-2.0-or-later',
    'gnu affero general public v3.0 only': 'AGPL-3.0-only',
    'gnu affero general public v3.0 or later': 'AGPL-3.0-or-later',
    'gnu lesser general public v3.0 or later': 'LGPL-3.0-or-later',
    'mozilla public 2.0': 'MPL-2.0',
    'bsd 3-clause "new" or "revised"': 'BSD-3-Clause',
    'bsd 2-clause "simplified"': 'BSD-2-Clause',
    'creative commons zero v1.0 universal': 'CC0-1.0',
    'attribution assurance': 'AAL',
    'licenseref-homebrew-public-domain': 'Public-Domain',
}
LICENSE_SPLIT = re.compile(r'\s+(?:or|and)\s+|\s*[/,;]\s*', re.IGNORECASE)
EXCEPTION = re.compile(
    r'\s+with\s+[\w.\-]+', re.IGNORECASE
)  # 'Apache-2.0 WITH LLVM-exception' keeps the license
SKIP = {'licenseref-homebrew-cannot-represent'}  # Homebrew's "no SPDX id" marker, not a license


def clean(text: str) -> str:
    text = unicodedata.normalize('NFKC', text).strip().strip('\'"`')
    return ' '.join(text.split())


def _key(name: str) -> str:
    text = clean(name).casefold()
    return ' '.join(re.sub(r'\b(the|license|licence)\b', ' ', text).split())


# 'MIT License', 'mit' and 'The MIT license' all become 'mit'; known aliases map to one canonical name.
def canonical_license(name: str) -> str:
    return LICENSE_ALIASES.get(_key(name), clean(name))


# A crate can list several licenses ('MIT OR Apache-2.0', 'MIT/Apache-2.0'): one node for each.
def split_license(value: str) -> list[str]:
    whole = _key(value.strip('() '))
    if whole in LICENSE_ALIASES:  # 'GNU ... v3.0 or later' is one license, not two
        return [LICENSE_ALIASES[whole]]
    text = EXCEPTION.sub('', value).strip('() ')
    seen, out = set(), []
    for part in LICENSE_SPLIT.split(text):
        if not part.strip():
            continue
        name = canonical_license(part.strip('() '))
        if name.casefold() in SKIP or name.casefold() in seen:
            continue
        seen.add(name.casefold())
        out.append(name)
    return out


# The normalized name used to decide whether two mentions are the same entity.
def normalize_name(node_type: str, name: str) -> str:
    if node_type == 'License':
        return canonical_license(name).casefold()
    text = clean(name).casefold()
    if node_type == 'Package':
        text = re.sub(r'\s+(formula|crate|package|app)$', '', text).replace('_', '-')
    return text


# Packages are identified inside one registry, so the key starts with it: 'homebrew:wget'.
def make_key(node_type: str, name: str, registry: str | None = None) -> str:
    norm = normalize_name(node_type, name)
    return f'{registry}:{norm}' if node_type == 'Package' and registry else norm


# Letters and digits only, with a trailing plural 's' removed: the key of the looser merge rule.
# Package names keep their 's' (node and nodes are different projects), so they pass fold_plural=False.
def squeeze(text: str, fold_plural: bool = True) -> str:
    squeezed = re.sub(r'[^a-z0-9]', '', text.casefold())
    if fold_plural and len(squeezed) > 3 and squeezed.endswith('s'):
        return squeezed[:-1]
    return squeezed


# 'https://www.GitHub.com/tower-rs/tower.git/' and 'http://github.com/tower-rs/tower/issues' name one repository:
# host plus the first two path segments. A bare host or a single segment is not a repository.
def repo_key(url: str | None) -> str | None:
    if not url:
        return None
    parts = urlsplit(url.strip())
    host = parts.netloc.lower().removeprefix('www.')
    segments = [s for s in parts.path.lower().removesuffix('/').split('/') if s]
    if segments:
        segments[-1] = segments[-1].removesuffix('.git')
    if not host or len(segments) < 2:
        return None
    return f'{host}/{segments[0]}/{segments[1]}'
