from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')

    database_url: str
    redis_url: str
    amqp_url: str
    user_agent: str
    contact_email: str
    jwt_secret: str
    cookie_secure: bool = False
    admin_email: str
    admin_password: str
    viewer_email: str
    viewer_password: str
    default_rps: float = 1.0
    http_timeout_s: float = 15.0
    max_attempts: int = 4
    backoff_base_s: float = 2.0
    backoff_cap_s: float = 120.0
    # Longest a worker waits for a site's rate limit before it gives the job back (see ratelimit.py).
    rate_wait_max_s: float = 2.0
    robots_ttl_s: int = 3600
    sites_file: str = 'config/sites.yml'

    # ---- Phase 2: feature switches ----
    rag_enabled: bool = False
    graph_enabled: bool = False

    # ---- Phase 2: embedding model (one interface) ----
    embed_provider: str = 'fake'  # 'fake' (tests, CI) or 'openai' (any OpenAI-compatible server)
    embed_base_url: str = 'https://api.openai.com/v1'
    embed_api_key: str = ''
    embed_model: str = 'text-embedding-3-small'
    embed_dim: int = 1024  # the database column is vector(1024)
    embed_batch: int = 32
    embed_send_dimensions: bool = True  # some servers reject the `dimensions` option

    # ---- Phase 2: chat model (a second, separate interface) ----
    chat_provider: str = 'fake'  # 'fake' or 'openai'
    chat_base_url: str = 'https://api.openai.com/v1'
    chat_api_key: str = ''
    chat_model: str = ''  # answers and judging (the larger model)
    extract_model: str = ''  # graph extraction (the small, cheap model)
    chat_send_temperature: bool = True  # some models reject a temperature value
    # Name of the option that caps the length of a reply: 'max_tokens' or 'max_completion_tokens' (newer
    # models). Empty = send no cap.
    chat_max_tokens_param: str = ''

    # ---- Phase 2: cost, limits, retries ----
    # JSON: {"model": {"in": usd_per_million, "out": usd_per_million, "cached": usd_per_million}}.
    # "cached" is the lower price of input tokens the provider served from its prompt cache (optional).
    model_prices: str = '{}'
    model_rps: float = 2.0  # calls per second to the model server
    model_job_attempts: int = 6  # then the job goes to the dead-letter table

    # ---- Phase 2: retrieval and answers ----
    chunk_profile: str = 'A'
    retrieve_k: int = 10
    rrf_k: int = 60
    rerank_enabled: bool = False
    rewrite_enabled: bool = False
    names_enabled: bool = False
    qa_wait_s: float = 20.0  # /ask waits this long before answering 202 + polling

    # ---- Phase 2: graph ----
    graph_max_depth: int = 3
    graph_max_nodes: int = 200
    # starting nodes added by meaning; default is off; 0 = names only (needs graph.embed_nodes)
    graph_vector_seeds: int = 0
    # chunks behind the facts that are sent with them; 0 = facts only
    graph_evidence_chunks: int = 4
    global_search_enabled: bool = False  # broad questions are answered from community reports


@lru_cache
def get_settings() -> Settings:
    return Settings()
