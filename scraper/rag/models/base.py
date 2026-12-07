from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Completion:
    text: str
    input_tokens: int
    output_tokens: int
    cached_tokens: int = 0  # part of input_tokens that the provider served from its prompt cache


class ModelError(Exception):
    """A call to a model server failed. `retryable` tells the job runner whether trying again can help."""

    def __init__(self, message: str, retry_after: float | None = None, retryable: bool = True):
        super().__init__(message)
        self.retry_after = retry_after
        self.retryable = retryable


class InvalidResponse(Exception):
    """The server answered, but not in the shape that was asked for."""


# The two interfaces the rest of the code uses. Nothing else knows which company is behind them.
class Embedder(Protocol):
    model: str

    def embed(self, texts: list[str]) -> tuple[list[list[float]], int]:
        """Returns one vector per text, and the number of input tokens used."""


class ChatModel(Protocol):
    model: str

    def complete(
        self,
        system: str,
        user: str,
        *,
        json_mode: bool = False,
        temperature: float = 0.0,
        max_tokens: int = 1200,
    ) -> Completion: ...
