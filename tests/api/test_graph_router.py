from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from scraper.api import deps
from scraper.api.routers import graph as module

# TestClient makes local calls, so sockets must be allowed
pytestmark = pytest.mark.enable_socket


class FakePool:
    def connection(self):
        return self

    def __enter__(self):
        return None

    def __exit__(self, *exc):
        return False


@pytest.fixture
def client(monkeypatch):
    app = FastAPI()
    app.include_router(module.router)
    app.dependency_overrides[deps.current_user] = lambda: {'id': 1}
    monkeypatch.setattr(module, 'get_settings', lambda: SimpleNamespace(graph_enabled=True))
    monkeypatch.setattr(module, 'pool', lambda: FakePool())
    return TestClient(app)


def test_off_unless_enabled(client, monkeypatch):
    monkeypatch.setattr(module, 'get_settings', lambda: SimpleNamespace(graph_enabled=False))
    assert client.get('/graph/nodes', params={'q': 'wget'}).status_code == 503


def test_search_passes_text_and_limit(client, monkeypatch):
    seen = {}
    monkeypatch.setattr(
        module.traverse, 'search_nodes', lambda conn, q, limit: seen.update(q=q, limit=limit) or []
    )
    assert client.get('/graph/nodes', params={'q': 'wget', 'limit': 5}).json() == {'nodes': []}
    assert seen == {'q': 'wget', 'limit': 5}
    assert client.get('/graph/nodes', params={'q': ''}).status_code == 422


def test_neighbors_checks_depth_and_edge_types(client, monkeypatch):
    seen = {}

    def fake(conn, node_id, **kwargs):
        seen.update(kwargs)
        return {'nodes': [{'id': node_id}], 'edges': [], 'truncated': False}

    monkeypatch.setattr(module.traverse, 'neighbors', fake)
    ok = client.get(
        '/graph/nodes/7/neighbors', params={'depth': 2, 'edge_types': 'DEPENDS_ON,HAS_KEYWORD'}
    )
    assert (
        ok.status_code == 200
        and seen['edge_types'] == ['DEPENDS_ON', 'HAS_KEYWORD']
        and seen['depth'] == 2
    )
    assert client.get('/graph/nodes/7/neighbors', params={'depth': 9}).status_code == 422
    assert (
        client.get('/graph/nodes/7/neighbors', params={'edge_types': 'bad type!'}).status_code
        == 422
    )


def test_missing_things_are_404(client, monkeypatch):
    monkeypatch.setattr(module.traverse, 'node_detail', lambda conn, i: None)
    monkeypatch.setattr(
        module.traverse,
        'neighbors',
        lambda conn, i, **kw: {'nodes': [], 'edges': [], 'truncated': False},
    )
    monkeypatch.setattr(module.traverse, 'edge_evidence', lambda conn, i: None)
    assert client.get('/graph/nodes/1').status_code == 404
    assert client.get('/graph/nodes/1/neighbors').status_code == 404
    assert client.get('/graph/edges/1/evidence').status_code == 404
