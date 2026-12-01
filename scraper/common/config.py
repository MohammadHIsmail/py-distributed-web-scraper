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


@lru_cache
def get_settings() -> Settings:
    return Settings()
