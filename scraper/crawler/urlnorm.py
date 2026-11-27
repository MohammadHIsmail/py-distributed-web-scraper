import hashlib
import posixpath
from urllib.parse import parse_qsl, quote, unquote, urlencode, urljoin, urlsplit, urlunsplit

# Tracking parameters change the URL but not the page, so they are dropped to avoid duplicate documents.
TRACKING_PREFIXES = ('utm_',)
TRACKING_NAMES = {'fbclid', 'gclid', 'mc_cid', 'mc_eid'}
PATH_SAFE = "!$&'()*+,;=:@-._~"


# Resolves '.' and '..', fixes '//' and re-encodes every segment the same way. A trailing slash is kept
# because some sites treat /a and /a/ as different pages.
def _clean_path(path: str) -> str:
    if not path:
        return '/'
    trailing = path.endswith('/') and len(path) > 1
    normalized = posixpath.normpath(path)
    if normalized.startswith('//'):
        normalized = '/' + normalized.lstrip('/')
    segments = [quote(unquote(seg), safe=PATH_SAFE) for seg in normalized.split('/')]
    result = '/'.join(segments)
    if not result.startswith('/'):
        result = '/' + result
    if trailing and not result.endswith('/'):
        result += '/'
    return result


# Turns any link into one canonical form, so the same page is never queued under two spellings.
# Raises ValueError for links that cannot be crawled (mailto:, javascript:, no host).
def normalize_url(url: str, base: str | None = None) -> str:
    raw = urljoin(base, url.strip()) if base else url.strip()
    parts = urlsplit(raw)
    scheme = parts.scheme.lower()
    if scheme not in ('http', 'https'):
        raise ValueError(f'unsupported scheme: {scheme}')
    if not parts.hostname:
        raise ValueError('missing host')
    try:
        # Lower-case and IDNA-encode the host so Unicode domains compare equal; drop a trailing dot.
        host = parts.hostname.lower().rstrip('.').encode('idna').decode('ascii')
    except UnicodeError as exc:
        raise ValueError('invalid host') from exc
    # The default port is dropped, so http://x:80 and http://x are the same URL.
    port = parts.port
    default_port = 80 if scheme == 'http' else 443
    netloc = host if port in (None, default_port) else f'{host}:{port}'
    # Sorted query parameters make ?a=1&b=2 and ?b=2&a=1 the same URL. The #fragment is dropped too.
    pairs = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if not k.lower().startswith(TRACKING_PREFIXES) and k.lower() not in TRACKING_NAMES
    ]
    return urlunsplit((scheme, netloc, _clean_path(parts.path), urlencode(sorted(pairs)), ''))


# Fixed-length key for the crawl_urls table and the Redis seen set, instead of long URLs.
def url_hash(url: str) -> str:
    return hashlib.sha256(url.encode('utf-8')).hexdigest()
