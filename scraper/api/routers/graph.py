import re

from fastapi import APIRouter, Depends, HTTPException, Query

import scraper.graph.traverse as traverse
from scraper.api.deps import current_user
from scraper.common.config import get_settings
from scraper.common.db import pool

router = APIRouter(prefix='/graph', tags=['graph'])
EDGE_TYPE = re.compile(r'^[A-Z_]{3,40}$')


def need_graph() -> None:
    if not get_settings().graph_enabled:
        raise HTTPException(
            status_code=503, detail='The graph is not enabled (set GRAPH_ENABLED=true)'
        )


@router.get('/nodes')
def search(
    q: str = Query(min_length=1, max_length=100),
    limit: int = Query(20, ge=1, le=50),
    user: dict = Depends(current_user),
) -> dict:
    need_graph()
    with pool().connection() as conn:
        return {'nodes': traverse.search_nodes(conn, q, limit)}


@router.get('/nodes/{node_id}')
def node(node_id: int, user: dict = Depends(current_user)) -> dict:
    need_graph()
    with pool().connection() as conn:
        found = traverse.node_detail(conn, node_id)
    if found is None:
        raise HTTPException(status_code=404, detail='Node not found')
    return found


# The subgraph around a node. depth 1 to 3; edge_types is a comma-separated list such as DEPENDS_ON,HAS_KEYWORD.
@router.get('/nodes/{node_id}/neighbors')
def neighbors(
    node_id: int,
    depth: int = Query(1, ge=1, le=3),
    edge_types: str | None = Query(None, max_length=200),
    limit: int = Query(100, ge=1, le=300),
    user: dict = Depends(current_user),
) -> dict:
    need_graph()
    types = [t for t in (edge_types or '').split(',') if t] or None
    if types and not all(EDGE_TYPE.match(t) for t in types):
        raise HTTPException(status_code=422, detail='edge_types must be upper-case relation names')
    with pool().connection() as conn:
        sub = traverse.neighbors(conn, node_id, depth=depth, edge_types=types, limit=limit)
    if not sub['nodes']:
        raise HTTPException(status_code=404, detail='Node not found')
    return sub


@router.get('/edges/{edge_id}/evidence')
def evidence(edge_id: int, user: dict = Depends(current_user)) -> dict:
    need_graph()
    with pool().connection() as conn:
        rows = traverse.edge_evidence(conn, edge_id)
    if rows is None:
        raise HTTPException(status_code=404, detail='Edge not found')
    return {'evidence': rows}
