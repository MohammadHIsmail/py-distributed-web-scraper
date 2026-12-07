import json

import pytest

from scraper.common.config import get_settings
from scraper.rag.models.base import ModelError
from scraper.rag.models.factory import get_chat, get_embedder
from scraper.rag.models.fake import FakeChat, FakeEmbedder
from scraper.rag.usage import cost_usd


def dot(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


def test_fake_embedder_ranks_shared_words_higher():
    texts = ['wget license', 'wget is under the GPL license', 'rust crate hashing']
    (q, near, far), tokens = FakeEmbedder(64).embed(texts)
    assert dot(q, near) > dot(q, far) and tokens > 0
    assert len(q) == 64


def test_fake_chat_default_answer_cites_source_one():
    user = 'TASK: answer\nQuestion: x\n[1] wget > License\nwget is GPL\n'
    reply = json.loads(FakeChat().complete('s', user).text)
    assert reply['answered'] and reply['claims'][0]['citations'][0]['source'] == 1


def test_fake_chat_uses_queue_first():
    assert FakeChat(['one']).complete('s', 'u').text == 'one'


def test_factory_builds_fakes_by_default(monkeypatch):
    monkeypatch.delenv('EMBED_PROVIDER', raising=False)
    monkeypatch.delenv('CHAT_PROVIDER', raising=False)
    get_settings.cache_clear()
    assert get_embedder().model == 'fake-embed' and get_chat().model == 'fake-chat'


def test_unknown_provider_is_an_error(monkeypatch):
    monkeypatch.setenv('EMBED_PROVIDER', 'nope')
    get_settings.cache_clear()
    with pytest.raises(ValueError):
        get_embedder()
    monkeypatch.delenv('EMBED_PROVIDER')
    get_settings.cache_clear()


def test_cost_uses_prices_per_million(monkeypatch):
    monkeypatch.setenv('MODEL_PRICES', '{"m": {"in": 2.0, "out": 10.0}}')
    get_settings.cache_clear()
    assert cost_usd('m', 1_000_000, 100_000) == pytest.approx(3.0)
    assert cost_usd('unknown', 5, 5) == 0.0
    monkeypatch.delenv('MODEL_PRICES')
    get_settings.cache_clear()


def test_cached_input_tokens_use_the_cached_price(monkeypatch):
    monkeypatch.setenv(
        'MODEL_PRICES', '{"m": {"in": 2.0, "out": 10.0, "cached": 0.5}, "n": {"in": 2.0, "out": 0}}'
    )
    get_settings.cache_clear()
    # 600k fresh at 2.0 + 400k cached at 0.5 = 1.2 + 0.2; no cached price listed: cached tokens cost the normal price
    assert cost_usd('m', 1_000_000, 0, cached_tokens=400_000) == pytest.approx(1.4)
    assert cost_usd('n', 1_000_000, 0, cached_tokens=400_000) == pytest.approx(2.0)
    monkeypatch.delenv('MODEL_PRICES')
    get_settings.cache_clear()


def test_model_error_carries_retry_info():
    e = ModelError('x', retry_after=3.0, retryable=False)
    assert e.retry_after == 3.0 and not e.retryable
