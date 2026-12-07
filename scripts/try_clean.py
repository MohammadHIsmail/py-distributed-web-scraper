import sys

import yaml

from scraper.crawler.clean import clean_html

path, site_key, page_url = sys.argv[1], sys.argv[2], sys.argv[3]
with open('config/sites.yml') as handle:
    site = next(s for s in yaml.safe_load(handle)['sites'] if s['key'] == site_key)
with open(path, encoding='utf-8') as handle:
    result = clean_html(handle.read(), site.get('selectors', {}), page_url, site_key)
print('title :', result.title)
print('fields:', result.fields)
print('blocks:', [b['type'] for b in result.blocks][:25])
print('links :', len(result.links), [link['target_url'] for link in result.links[:5]])
