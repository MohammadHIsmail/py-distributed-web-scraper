from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from scraper.api.deps import current_user, require_admin
from scraper.api.queries import crawls as crawl_queries
from scraper.api.schemas import StartCrawl
from scraper.crawler.control import requeue_stale, retry_dead_letter, start_crawl

router = APIRouter(tags=['crawls'])


# Any logged-in user can read. Only the admin role can start crawls or retry jobs (require_admin).
@router.get('/sites')
def sites(user: dict = Depends(current_user)) -> list[dict]:
    return crawl_queries.list_sites()


# 202 Accepted: the crawl is only queued here; the workers do the actual work afterwards.
@router.post('/crawls', status_code=202)
def create_crawl(body: StartCrawl, user: dict = Depends(require_admin)) -> dict:
    try:
        return {'id': start_crawl(body.site_key, body.mode, user['id'])}
    # start_crawl raises ValueError for an unknown site.
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


# Newest first and paged with a capped limit. Each crawl carries total and finished for its progress bar.
@router.get('/crawls')
def list_crawls(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: dict = Depends(current_user),
) -> list[dict]:
    return crawl_queries.list_crawls(limit, offset)


# The UUID type makes FastAPI answer 422 for a malformed id before the route runs; an unknown id is 404.
@router.get('/crawls/{crawl_id}')
def get_crawl(crawl_id: UUID, user: dict = Depends(current_user)) -> dict:
    crawl = crawl_queries.get_crawl_detail(crawl_id)
    if crawl is None:
        raise HTTPException(status_code=404, detail='Crawl not found')
    return crawl


# Admin only. Re-queues the unfinished URLs of a running crawl that no worker has touched for stale_after_s
# seconds, for the case that their messages were lost (the broker was replaced). 404 for an unknown crawl.
@router.post('/crawls/{crawl_id}/requeue')
def requeue_crawl(
    crawl_id: UUID,
    stale_after_s: int = Query(300, ge=0, le=86400),
    user: dict = Depends(require_admin),
) -> dict:
    count = requeue_stale(str(crawl_id), stale_after_s)
    if count is None:
        raise HTTPException(status_code=404, detail='Crawl not found')
    return {'requeued': count}


# The dead-letter queue: jobs that failed every attempt. Admin only.
@router.get('/dlq')
def list_dlq(
    status: Literal['open', 'retried'] = 'open',
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user: dict = Depends(require_admin),
) -> list[dict]:
    return crawl_queries.list_dead_letters(status, limit, offset)


# 409 Conflict when the job does not exist or was already retried: a retry happens only once.
@router.post('/dlq/{job_id}/retry')
def retry_job(job_id: int, user: dict = Depends(require_admin)) -> dict:
    if not retry_dead_letter(job_id, user['id']):
        raise HTTPException(status_code=409, detail='Job not found or already retried')
    return {'ok': True}
