from scraper.crawler.celery_app import app
from scraper.graph import extractor
from scraper.rag.retry import run_job


@app.task(bind=True, name='graph.extract_version', queue='extract', max_retries=None)
def extract_version_task(self, version_id: int) -> None:
    run_job(
        self,
        'extract',
        'extract_version',
        version_id,
        lambda: extractor.extract_version(version_id),
    )


@app.task(bind=True, name='graph.extract_chunk', queue='extract', max_retries=None)
def extract_chunk_task(self, chunk_id: int) -> None:
    run_job(self, 'extract', 'extract_chunk', chunk_id, lambda: extractor.extract_chunk(chunk_id))
