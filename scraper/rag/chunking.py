import hashlib
import re
from dataclasses import dataclass

from scraper.rag.card import card


# A chunking setting. target is the approximate size of a chunk in tokens; overlap is how many
# units (sentences, list items, table rows) from the end of one chunk are repeated at the start of the next.
@dataclass(frozen=True)
class Profile:
    name: str
    target: int
    overlap: int


PROFILES = {'A': Profile('A', 300, 0), 'B': Profile('B', 600, 1)}


@dataclass(frozen=True)
class Chunk:
    position: int
    heading_path: tuple[str, ...]
    text: str
    tokens: int
    chunk_key: str


SENTENCE_END = re.compile(r'(?<=[.!?])\s+')


# No tokenizer package: about four characters per token is close enough to size chunks.
def approx_tokens(text: str) -> int:
    return max(1, (len(text) + 3) // 4)


# Splits a long text into pieces of at most `limit` tokens, only at the end of a sentence.
def split_sentences(text: str, limit: int) -> list[str]:
    pieces, current = [], ''
    for sentence in SENTENCE_END.split(text):
        if current and approx_tokens(current + ' ' + sentence) > limit:
            pieces.append(current)
            current = sentence
        else:
            current = f'{current} {sentence}'.strip()
    if current:
        pieces.append(current)
    return pieces


# Code is split on line breaks instead of sentences.
def split_lines(text: str, limit: int) -> list[str]:
    pieces, current = [], ''
    for line in text.split('\n'):
        if current and approx_tokens(current + '\n' + line) > limit:
            pieces.append(current)
            current = line
        else:
            current = f'{current}\n{line}' if current else line
    if current:
        pieces.append(current)
    return pieces


# One table row becomes one unit, so a row is never split. With headers, a row reads 'name: wget; version: 1.2'.
def table_units(block: dict) -> list[str]:
    headers = block['data'].get('headers') or []
    units = [block['text']] if block.get('text') else []
    for row in block['data'].get('rows', []):
        if headers and len(headers) == len(row):
            units.append('; '.join(f'{h}: {v}' for h, v in zip(headers, row, strict=True)))
        else:
            units.append(' | '.join(row))
    return units


def block_units(block: dict, limit: int) -> list[str]:
    kind = block['type']
    if kind == 'paragraph':
        return split_sentences(block['text'], limit)
    if kind == 'list':
        return list(block['data'].get('items', []))
    if kind == 'table':
        return table_units(block)
    if kind == 'code':
        return split_lines(block['text'], limit)
    return []


# The heading path of a chunk: the page title, then the headings above it, without repeating a heading
# that has the same text as the one before it (most pages repeat their title in an <h1>).
def build_path(stack: list[tuple[int, str]]) -> tuple[str, ...]:
    path: list[str] = []
    for _, text in stack:
        if not path or path[-1] != text:
            path.append(text)
    return tuple(path)


# Splits one document version into chunks. `version` needs: version_id, title, blocks (the stored
# content blocks in page order). Pure function: same input, same chunks, same keys.
def chunk_version(version: dict, profile: str = 'A') -> list[Chunk]:
    setting = PROFILES[profile]
    stack: list[tuple[int, str]] = [(0, version['title'])]  # level 0 is the page title
    path = build_path(stack)
    chunks: list[Chunk] = []
    header = card(version)
    if header:  # the page's own facts first, as one small chunk that both searches can find
        name, lines = header
        text = name + '\n' + '\n'.join(lines)
        seed = '|'.join([str(version['version_id']), profile, '0'])
        key = hashlib.sha256(seed.encode()).hexdigest()[:32]
        chunks.append(Chunk(0, (name,), text, approx_tokens(text), key))
    units: list[str] = []
    used = 0
    fresh = 0  # units added since the last chunk was cut, so overlap alone never makes a chunk

    def cut(keep: int) -> None:
        nonlocal units, used, fresh
        if fresh:
            text = ' > '.join(path) + '\n' + '\n'.join(units)
            seed = f'{version["version_id"]}|{profile}|{len(chunks)}'
            key = hashlib.sha256(seed.encode()).hexdigest()[:32]
            chunks.append(Chunk(len(chunks), path, text, approx_tokens(text), key))
        units = units[len(units) - keep :] if keep and fresh else []
        used = sum(approx_tokens(u) for u in units)
        fresh = 0

    for block in version['blocks']:
        if block['type'] == 'heading':
            cut(0)  # a new section never shares a chunk with the previous one
            while stack and stack[-1][0] >= block['level']:
                stack.pop()
            stack.append((block['level'], block['text']))
            path = build_path(stack)
            continue
        for unit in block_units(block, setting.target):
            size = approx_tokens(unit)
            if fresh and used + size > setting.target:
                cut(setting.overlap)
            units.append(unit)
            used += size
            fresh += 1
    cut(0)
    return chunks
