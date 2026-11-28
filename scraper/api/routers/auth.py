from fastapi import APIRouter, Depends, HTTPException, Response

from scraper.api.auth import TOKEN_TTL_S, create_token
from scraper.api.deps import current_user
from scraper.api.schemas import Credentials
from scraper.api.services.login import InvalidCredentials, TooManyAttempts, authenticate
from scraper.common.config import get_settings

router = APIRouter(tags=['auth'])


def authenticated_user(creds: Credentials) -> dict:
    # turns the login service's errors into HTTP answers; the rules themselves live in the service
    try:
        return authenticate(creds.email, creds.password)
    except TooManyAttempts as exc:
        raise HTTPException(
            status_code=429, detail='Too many login attempts, try again in a minute'
        ) from exc
    except InvalidCredentials as exc:
        raise HTTPException(status_code=401, detail='Invalid email or password') from exc


# Browser login: the token goes into an HTTP-only cookie, so scripts on the page can never read it.
@router.post('/auth/login')
def login(creds: Credentials, response: Response) -> dict:
    user = authenticated_user(creds)
    # samesite='strict' stops other sites from making the browser send this cookie (CSRF protection).
    response.set_cookie(
        'access_token',
        create_token(user['id'], user['role']),
        httponly=True,
        secure=get_settings().cookie_secure,
        samesite='strict',
        max_age=TOKEN_TTL_S,
        path='/',
    )
    return {'email': user['email'], 'role': user['role']}


# Same check, but the token is returned in the body for API clients such as curl.
@router.post('/auth/token')
def token(creds: Credentials) -> dict:
    user = authenticated_user(creds)
    return {'access_token': create_token(user['id'], user['role']), 'token_type': 'bearer'}


# The cookie is HTTP-only, so only the server can clear it.
@router.post('/auth/logout')
def logout(response: Response) -> dict:
    response.delete_cookie('access_token', path='/')
    return {'ok': True}


# The UI calls this on load to learn whether it is logged in (a 401 means show the login page).
@router.get('/auth/me')
def me(user: dict = Depends(current_user)) -> dict:
    return {'email': user['email'], 'role': user['role']}
