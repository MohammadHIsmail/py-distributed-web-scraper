import threading
import time

import httpx

from scraper.crawler.backoff import parse_retry_after
from scraper.rag.models.base import Completion, InvalidResponse, ModelError

_lock = threading.Lock()
_last_call = 0.0


# At most `rps` calls per second from this process, so a burst of jobs does not hit the provider's limit.
def throttle(rps: float) -> None:
    global _last_call
    with _lock:
        wait = _last_call + 1.0 / rps - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last_call = time.monotonic()


def post(base_url: str, key: str, path: str, body: dict, rps: float) -> dict:
    throttle(rps)
    try:
        response = httpx.post(
            base_url.rstrip('/') + path,
            json=body,
            headers={'Authorization': f'Bearer {key}'},
            timeout=httpx.Timeout(60.0, connect=10.0),
        )
    except httpx.TransportError as exc:  # timeouts, connection resets, DNS
        raise ModelError(f'network error: {exc}') from exc
    if response.status_code == 429 or response.status_code >= 500:
        retry_after = parse_retry_after(response.headers.get('retry-after'))
        raise ModelError(f'HTTP {response.status_code}', retry_after=retry_after)
    if (
        response.status_code >= 400
    ):  # a bad key, a wrong model name or a bad request will not fix itself
        raise ModelError(f'HTTP {response.status_code}: {response.text[:300]}', retryable=False)
    try:
        return response.json()
    except ValueError as exc:
        raise InvalidResponse('the server did not return JSON') from exc


class OpenAIEmbedder:
    def __init__(self, settings):
        self.s = settings
        self.model = settings.embed_model

    def embed(self, texts: list[str]) -> tuple[list[list[float]], int]:
        body = {'model': self.model, 'input': texts}
        if self.s.embed_send_dimensions:
            body['dimensions'] = self.s.embed_dim
        data = post(
            self.s.embed_base_url, self.s.embed_api_key, '/embeddings', body, self.s.model_rps
        )
        try:
            rows = sorted(data['data'], key=lambda r: r['index'])
            vectors = [r['embedding'] for r in rows]
            tokens = int(data.get('usage', {}).get('total_tokens', 0))
        except (KeyError, TypeError) as exc:
            raise InvalidResponse(f'unexpected embeddings reply: {str(data)[:200]}') from exc
        if len(vectors) != len(texts) or any(len(v) != self.s.embed_dim for v in vectors):
            raise InvalidResponse('wrong number of vectors or wrong dimension')
        return vectors, tokens


class OpenAIChat:
    def __init__(self, settings, model: str):
        self.s = settings
        self.model = model

    def complete(
        self, system, user, *, json_mode=False, temperature=0.0, max_tokens=1200
    ) -> Completion:
        body = {
            'model': self.model,
            'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}],
        }
        if self.s.chat_send_temperature:
            body['temperature'] = temperature
        if json_mode:
            body['response_format'] = {'type': 'json_object'}
        if self.s.chat_max_tokens_param:
            body[self.s.chat_max_tokens_param] = (
                max_tokens  # a cap on the reply: output tokens cost the most
            )
        data = post(
            self.s.chat_base_url, self.s.chat_api_key, '/chat/completions', body, self.s.model_rps
        )
        try:
            text = data['choices'][0]['message']['content'] or ''
            usage = data.get('usage', {})
            cached = int((usage.get('prompt_tokens_details') or {}).get('cached_tokens') or 0)
            return Completion(
                text,
                int(usage.get('prompt_tokens', 0)),
                int(usage.get('completion_tokens', 0)),
                cached,
            )
        except (KeyError, IndexError, TypeError) as exc:
            raise InvalidResponse(f'unexpected chat reply: {str(data)[:200]}') from exc
