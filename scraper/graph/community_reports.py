import hashlib

from psycopg.types.json import Jsonb

from scraper.common.db import pool
from scraper.graph.cards import cards
from scraper.graph.communities import best_connected
from scraper.rag import prompts
from scraper.rag.citations import AnswerFormatError, parse_answer
from scraper.rag.models.base import InvalidResponse
from scraper.rag.models.factory import get_chat
from scraper.rag.usage import record_usage

SHOWN = 40  # cards in one report prompt
CARD_CHARS = 280
URLS = 5

# Links between pages say nothing about what a package is about, so they never count for communities.
DEGREE = """
SELECT n.id, (SELECT count(*) FROM kg_edge e
              WHERE (e.src_id = n.id OR e.dst_id = n.id) AND e.type <> 'LINKS_TO') AS degree
FROM kg_node n WHERE n.id = ANY(%s)
"""
PAGES = """
SELECT DISTINCT ON (v.node_id) v.node_id, v.source_url
FROM kg_evidence v JOIN kg_node n ON n.id = v.node_id
WHERE v.node_id = ANY(%s) AND n.type = 'Package' ORDER BY v.node_id, v.id
"""


def degrees(conn, ids: list[int]) -> dict[int, int]:
    return {r['id']: r['degree'] for r in conn.execute(DEGREE, (ids,)).fetchall()}


# The prompt for one group. The same members always give the same text, so the extraction cache
# (model, prompt, text) makes a second run free.
def report_prompt(conn, members: list[int]) -> tuple[str, str]:
    degree = degrees(conn, members)
    shown = best_connected(members, degree, SHOWN)
    text = cards(conn, shown)
    lines = '\n'.join(f'- {text[i][:CARD_CHARS]}' for i in shown if i in text)
    user = (
        prompts.load('community_report_user')
        .replace('{size}', str(len(members)))
        .replace('{shown}', str(len(shown)))
        .replace('{cards}', lines)
    )
    return prompts.load('community_report_system'), user


def cache_key(model: str, system: str, user: str) -> str:
    return hashlib.sha256(f'{model}|{system}|{user}'.encode()).hexdigest()


# The first pages of the packages in the group: what a point of the report cites.
def group_pages(conn, members: list[int], degree: dict[int, int]) -> list[str]:
    ranked = best_connected(members, degree, len(members))
    found = {r['node_id']: r['source_url'] for r in conn.execute(PAGES, (ranked,)).fetchall()}
    return list(dict.fromkeys(found[i] for i in ranked if i in found))[:URLS]


# A report must have a title, a summary and 1 to 6 findings. Anything else is retried by the job runner.
def parse_report(text: str) -> dict:
    try:
        raw = parse_answer(text)
    except AnswerFormatError as exc:
        raise InvalidResponse(str(exc)) from exc
    title, summary = str(raw.get('title') or '').strip(), str(raw.get('summary') or '').strip()
    findings = raw.get('findings')
    if not title or not summary or not isinstance(findings, list):
        raise InvalidResponse('the report needs a title, a summary and findings')
    findings = [str(f).strip() for f in findings if str(f).strip()][:6]
    if not findings:
        raise InvalidResponse('the report has no findings')
    return {'title': title[:120], 'summary': summary[:1500], 'findings': findings}


# Queued job: write the report of one community. `chat` can be passed in by tests.
def write_report(community_id: int, chat=None) -> dict:
    with pool().connection() as conn:  # read only
        members = [
            r['node_id']
            for r in conn.execute(
                'SELECT node_id FROM kg_community_member WHERE community_id = %s ORDER BY node_id',
                (community_id,),
            ).fetchall()
        ]
        if not members:
            return {'status': 'missing'}  # the communities were rebuilt since the job was queued
        chat = chat or get_chat('extract')
        system, user = report_prompt(conn, members)
        key = cache_key(chat.model, system, user)
        hit = conn.execute(
            'SELECT result FROM extraction_cache WHERE text_key = %s', (key,)
        ).fetchone()
        degree = degrees(conn, members)
        pages = group_pages(conn, members, degree)
    # no database connection is held while we wait for the model
    if hit:
        reply, tokens_in, tokens_out, tokens_cached = hit['result']['text'], 0, 0, 0
    else:
        done = chat.complete(system, user, json_mode=True, temperature=0.0, max_tokens=900)
        reply, tokens_in, tokens_out, tokens_cached = (
            done.text,
            done.input_tokens,
            done.output_tokens,
            done.cached_tokens,
        )
    report = parse_report(reply)
    with pool().connection() as conn, conn.transaction():
        if not hit:
            conn.execute(
                'INSERT INTO extraction_cache (text_key, result) VALUES (%s, %s) ON CONFLICT DO NOTHING',
                (key, Jsonb({'text': reply})),
            )
            record_usage(conn, 'community_report', chat.model, tokens_in, tokens_out, tokens_cached)
        conn.execute(
            'UPDATE kg_community SET title = %s, summary = %s, findings = %s, urls = %s WHERE id = %s',
            (
                report['title'],
                report['summary'],
                Jsonb(report['findings']),
                Jsonb(pages),
                community_id,
            ),
        )
    return {'status': 'written', 'cached': bool(hit), 'findings': len(report['findings'])}
