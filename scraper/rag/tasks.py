from scraper.crawler.celery_app import app
from scraper.rag import indexer
from scraper.rag.retry import run_job


@app.task(bind=True, name='rag.index_version', queue='embed', max_retries=None)
def index_version_task(self, version_id: int, profile: str | None = None) -> None:
    run_job(
        self,
        'embed',
        'index_version',
        [version_id, profile],
        lambda: indexer.index_version(version_id, profile),
    )
