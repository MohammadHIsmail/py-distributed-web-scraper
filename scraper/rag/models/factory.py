from scraper.common.config import get_settings
from scraper.rag.models.base import ChatModel, Embedder
from scraper.rag.models.fake import FakeChat, FakeEmbedder


def get_embedder() -> Embedder:
    s = get_settings()
    if s.embed_provider == 'fake':
        return FakeEmbedder(s.embed_dim)
    if s.embed_provider == 'openai':
        from scraper.rag.models.openai_compat import OpenAIEmbedder  # imported late: needs httpx

        return OpenAIEmbedder(s)
    raise ValueError(f'unknown EMBED_PROVIDER: {s.embed_provider}')


# role: 'answer' and 'judge' use CHAT_MODEL, 'extract' uses the small EXTRACT_MODEL (or CHAT_MODEL if empty).
def get_chat(role: str = 'answer') -> ChatModel:
    s = get_settings()
    if s.chat_provider == 'fake':
        return FakeChat()
    if s.chat_provider == 'openai':
        from scraper.rag.models.openai_compat import OpenAIChat

        model = (s.extract_model or s.chat_model) if role == 'extract' else s.chat_model
        return OpenAIChat(s, model)
    raise ValueError(f'unknown CHAT_PROVIDER: {s.chat_provider}')
