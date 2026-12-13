import time

from psycopg.types.json import Jsonb

from scraper.common.config import get_settings
from scraper.common.db import pool
from scraper.crawler.celery_app import app
from scraper.graph.evidence_chunks import chunks_behind
from scraper.graph.facts import fact_sources, fact_view, slim, source_urls
from scraper.graph.global_search import global_sources, is_broad, load_reports, report_view
from scraper.graph.retrieval import GRAPH_DEPTH, subgraph_for
from scraper.rag import requests as qa
from scraper.rag.answer import answer_from_chunks
from scraper.rag.models.factory import get_chat, get_embedder
from scraper.rag.rerank import rerank
from scraper.rag.retrieval import retrieve
from scraper.rag.retry import run_job
from scraper.rag.rewrite import rewrite
from scraper.rag.usage import record_usage


# What the API and the UI see of a retrieved chunk. Numbers match the citation numbers in the answer.
def source_view(number: int, chunk: dict) -> dict:
    return {
        'number': number,
        'chunk_id': chunk['id'],
        'url': chunk['url'],
        'site_key': chunk['site_key'],
        'heading_path': list(chunk['heading_path']),
        'document_version': chunk['document_version'],
        'document_id': str(chunk['document_id']) if chunk.get('document_id') else None,
        'fetched_at': chunk['fetched_at'].isoformat() if chunk.get('fetched_at') else None,
        'text': chunk['text'],
        'score': round(chunk['score'], 5),
        'keyword_rank': chunk['keyword_rank'],
        'vector_rank': chunk['vector_rank'],
    }


def handle(request_id: str) -> None:
    s = get_settings()
    with pool().connection() as conn:
        req = conn.execute(
            'SELECT kind, question, options, status FROM qa_requests WHERE id = %s', (request_id,)
        ).fetchone()
    if req is None or req['status'] != 'queued':
        return  # a duplicate delivery: the work was already done
    started = time.monotonic()
    options = req['options']
    profile = options.get('profile') or s.chunk_profile
    k = options.get('k') or s.retrieve_k
    use_rewrite = bool(options.get('rewrite')) or s.rewrite_enabled
    use_rerank = bool(options.get('rerank')) or s.rerank_enabled
    use_names = bool(options.get('names')) or s.names_enabled
    question = req['question']
    embedder = get_embedder()
    chat = get_chat('answer')
    search_question = (
        question  # what retrieval and re-ranking see; the answer uses the user's own words
    )
    if use_rewrite:
        search_question, rin, rout = rewrite(question, chat)
        with pool().connection() as conn:
            record_usage(conn, 'rewrite', chat.model, rin, rout)
    vectors, tokens = embedder.embed([search_question])  # no database connection is held meanwhile
    with pool().connection() as conn:
        record_usage(conn, 'embed_query', embedder.model, tokens, 0)
        chunks = retrieve(
            conn,
            search_question,
            vectors[0],
            profile=profile,
            site=options.get('site'),
            k=max(k, 20) if use_rerank else k,
            rrf_k=s.rrf_k,
            names=use_names,
        )
    if use_rerank:
        chunks, tin, tout = rerank(search_question, chunks, chat, keep=k)
        with pool().connection() as conn:
            record_usage(conn, 'rerank', chat.model, tin, tout)
    material: list[dict] = list(chunks)
    subgraph = None
    scope = 'local'
    if options.get('mode') == 'graph' and s.graph_enabled and req['kind'] != 'search':
        with pool().connection() as conn:
            subgraph = subgraph_for(
                conn,
                req['question'],
                chunks,
                depth=options.get('depth') or GRAPH_DEPTH,
                qvec=vectors[0],
                vector_seeds=s.graph_vector_seeds,
            )
            facts = fact_sources(subgraph)
            # the chunks the facts' quotes were found in, after the ones the question already retrieved
            behind = chunks_behind(conn, facts, {c['id'] for c in chunks}, s.graph_evidence_chunks)
            reports = (
                load_reports(conn) if s.global_search_enabled and is_broad(req['question']) else []
            )
        # facts first: they are the shortest path to the answer
        material = [*facts, *chunks, *behind]
        # a broad question: the community reports come first (Session 18, global search)
        if reports:
            mapper = get_chat('extract')
            points, used = global_sources(reports, req['question'], mapper)
            with pool().connection() as conn:
                for tokens_in, tokens_out, tokens_cached in used:
                    record_usage(
                        conn, 'global_map', mapper.model, tokens_in, tokens_out, tokens_cached
                    )
            if points:
                material = [*points, *material]
                scope = 'global'
    sources = [
        fact_view(i, m)
        if m.get('kind') == 'fact'
        else report_view(i, m)
        if m.get('kind') == 'report'
        else source_view(i, m)
        for i, m in enumerate(material, 1)
    ]
    if req['kind'] == 'search':
        result = {'results': sources}
    else:
        out = answer_from_chunks(req['question'], material, chat)
        with pool().connection() as conn:
            record_usage(
                conn,
                'answer',
                chat.model,
                out['input_tokens'],
                out['output_tokens'],
                out['cached_tokens'],
            )
        result = {
            'mode': 'graph' if subgraph is not None else 'rag',
            'question': req['question'],
            'answered': out['answered'],
            'answer': out['answer'],
            'claims': out['claims'],
            'removed': out['removed'],
            'sources': sources,
            'model': chat.model,
        }
        if subgraph is not None:
            result['scope'] = scope
            result['subgraph'] = slim(subgraph)
            result['retrieved_urls'] = source_urls(material)
    if search_question != question:
        result['rewritten_question'] = search_question
    result['latency_ms'] = int((time.monotonic() - started) * 1000)
    with pool().connection() as conn:
        conn.execute(
            "UPDATE qa_requests SET status = 'done', result = %s, finished_at = now() "
            "WHERE id = %s AND status = 'queued'",
            (Jsonb(result), request_id),
        )


@app.task(bind=True, name='rag.answer_request', queue='qa', max_retries=None)
def answer_request(self, request_id: str) -> None:
    run_job(
        self,
        'qa',
        'answer_request',
        request_id,
        lambda: handle(request_id),
        on_dead=lambda error: qa.mark_failed(request_id, error),
    )
