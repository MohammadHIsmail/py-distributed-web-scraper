import jwt
from fastapi import Depends, HTTPException, Request

from scraper.api.auth import decode_token
from scraper.common.db import pool


# FastAPI dependency: a protected route declares it and receives the logged-in user, or a 401.
def current_user(request: Request) -> dict:
    # The browser UI sends the HTTP-only cookie; curl and scripts can send a Bearer header instead.
    token = request.cookies.get('access_token')
    if not token:
        header = request.headers.get('authorization', '')
        if header.lower().startswith('bearer '):
            token = header[7:]
    if not token:
        raise HTTPException(status_code=401, detail='Not authenticated')
    try:
        claims = decode_token(token)  # verifies signature and expiry
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail='Invalid or expired token') from exc
    # The user is looked up on every request, so a deleted user's token stops working immediately.
    with pool().connection() as conn:
        user = conn.execute(
            'SELECT id, email, role FROM users WHERE id = %s', (int(claims['sub']),)
        ).fetchone()
    if user is None:
        raise HTTPException(status_code=401, detail='Unknown user')
    return user


# Builds on current_user: 401 when not logged in, 403 when logged in without the admin role.
def require_admin(user: dict = Depends(current_user)) -> dict:
    if user['role'] != 'admin':
        raise HTTPException(status_code=403, detail='Admin role required')
    return user
