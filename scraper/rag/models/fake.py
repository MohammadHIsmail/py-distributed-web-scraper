import hashlib
import json
import math
import re

from scraper.rag.models.base import Completion

WORD = re.compile(r'[a-z0-9]+')


# No network: every word is hashed to one of `dim` slots, so texts that share words get similar vectors.
# That is enough for tests to check that retrieval ranks the right chunk first.
class FakeEmbedder:
    def __init__(self, dim: int = 1024, model: str = 'fake-embed'):
        self.dim = dim
        self.model = model

    def embed(self, texts: list[str]) -> tuple[list[list[float]], int]:
        vectors, tokens = [], 0
        for text in texts:
            vec = [0.0] * self.dim
            words = WORD.findall(text.casefold())
            tokens += len(words)
            for word in words:
                slot = int(hashlib.sha256(word.encode()).hexdigest()[:8], 16) % self.dim
                vec[slot] += 1.0
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            vectors.append([v / norm for v in vec])
        return vectors, tokens


# Replies are taken from a queue you fill in the test. When the queue is empty, a default reply is built
# from the TASK line at the top of the prompt, so the whole pipeline can run without a real model.
class FakeChat:
    def __init__(self, replies: list[str] | None = None, model: str = 'fake-chat'):
        self.replies = list(replies or [])
        self.model = model
        self.calls: list[dict] = []

    def complete(self, system, user, *, json_mode=False, temperature=0.0, max_tokens=1200):
        self.calls.append({'system': system, 'user': user, 'json_mode': json_mode})
        text = self.replies.pop(0) if self.replies else self.default_reply(user)
        return Completion(text, len(system.split()) + len(user.split()), len(text.split()))

    @staticmethod
    def default_reply(user: str) -> str:
        task = user.split('\n', 1)[0].removeprefix('TASK:').strip()
        if task == 'answer':
            match = re.search(r'^\[1\] (.+)$', user, re.MULTILINE)
            if not match:
                return json.dumps({'answered': False, 'claims': []})
            snippet = match.group(1)[:40]
            claim = {
                'text': 'See the first source.',
                'citations': [{'source': 1, 'snippet': snippet}],
            }
            return json.dumps({'answered': True, 'claims': [claim]})
        if task == 'extract':
            return json.dumps({'nodes': [], 'edges': []})
        if task == 'judge':
            return json.dumps({'verdict': 'correct', 'reason': 'fake'})
        return '{}'
