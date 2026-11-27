import random
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

# Upper limit, so a site cannot make a worker wait for hours with a huge Retry-After.
MAX_RETRY_AFTER_S = 900.0


# Retry-After is either a number of seconds or an HTTP date; both become seconds, capped.
def parse_retry_after(value: str | None, now: datetime | None = None) -> float | None:
    if not value:
        return None
    value = value.strip()
    if value.isdigit():
        return min(float(value), MAX_RETRY_AFTER_S)
    try:
        when = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    now = now or datetime.now(UTC)
    return max(0.0, min((when - now).total_seconds(), MAX_RETRY_AFTER_S))


# Exponential backoff with full jitter: the ceiling doubles with each attempt up to cap, and the real
# delay is random below it, so failed jobs do not all retry at the same moment.
def backoff_delay(attempt: int, base: float, cap: float, retry_after: float | None = None) -> float:
    # When the server says how long to wait, trust that (plus up to 1 s of jitter).
    if retry_after is not None:
        return retry_after + random.uniform(0, 1.0)
    ceiling = min(cap, base * (2 ** (attempt - 1)))
    return random.uniform(0, ceiling)
