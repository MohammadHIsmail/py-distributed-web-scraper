# Queues the indexing job for one new version. Sent by task name, so this module needs no model code.
def enqueue_index(version_id: int, profile: str | None = None) -> None:
    from scraper.crawler.celery_app import app

    app.send_task('rag.index_version', args=[version_id, profile], queue='embed')
