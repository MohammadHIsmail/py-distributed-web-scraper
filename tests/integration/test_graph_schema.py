import psycopg
import pytest
from psycopg.types.json import Jsonb

from scraper.common.db import pool

DOC = '00000000-0000-0000-0000-000000000001'
EVIDENCE = (
    'INSERT INTO kg_evidence (node_id, edge_id, document_id, document_version, source_url, span) '
    'VALUES (%s, %s, %s, 1, %s, %s)'
)


def node(conn, key):
    return conn.execute(
        "INSERT INTO kg_node (type, key, name, squeezed) VALUES ('Package', %s, %s, %s) RETURNING id",
        (key, key, key),
    ).fetchone()['id']


def test_node_identity_edge_uniqueness_and_evidence_rule():
    with pool().connection() as conn:
        a, b = node(conn, 'crates:a'), node(conn, 'crates:b')
        with pytest.raises(psycopg.errors.UniqueViolation), conn.transaction():
            node(conn, 'crates:a')  # (type, key) is unique
        add = "INSERT INTO kg_edge (type, src_id, dst_id, props) VALUES ('DEPENDS_ON', %s, %s, %s)"
        conn.execute(add, (a, b, Jsonb({})))
        with pytest.raises(psycopg.errors.UniqueViolation), conn.transaction():
            conn.execute(add, (a, b, Jsonb({})))  # the same edge twice
        conn.execute(add, (a, b, Jsonb({'kind': 'build'})))  # different props: a different edge
        edge = conn.execute('SELECT id FROM kg_edge LIMIT 1').fetchone()['id']
        conn.execute(EVIDENCE, (a, None, DOC, 'u', 's'))  # exactly one target: accepted
        with pytest.raises(psycopg.errors.CheckViolation), conn.transaction():
            conn.execute(EVIDENCE, (None, None, DOC, 'u', 's2'))  # no target
        with pytest.raises(psycopg.errors.CheckViolation), conn.transaction():
            conn.execute(EVIDENCE, (a, edge, DOC, 'u', 's3'))  # two targets
