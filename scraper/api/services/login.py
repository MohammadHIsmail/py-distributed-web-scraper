from scraper.api.auth import verify_password
from scraper.common.db import pool
from scraper.common.redis_client import redis_client

# Counted per email in Redis (not in memory), so the limit holds across several API instances.
MAX_ATTEMPTS_PER_MINUTE = 5


# The router turns these into HTTP 429 and 401; the service itself knows nothing about HTTP.
class TooManyAttempts(Exception):
    pass


class InvalidCredentials(Exception):
    pass


# Returns the full user row on success; the router builds the token from it.
def authenticate(email: str, password: str) -> dict:
    r = redis_client()
    key = f'login:{email.lower()}'
    # Fixed one-minute window: the first attempt starts a 60 s timer and the counter disappears when it ends.
    if r.incr(key) == 1:
        r.expire(key, 60)
    # Attempts are counted before the password is checked, so guessing is limited whatever the guess is.
    if int(r.get(key)) > MAX_ATTEMPTS_PER_MINUTE:
        raise TooManyAttempts()
    with pool().connection() as conn:
        user = conn.execute('SELECT * FROM users WHERE email = %s', (email,)).fetchone()
    if user is None or not verify_password(user['password_hash'], password):
        raise InvalidCredentials()  # the same error for an unknown email and a wrong password
    return user
