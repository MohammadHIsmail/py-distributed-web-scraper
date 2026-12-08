# The only RAG module the API imports. It needs no model code: it publishes by task name

import time
import uuid

from psycopg.types.json import Jsonb

from scraper.common.db import pool
from scraper.crawler.celery_app import app


def get(request_id: str) -> dict | None:
    with pool().connection() as conn:
        return conn.execute(
            'SELECT id, kind, question, options, status, result, error FROM qa_requests WHERE id = %s',
            (request_id,),
        ).fetchone()


def mark_failed(request_id: str, error: str) -> None:
    with pool().connection() as conn:
        conn.execute(
            "UPDATE qa_requests SET status = 'failed', error = %s, finished_at = now() "
            "WHERE id = %s AND status = 'queued'",
            (error[:1000], request_id),
        )


# Stores the request and queues the job. If the broker is down the request is marked failed at once,
# so the client gets an error instead of waiting for a job that does not exist.
def create(kind: str, question: str, options: dict, user_id: int) -> str:
    request_id = str(uuid.uuid4())
    with pool().connection() as conn:
        conn.execute(
            'INSERT INTO qa_requests (id, kind, question, options, created_by) VALUES (%s, %s, %s, %s, %s)',
            (request_id, kind, question, Jsonb(options), user_id),
        )
    try:
        app.send_task('rag.answer_request', args=[request_id], queue='qa')
    except Exception as exc:
        mark_failed(request_id, f'could not queue the job: {exc}')
    return request_id


# Polls the row until the job is done or the time is up; returns the latest row either way.
def wait_for(request_id: str, timeout_s: float, poll_s: float = 0.25) -> dict:
    deadline = time.monotonic() + timeout_s
    while True:
        row = get(request_id)
        if row['status'] != 'queued' or time.monotonic() >= deadline:
            return row
        time.sleep(poll_s)


# Maps a dead-lettered job name to its Celery task and queue, so it can be queued again.
RESEND = {
    'index_version': ('rag.index_version', 'embed'),
    'answer_request': ('rag.answer_request', 'qa'),
}


def list_dead_letters(limit: int = 100) -> list[dict]:
    with pool().connection() as conn:
        return conn.execute(
            'SELECT id, queue, job, arg, error, attempts, created_at, retried_at '
            'FROM model_dead_letters ORDER BY id DESC LIMIT %s',
            (limit,),
        ).fetchall()


# Queues a dead-lettered job again (the QA request is set back to queued first). False if not found.
def retry_dead_letter(dlq_id: int) -> bool:
    with pool().connection() as conn:
        row = conn.execute(
            'SELECT job, arg FROM model_dead_letters WHERE id = %s', (dlq_id,)
        ).fetchone()
        if row is None or row['job'] not in RESEND:
            return False
        if row['job'] == 'answer_request':
            conn.execute(
                "UPDATE qa_requests SET status = 'queued', error = NULL, finished_at = NULL WHERE id = %s",
                (row['arg'],),
            )
        conn.execute('UPDATE model_dead_letters SET retried_at = now() WHERE id = %s', (dlq_id,))
    task, queue = RESEND[row['job']]
    args = row['arg'] if isinstance(row['arg'], list) else [row['arg']]
    app.send_task(task, args=args, queue=queue)
    return True
