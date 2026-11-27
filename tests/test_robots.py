from pathlib import Path

from scraper.crawler.robots import crawl_delay, is_allowed, rules_from_response

# The user agent carries a contact address, so a site owner can reach whoever runs the crawler.
UA = 'UniScraperBot/1.0 (+mailto:you@example.edu)'
FIXTURES = Path(__file__).parent / 'fixtures' / 'robots'


# Parses a sample robots.txt from tests/fixtures/robots the same way the crawler does.
def load(name: str = 'disallow_some.txt'):
    return rules_from_response(200, (FIXTURES / name).read_text())


def test_allows_normal_paths():
    assert is_allowed(load(), 'https://e.com/docs/page', UA)


def test_blocks_disallowed_prefix():
    assert not is_allowed(load(), 'https://e.com/private/secret.html', UA)
    assert not is_allowed(load(), 'https://e.com/search?q=x', UA)


# When Allow and Disallow both match, the longest (most specific) rule wins, as in the robots standard.
def test_longest_match_allow_wins():
    assert is_allowed(load(), 'https://e.com/private/public-note.html', UA)


def test_crawl_delay_is_read():
    assert crawl_delay(load(), UA) == 5.0


# 404 means no rules (allow all); a server error means unknown (disallow all, the safe default).
def test_missing_robots_allows_everything():
    assert is_allowed(rules_from_response(404, ''), 'https://e.com/anything', UA)


def test_unreachable_robots_blocks_everything():
    assert not is_allowed(rules_from_response(503, ''), 'https://e.com/anything', UA)


# Rules written for other named bots (such as Googlebot) must not apply to our crawler.
def test_named_bot_groups_do_not_apply_to_us():
    assert is_allowed(load('fdroid_like.txt'), 'https://f-droid.org/en/packages/', UA)


def test_a_robots_file_without_rules_allows_everything():
    assert is_allowed(
        rules_from_response(200, 'Sitemap: https://formulae.brew.sh/sitemap.xml'),
        'https://formulae.brew.sh/formula/wget',
        UA,
    )
