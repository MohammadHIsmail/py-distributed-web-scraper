from scraper.common.config import Settings

PHASE2_VARS = [
    'RAG_ENABLED',
    'GRAPH_ENABLED',
    'EMBED_PROVIDER',
    'CHAT_PROVIDER',
    'EMBED_DIM',
    'CHAT_MODEL',
    'EXTRACT_MODEL',
    'QA_WAIT_S',
]


def test_phase2_defaults_are_safe(monkeypatch):
    for name in PHASE2_VARS:
        monkeypatch.delenv(name, raising=False)
    s = Settings(_env_file=None)
    assert s.rag_enabled is False and s.graph_enabled is False
    assert s.embed_provider == 'fake' and s.chat_provider == 'fake'
    assert s.embed_dim == 1024
    assert s.qa_wait_s == 20.0
