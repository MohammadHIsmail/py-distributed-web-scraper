from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from scraper.api.deps import current_user
from scraper.api.queries import documents

router = APIRouter(tags=['documents'])


# Read-only endpoints for any logged-in user; the SQL lives in queries/documents.py.
@router.get('/documents')
def list_documents(
    site: str | None = None,
    status: Literal['active', 'removed'] = 'active',
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: dict = Depends(current_user),
) -> dict:
    return documents.list_documents(site, status, limit, offset)


# The current version with its blocks and links; 404 when the document does not exist.
@router.get('/documents/{document_id}')
def get_document(document_id: UUID, user: dict = Depends(current_user)) -> dict:
    doc = documents.get_document(document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail='Document not found')
    return doc


# The history of one document: every version ever stored, newest first.
@router.get('/documents/{document_id}/versions')
def list_versions(document_id: UUID, user: dict = Depends(current_user)) -> list[dict]:
    return documents.list_versions(document_id)


# One specific past version; 404 when that version number does not exist.
@router.get('/documents/{document_id}/versions/{number}')
def get_version(document_id: UUID, number: int, user: dict = Depends(current_user)) -> dict:
    version = documents.get_version(document_id, number)
    if version is None:
        raise HTTPException(status_code=404, detail='Version not found')
    return version


# The raw HTML exactly as fetched; it is kept even when the page failed validation.
@router.get('/pages/{page_id}/raw')
def raw_page(page_id: int, user: dict = Depends(current_user)) -> dict:
    row = documents.get_raw_page(page_id)
    if row is None:
        raise HTTPException(status_code=404, detail='No fetch stored for this page')
    return row
