import time
import uuid

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from scraper.common.config import get_settings

# Argon2 is deliberately slow and salted, so a leaked password hash is expensive to crack.
hasher = PasswordHasher()
# A short lifetime limits how long a stolen token is useful. The cookie's max_age uses the same value.
TOKEN_TTL_S = 3600


# 'sub' is the user id. The role is stored too, but the API reads it again from the database on each request (see current_user).
def create_token(user_id: int, role: str) -> str:
    now = int(time.time())
    # No secrets in the claims: a JWT is signed, not encrypted. jti gives every token a unique id.
    claims = {
        'sub': str(user_id),
        'role': role,
        'iat': now,
        'exp': now + TOKEN_TTL_S,
        'jti': str(uuid.uuid4()),
    }
    return jwt.encode(claims, get_settings().jwt_secret, algorithm='HS256')


def decode_token(token: str) -> dict:
    # Fixing algorithms=['HS256'] stops a forged token from choosing its own algorithm (such as 'none').
    return jwt.decode(token, get_settings().jwt_secret, algorithms=['HS256'])


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return hasher.verify(password_hash, password)
    # A wrong password is a normal outcome and returns False; any other error still surfaces.
    except VerifyMismatchError:
        return False
