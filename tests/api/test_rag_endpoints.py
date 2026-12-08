import pytest
from fastapi.testclient import TestClient

from scraper.api.deps import current_user
from scraper.api.main import app
from scraper.common.config import get_settings
from scraper.rag import requests as qa

# TestClient makes local calls, so sockets must be allowed (same as tests/api/test_auth_roles.py).
pytestmark = pytest.mark.enable_socket

DONE = {
    'id': 'r1',
    'kind': 'ask',
    'question': 'q',
    'options': {},
    'status': 'done',
    'error': None,
    'result': {'answered': True, 'answer': 'x[1]', 'claims': [], 'sources': []},
}


@pytest.fixture
def client(monkeypatch):
    app.dependency_overrides[current_user] = lambda: {
        'id': 1,
        'email': 'v@x.test',
        'role': 'viewer',
    }
    monkeypatch.setattr(get_settings(), 'rag_enabled', True)
    monkeypatch.setattr(get_settings(), 'graph_enabled', False)
    monkeypatch.setattr(qa, 'create', lambda *a, **k: 'r1')
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_done_request_is_200_with_the_result(client, monkeypatch):
    monkeypatch.setattr(qa, 'wait_for', lambda *a, **k: DONE)
    reply = client.post('/ask', json={'question': 'what is wget?'})
    assert reply.status_code == 200 and reply.json()['answer'] == 'x[1]'


def test_slow_request_is_202_and_can_be_polled(client, monkeypatch):
    queued = {**DONE, 'status': 'queued', 'result': None}
    monkeypatch.setattr(qa, 'wait_for', lambda *a, **k: queued)
    assert client.post('/ask', json={'question': 'what is wget?'}).status_code == 202
    monkeypatch.setattr(qa, 'get', lambda rid: DONE)
    assert client.get('/ask/r1').status_code == 200


def test_failed_request_is_502(client, monkeypatch):
    monkeypatch.setattr(
        qa, 'wait_for', lambda *a, **k: {**DONE, 'status': 'failed', 'error': 'boom'}
    )
    assert client.post('/ask', json={'question': 'what is wget?'}).status_code == 502


def test_validation_and_switches(client, monkeypatch):
    assert client.post('/ask', json={'question': 'x'}).status_code == 422  # too short
    assert (
        client.post('/ask', json={'question': 'what is wget?', 'mode': 'graph'}).status_code == 400
    )
    monkeypatch.setattr(get_settings(), 'rag_enabled', False)
    assert client.post('/ask', json={'question': 'what is wget?'}).status_code == 503


def test_unknown_request_is_404(client, monkeypatch):
    monkeypatch.setattr(qa, 'get', lambda rid: None)
    assert client.get('/ask/nope').status_code == 404


def test_search_requires_login():
    assert TestClient(app).get('/search/hybrid', params={'q': 'wget'}).status_code == 401
