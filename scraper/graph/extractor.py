import hashlib
from functools import lru_cache

from psycopg.types.json import Jsonb

from scraper.common.config import get_settings
from scraper.common.db import pool
from scraper.graph import apply as graph_apply
from scraper.graph.from_fields import facts_from_fields, package_name
from scraper.graph.normalize import clean
from scraper.graph.ontology import load
from scraper.graph.prune import prune_document
from scraper.graph.reply import process_reply, render_ontology
from scraper.graph.resolve import link_same_project
from scraper.rag import prompts
from scraper.rag.citations import AnswerFormatError
from scraper.rag.models.base import InvalidResponse
from scraper.rag.models.factory import get_chat
from scraper.rag.usage import record_usage

MIN_CHARS = 60  # a passage shorter than this (a bare heading) has no facts worth a model call

VERSION_SQL = """
SELECT v.id, v.document_id, v.version_number, v.fields, d.url, d.site_key, d.current_version_id
FROM document_versions v JOIN documents d ON d.id = v.document_id WHERE v.id = %s
"""
CHUNK_SQL = """
SELECT c.id, c.text, c.url, c.site_key, c.document_id, c.document_version, c.document_version_id,
       d.current_version_id
FROM chunks c JOIN documents d ON d.id = c.document_id WHERE c.id = %s
"""


@lru_cache
def ontology():
    return load()


# Pass 1 for one document version: facts from the page's own fields, no model. Then it queues pass 2,
# one job per chunk. The graph is written in one transaction; the jobs are queued after it commits.
def extract_version(version_id: int) -> dict:
    s = get_settings()
    linked = 0
    with pool().connection() as conn, conn.transaction():
        row = conn.execute(VERSION_SQL, (version_id,)).fetchone()
        if row is None:
            return {'status': 'missing'}
        if row['current_version_id'] != version_id:
            return {'status': 'stale'}  # a newer version has its own job
        chunks = conn.execute(
            'SELECT id, text FROM chunks WHERE document_version_id = %s AND profile = %s ORDER BY position',
            (version_id, s.chunk_profile),
        ).fetchall()
        if not chunks:
            return {'status': 'not_indexed'}
        ctx = {
            'site_key': row['site_key'],
            'document_id': row['document_id'],
            'document_version': row['version_number'],
            'source_url': row['url'],
        }
        fields = row['fields'] or {}
        if not package_name(row['site_key'], fields, row['url']):
            return {'status': 'skipped'}  # not a package page: nothing to extract
        facts = facts_from_fields(
            row['site_key'], fields, [dict(c) for c in chunks], url=row['url']
        )
        ids = graph_apply.apply_extraction(conn, facts, ctx)
        name = package_name(row['site_key'], fields, row['url'])
        main = ids.get(('Package', clean(name)))
        if main:
            linked = link_same_project(conn, main, name, ctx, chunks[0]['id'])
        pruned = prune_document(conn, row['document_id'], row['version_number'])
    queued = 0
    if s.chat_provider != 'fake':  # the fake model has no real facts to find
        from scraper.crawler.celery_app import app

        for chunk in chunks:
            app.send_task('graph.extract_chunk', args=[chunk['id']], queue='extract')
            queued += 1
    return {
        'status': 'extracted',
        'nodes': len(ids),
        'chunk_jobs': queued,
        'links': linked,
        'pruned': pruned,
    }


# Pass 2 for one chunk: ask the model, validate, write. `chat` can be passed in by tests.
def extract_chunk(chunk_id: int, chat=None) -> dict:
    ont = ontology()
    with pool().connection() as conn:  # read only
        row = conn.execute(CHUNK_SQL, (chunk_id,)).fetchone()
        if row is None or row['current_version_id'] != row['document_version_id']:
            return {'status': 'stale'}  # re-indexed or removed since the job was queued
        if len(row['text']) < MIN_CHARS:
            return {'status': 'skipped'}
        chat = chat or get_chat('extract')
        system = prompts.load('extract_system').replace('{ontology}', render_ontology(ont))
        user = prompts.load('extract_user').replace('{passage}', row['text'])
        key = hashlib.sha256(f'{chat.model}|{system}|{user}'.encode()).hexdigest()
        hit = conn.execute(
            'SELECT result FROM extraction_cache WHERE text_key = %s', (key,)
        ).fetchone()

    # no database connection is held while we wait for the model
    if hit:
        reply, tokens_in, tokens_out, tokens_cached = hit['result']['text'], 0, 0, 0
    else:
        done = chat.complete(system, user, json_mode=True, temperature=0.0, max_tokens=1500)
        reply, tokens_in, tokens_out = done.text, done.input_tokens, done.output_tokens
        tokens_cached = done.cached_tokens
    try:
        out = process_reply(reply, row['text'], ont)
    except AnswerFormatError as exc:
        raise InvalidResponse(str(exc)) from exc  # the job runner retries it

    with pool().connection() as conn, conn.transaction():
        if not hit:
            conn.execute(
                'INSERT INTO extraction_cache (text_key, result) VALUES (%s, %s) ON CONFLICT DO NOTHING',
                (key, Jsonb({'text': reply})),
            )
            record_usage(conn, 'extract', chat.model, tokens_in, tokens_out, tokens_cached)
        current = conn.execute(
            'SELECT current_version_id FROM documents WHERE id = %s', (row['document_id'],)
        ).fetchone()
        if current['current_version_id'] != row['document_version_id']:
            return {'status': 'stale'}  # changed while we waited for the model
        for item in out.rejected:
            conn.execute(
                'INSERT INTO kg_rejected (chunk_id, source_url, item, reason) VALUES (%s, %s, %s, %s)',
                (chunk_id, row['url'], Jsonb(item['item']), item['reason']),
            )
        ctx = {
            'site_key': row['site_key'],
            'document_id': row['document_id'],
            'document_version': row['document_version'],
            'source_url': row['url'],
        }
        used = {clean(x).casefold() for e in out.edges for x in (e['src'], e['dst'])}
        facts = {
            'nodes': [
                {**n, 'chunk_id': chunk_id}
                for n in out.nodes
                if clean(n['name']).casefold() in used
            ],
            'edges': [{**e, 'chunk_id': chunk_id} for e in out.edges],
        }
        graph_apply.apply_extraction(conn, facts, ctx)
    return {
        'status': 'extracted',
        'cached': bool(hit),
        'nodes': len(out.nodes),
        'edges': len(out.edges),
        'rejected': len(out.rejected),
    }
