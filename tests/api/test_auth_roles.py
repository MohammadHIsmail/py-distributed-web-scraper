import time

import jwt
import pytest
from fastapi.testclient import TestClient

from scraper.api.deps import current_user
from scraper.api.main import app
from scraper.common.config import get_settings

# These tests make local HTTP calls through TestClient, so sockets must be allowed.
pytestmark = pytest.mark.enable_socket

client = TestClient(app)
VIEWER = {'id': 2, 'email': 'viewer@example.com', 'role': 'viewer'}
ADMIN = {'id': 1, 'email': 'admin@example.com', 'role': 'admin'}


@pytest.fixture(autouse=True)
# Undoes act_as() after every test, so one test's fake login cannot leak into the next.
def reset_overrides():
    yield
    app.dependency_overrides.clear()


# Skips the real login by replacing the current_user dependency with a fixed user.
def act_as(user: dict) -> None:
    app.dependency_overrides[current_user] = lambda: user


# Builds a valid token with a chosen lifetime in seconds (negative means already expired).
def token(expires_in: int) -> str:
    claims = {'sub': '1', 'role': 'admin', 'exp': int(time.time()) + expires_in}
    return jwt.encode(claims, get_settings().jwt_secret, algorithm='HS256')


# Three ways to fail authentication, all answered with 401: no token, a malformed token, an expired token.
def test_no_credentials_means_401():
    assert client.get('/crawls').status_code == 401


def test_garbage_token_means_401():
    assert client.get('/crawls', headers={'Authorization': 'Bearer nonsense'}).status_code == 401


def test_expired_token_means_401():
    assert (
        client.get('/crawls', headers={'Authorization': 'Bearer ' + token(-60)}).status_code == 401
    )


# A token signed with another secret must be rejected: the signature is what proves the token is ours.
def test_token_signed_with_another_secret_means_401():
    forged = jwt.encode(
        {'sub': '1', 'exp': int(time.time()) + 60},
        'another-secret-another-secret-12345',
        algorithm='HS256',
    )
    assert client.get('/crawls', headers={'Authorization': 'Bearer ' + forged}).status_code == 401


# Role checks: a viewer is logged in but not allowed, so the answer is 403, not 401.
def test_viewer_cannot_start_a_crawl():
    act_as(VIEWER)
    assert client.post('/crawls', json={'site_key': 's', 'mode': 'full'}).status_code == 403


# Both listing and retrying dead-letter jobs are admin only.
def test_viewer_cannot_use_the_dead_letter_queue():
    act_as(VIEWER)
    assert client.get('/dlq').status_code == 403
    assert client.post('/dlq/1/retry').status_code == 403


# start_crawl is replaced by a fake, so the test checks only the HTTP layer, not a real crawl.
def test_admin_can_start_a_crawl(monkeypatch):
    monkeypatch.setattr(
        'scraper.api.routers.crawls.start_crawl', lambda site, mode, user_id: 'crawl-1'
    )
    act_as(ADMIN)
    response = client.post('/crawls', json={'site_key': 's', 'mode': 'full'})
    assert response.status_code == 202
    assert response.json() == {'id': 'crawl-1'}


# Validation rejects a mode other than 'full' or 'incremental' with 422 before the route runs.
def test_unknown_crawl_mode_is_rejected():
    act_as(ADMIN)
    assert client.post('/crawls', json={'site_key': 's', 'mode': 'sideways'}).status_code == 422


# /health needs no login and must still answer 200 with 'degraded' when the database and Redis fail.
def test_health_is_public_and_reports_degraded_without_services(monkeypatch):
    def unavailable():
        raise RuntimeError('service down')

    monkeypatch.setattr('scraper.api.routers.health.pool', unavailable)
    monkeypatch.setattr('scraper.api.routers.health.redis_client', unavailable)
    monkeypatch.setattr('scraper.api.routers.health.queue_depth', lambda: None)
    response = client.get('/health')
    assert response.status_code == 200
    assert response.json()['status'] == 'degraded'


# Re-queueing a crawl is admin only; the service call is replaced, so this checks the HTTP layer.
CRAWL = '00000000-0000-0000-0000-000000000001'


def test_viewer_cannot_requeue_a_crawl():
    act_as(VIEWER)
    assert client.post(f'/crawls/{CRAWL}/requeue').status_code == 403


def test_admin_can_requeue_a_crawl_and_an_unknown_crawl_is_404(monkeypatch):
    act_as(ADMIN)
    monkeypatch.setattr('scraper.api.routers.crawls.requeue_stale', lambda crawl_id, secs: 3)
    response = client.post(f'/crawls/{CRAWL}/requeue?stale_after_s=60')
    assert response.status_code == 200 and response.json() == {'requeued': 3}
    monkeypatch.setattr('scraper.api.routers.crawls.requeue_stale', lambda crawl_id, secs: None)
    assert client.post(f'/crawls/{CRAWL}/requeue').status_code == 404
    assert client.post(f'/crawls/{CRAWL}/requeue?stale_after_s=-1').status_code == 422
