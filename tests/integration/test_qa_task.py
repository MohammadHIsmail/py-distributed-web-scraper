from scraper.common.db import pool
from scraper.crawler import process
from scraper.rag import indexer, qa_task
from scraper.rag import requests as qa

from .helpers import fetched, page_html

URL = 'http://t.test/docs/index.html'


def test_ask_is_answered_with_citations_and_search_returns_scores(crawl, site, user, monkeypatch):
    monkeypatch.setattr(qa.app, 'send_task', lambda *a, **k: None)
    process.process_page(crawl, site, URL, fetched(page_html('static_page.html'), URL))
    with pool().connection() as conn:
        indexer.index_version(conn.execute('SELECT id FROM document_versions').fetchone()['id'])
    rid = qa.create('ask', 'what is on the page', {'site': 't'}, user)
    qa_task.handle(rid)
    qa_task.handle(rid)  # a duplicate delivery changes nothing
    row = qa.get(rid)
    assert row['status'] == 'done' and row['result']['answered']
    assert all(c['citations'] for c in row['result']['claims'])
    sid = qa.create('search', 'page', {'site': 't', 'k': 3}, user)
    qa_task.handle(sid)
    hit = qa.get(sid)['result']['results'][0]
    assert {'url', 'score', 'keyword_rank', 'vector_rank'} <= set(hit)


def test_dead_letter_can_be_retried(user, monkeypatch):
    sent = []
    monkeypatch.setattr(qa.app, 'send_task', lambda *a, **k: sent.append((a, k)))
    rid = qa.create('ask', 'a question', {}, user)
    qa.mark_failed(rid, 'model down')
    with pool().connection() as conn:
        conn.execute(
            'INSERT INTO model_dead_letters (queue, job, arg, error, attempts) '
            "VALUES ('qa', 'answer_request', to_jsonb(%s::text), 'x', 6)",
            (rid,),
        )
        dlq = conn.execute('SELECT id FROM model_dead_letters').fetchone()['id']
    assert qa.retry_dead_letter(dlq) is True
    assert (
        qa.get(rid)['status'] == 'queued' and len(sent) == 2
    )  # the first send was the original create
