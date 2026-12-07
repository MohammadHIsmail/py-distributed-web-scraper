import json

from scraper.common.config import get_settings


# Prices come from the MODEL_PRICES setting (USD per million tokens), for example
# {"text-embedding-3-small": {"in": 0.02, "out": 0}}. An unknown model costs 0, which is easy to spot.
def price_for(model: str) -> dict:
    prices = json.loads(get_settings().model_prices or '{}')
    return prices.get(model, {'in': 0.0, 'out': 0.0})


# cached_tokens is the part of input_tokens served from the provider's prompt cache; it is billed at the
# lower "cached" price when MODEL_PRICES has one, and at the normal input price when it does not.
def cost_usd(model: str, input_tokens: int, output_tokens: int, cached_tokens: int = 0) -> float:
    price = price_for(model)
    fresh = max(input_tokens - cached_tokens, 0)
    cached_price = price.get('cached', price['in'])
    return (
        fresh * price['in'] + cached_tokens * cached_price + output_tokens * price['out']
    ) / 1_000_000


def record_usage(
    conn, task: str, model: str, input_tokens: int, output_tokens: int, cached_tokens: int = 0
) -> None:
    conn.execute(
        'INSERT INTO model_usage (task, model, input_tokens, cached_input_tokens, output_tokens, cost_usd) '
        'VALUES (%s, %s, %s, %s, %s, %s)',
        (
            task,
            model,
            input_tokens,
            cached_tokens,
            output_tokens,
            cost_usd(model, input_tokens, output_tokens, cached_tokens),
        ),
    )


def total_cost(conn) -> list[dict]:
    return conn.execute(
        'SELECT task, model, sum(input_tokens) AS input_tokens, sum(cached_input_tokens) AS cached_input_tokens, '
        'sum(output_tokens) AS output_tokens, '
        'sum(cost_usd) AS cost_usd FROM model_usage GROUP BY task, model ORDER BY task, model'
    ).fetchall()
