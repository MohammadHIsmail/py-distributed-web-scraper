import random
import time

# Token bucket as a Lua script: it runs atomically inside Redis, so every worker shares one bucket
# without races. KEYS[1] = bucket key, ARGV[1] = capacity (burst), ARGV[2] = refill rate (tokens/s).
# Returns the seconds the caller must wait (0 means go now). Redis's own clock is used, so workers
# with different clocks agree.
LUA_TOKEN_BUCKET = """
local t = redis.call('TIME')
local now = tonumber(t[1]) + tonumber(t[2]) / 1000000
local capacity = tonumber(ARGV[1])
local rate = tonumber(ARGV[2])
local data = redis.call('HMGET', KEYS[1], 'tokens', 'ts')
local tokens = tonumber(data[1])
local ts = tonumber(data[2])
if tokens == nil then
  tokens = capacity
  ts = now
end
-- Refill for the time since the last call, never above the capacity.
tokens = math.min(capacity, tokens + (now - ts) * rate)
-- Spend one token if there is one, otherwise report how long until the next one.
local wait = 0
if tokens >= 1 then
  tokens = tokens - 1
else
  wait = (1 - tokens) / rate
end
redis.call('HSET', KEYS[1], 'tokens', tostring(tokens), 'ts', tostring(now))
redis.call('EXPIRE', KEYS[1], 3600)
return tostring(wait)
"""


# Raised when a worker would have to wait longer than max_wait_s. The task then gives its job back and
# retries after `wait` seconds, so the worker can serve another site in the meantime.
class RateLimitTimeout(Exception):
    def __init__(self, host: str, wait: float):
        super().__init__(f'rate limit for {host} is busy, next request in {wait:.1f}s')
        self.wait = wait


# One token bucket per host, stored in Redis, so all worker processes obey the same limit.
class DomainRateLimiter:
    def __init__(self, redis):
        self.redis = redis
        self.script = redis.register_script(LUA_TOKEN_BUCKET)

    def pause(self, host: str, seconds: float) -> None:
        # called after a 429 or 503: all workers stop hitting this host
        self.redis.set(f'pause:{host}', '1', px=int(seconds * 1000))

    def acquire(self, host: str, rps: float, burst: int = 1, max_wait_s: float = 120.0) -> None:
        # Sleep until one request to this host is allowed; give up after max_wait_s.
        deadline = time.monotonic() + max_wait_s
        while True:
            # A pause set after a 429 or 503 wins over the bucket: wait it out first.
            paused_ms = self.redis.pttl(f'pause:{host}')
            if paused_ms and paused_ms > 0:
                wait = paused_ms / 1000
            else:
                wait = float(self.script(keys=[f'rl:{host}'], args=[burst, rps]))
                if wait <= 0:
                    return
            if time.monotonic() + wait > deadline:
                raise RateLimitTimeout(host, wait)
            # Tiny random jitter so workers that waited together do not wake in lockstep.
            time.sleep(wait + random.uniform(0, 0.05))
