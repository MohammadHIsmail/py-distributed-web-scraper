import hashlib
import json


def text_key(model: str, dim: int, text: str) -> str:
    return hashlib.sha256(f'{model}|{dim}|{text}'.encode()).hexdigest()


# pgvector reads and writes a vector as the text '[0.1,0.2,...]'.
def to_literal(vector: list[float]) -> str:
    return '[' + ','.join(f'{v:.7g}' for v in vector) + ']'


def get_many(conn, keys: list[str]) -> dict[str, list[float]]:
    if not keys:
        return {}
    rows = conn.execute(
        'SELECT text_key, embedding::text AS embedding FROM embedding_cache WHERE text_key = ANY(%s)',
        (keys,),
    ).fetchall()
    return {r['text_key']: json.loads(r['embedding']) for r in rows}


def put_many(conn, model: str, items: dict[str, list[float]]) -> None:
    with conn.cursor() as cur:
        cur.executemany(
            'INSERT INTO embedding_cache (text_key, model, embedding) VALUES (%s, %s, %s::vector) '
            'ON CONFLICT (text_key) DO NOTHING',
            [(key, model, to_literal(vec)) for key, vec in items.items()],
        )
