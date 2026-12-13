import pytest

from scraper.common.config import get_settings
from scraper.common.db import pool
from scraper.graph import embed_nodes, store
from scraper.graph.retrieval import seeds
from scraper.rag.models.fake import FakeEmbedder


@pytest.fixture(autouse=True)
def no_broker(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, 'rag_enabled', False)
    monkeypatch.setattr(settings, 'graph_enabled', False)
    monkeypatch.setattr(settings, 'chat_provider', 'fake')
    monkeypatch.setattr(
        settings, 'embed_provider', 'fake'
    )  # .env may say openai: never spend in a test


def package(conn, registry, name, description=''):
    return store.insert_node(
        conn,
        'Package',
        f'{registry}:{name}',
        name,
        name,
        {'description': description} if description else {},
    )


def test_cards_are_embedded_once_and_a_question_finds_its_node_by_meaning():
    with pool().connection() as conn:
        wget = package(conn, 'homebrew', 'wget', 'Retrieve files from the web, a file downloader')
        package(conn, 'crates', 'serde', 'Serialization framework for structs')
        registry = store.insert_node(conn, 'Registry', 'homebrew', 'homebrew', 'homebrew', {})
    first = embed_nodes.run(yes=True)
    assert first['embedded'] == 2 and first['tokens'] > 0  # the Registry node has no card
    assert embed_nodes.run(yes=True)['to_embed'] == 0  # nothing is new, nothing is paid
    qvec = FakeEmbedder().embed(['a file downloader'])[0][0]  # the first vector of the pair
    with pool().connection() as conn:
        assert seeds(conn, 'a file downloader', [], qvec=qvec, vector_seeds=1) == [wget]
        assert seeds(conn, 'a file downloader', []) == []  # without vectors the name is all it has
        assert registry not in seeds(conn, 'registry', [], qvec=qvec, vector_seeds=5)


def test_the_estimate_alone_sends_nothing():
    with pool().connection() as conn:
        package(conn, 'crates', 'serde', 'Serialization framework')
    out = embed_nodes.run(yes=False)
    assert out['to_embed'] == 1
    with pool().connection() as conn:
        assert conn.execute('SELECT count(*) AS n FROM model_usage').fetchone()['n'] == 0
