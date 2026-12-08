from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field

import scraper.rag.requests as qa
from scraper.api.deps import current_user, require_admin
from scraper.common.config import get_settings

router = APIRouter(tags=['rag'])


class AskBody(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    site: str | None = Field(default=None, max_length=50)
    mode: Literal['rag', 'graph'] = 'rag'  # 'graph' is switched on in Part C
    profile: Literal['A', 'B'] | None = None
    rerank: bool = False
    rewrite: bool = False
    names: bool = False


def need_rag() -> None:
    if not get_settings().rag_enabled:
        raise HTTPException(status_code=503, detail='RAG is not enabled (set RAG_ENABLED=true)')


# 200 with the result when the job is done, 202 while it is still queued, 502 when it failed.
def respond(row: dict, response: Response) -> dict:
    if row['status'] == 'failed':
        raise HTTPException(status_code=502, detail=row['error'] or 'the request failed')
    if row['status'] == 'queued':
        response.status_code = 202
        return {'id': str(row['id']), 'status': 'queued'}
    return {'id': str(row['id']), 'status': 'done', **row['result']}


@router.post('/ask')
def ask(body: AskBody, response: Response, user: dict = Depends(current_user)) -> dict:
    need_rag()
    if body.mode == 'graph' and not get_settings().graph_enabled:
        raise HTTPException(
            status_code=400, detail='graph mode is not enabled (set GRAPH_ENABLED=true)'
        )
    options = {
        'site': body.site,
        'mode': body.mode,
        'profile': body.profile,
        'rerank': body.rerank,
        'rewrite': body.rewrite,
        'names': body.names,
    }
    request_id = qa.create('ask', body.question, options, user['id'])
    return respond(qa.wait_for(request_id, get_settings().qa_wait_s), response)


# Poll here after a 202. Works for both /ask and /search/hybrid requests.
@router.get('/ask/{request_id}')
def ask_status(request_id: str, response: Response, user: dict = Depends(current_user)) -> dict:
    row = qa.get(request_id)
    if row is None:
        raise HTTPException(status_code=404, detail='Request not found')
    return respond(row, response)


# Keyword plus vector search with the scores of both, so the fusion can be inspected.
@router.get('/search/hybrid')
def hybrid_search(
    response: Response,
    q: str = Query(min_length=1, max_length=300),
    site: str | None = Query(None, max_length=50),
    k: int = Query(10, ge=1, le=50),
    profile: Literal['A', 'B'] | None = Query(None),
    user: dict = Depends(current_user),
) -> dict:
    need_rag()
    request_id = qa.create('search', q, {'site': site, 'k': k, 'profile': profile}, user['id'])
    return respond(qa.wait_for(request_id, get_settings().qa_wait_s), response)


@router.get('/rag/dlq')
def dead_letters(user: dict = Depends(current_user)) -> list[dict]:
    return qa.list_dead_letters()


@router.post('/rag/dlq/{dlq_id}/retry')
def retry(dlq_id: int, user: dict = Depends(require_admin)) -> dict:
    if not qa.retry_dead_letter(dlq_id):
        raise HTTPException(status_code=404, detail='Dead letter not found or not retryable')
    return {'queued': True}
