import json
from dataclasses import dataclass
from urllib.parse import urlsplit

from protego import Protego


# What robots.txt says for one site, small enough to cache in Redis as JSON.
@dataclass(frozen=True)
class RobotsRules:
    kind: str  # 'allow_all', 'disallow_all' or 'parsed'
    text: str = ''


# robots.txt rules match on the product name only ('MyBot/1.0' becomes 'MyBot').
def product_token(user_agent: str) -> str:
    return user_agent.split('/')[0].strip()


# What the status of robots.txt means: 2xx = follow the file, 4xx = no restrictions, anything else
# (5xx, errors) = treat everything as disallowed, the safe choice.
def rules_from_response(status_code: int, text: str) -> RobotsRules:
    if 200 <= status_code < 300:
        return RobotsRules('parsed', text)
    if 400 <= status_code < 500:
        return RobotsRules('allow_all')
    return RobotsRules('disallow_all')


def is_allowed(rules: RobotsRules, url: str, user_agent: str) -> bool:
    if rules.kind == 'allow_all':
        return True
    if rules.kind == 'disallow_all':
        return False
    return Protego.parse(rules.text).can_fetch(url, product_token(user_agent))


# The Crawl-delay the site asks for, if any; the pipeline slows down to match it.
def crawl_delay(rules: RobotsRules, user_agent: str) -> float | None:
    if rules.kind != 'parsed':
        return None
    delay = Protego.parse(rules.text).crawl_delay(product_token(user_agent))
    return float(delay) if delay else None


class RobotsChecker:
    def __init__(self, redis, fetch_robots, user_agent: str, ttl_s: int):
        self.redis, self.fetch_robots = redis, fetch_robots
        self.user_agent, self.ttl_s = user_agent, ttl_s

    def rules_for(self, url: str) -> RobotsRules:
        parts = urlsplit(url)
        origin = f'{parts.scheme}://{parts.netloc}'
        key = f'robots:{origin}'
        # Cached per origin in Redis, so all workers share one robots.txt fetch per TTL.
        cached = self.redis.get(key)
        if cached:
            data = json.loads(cached)
            return RobotsRules(data['kind'], data['text'])
        status, text = self.fetch_robots(origin + '/robots.txt')  # rate limited fetch
        rules = rules_from_response(status, text)
        # A failed robots.txt is cached for only 5 minutes, so a temporary outage does not block the site for long.
        ttl = 300 if rules.kind == 'disallow_all' else self.ttl_s
        self.redis.set(key, json.dumps({'kind': rules.kind, 'text': rules.text}), ex=ttl)
        return rules

    def allowed(self, url: str) -> bool:
        return is_allowed(self.rules_for(url), url, self.user_agent)
