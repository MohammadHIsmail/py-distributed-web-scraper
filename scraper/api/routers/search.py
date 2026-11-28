from fastapi import APIRouter, Depends, Query

from scraper.api.deps import current_user
from scraper.api.queries import search as search_queries

router = APIRouter(tags=['search'])


# The length limits and the capped page size stop one request from asking the database for too much.
@router.get('/search')
def search(
    q: str = Query(min_length=1, max_length=200),
    site: str | None = None,
    limit: int = Query(10, ge=1, le=50),
    offset: int = Query(0, ge=0),
    user: dict = Depends(current_user),
) -> list[dict]:
    return search_queries.search_documents(q, site, limit, offset)
