from scraper.crawler.celery_app import app
from scraper.graph import community_reports, extractor, lookalikes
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


@app.task(bind=True, name='graph.community_report', queue='extract', max_retries=None)
def community_report_task(self, community_id: int) -> None:
    run_job(
        self,
        'extract',
        'community_report',
        community_id,
        lambda: community_reports.write_report(community_id),
    )


@app.task(bind=True, name='graph.resolve_lookalikes', queue='extract', max_retries=None)
def resolve_lookalikes_task(self, groups: list[list[int]]) -> None:
    run_job(
        self,
        'extract',
        'resolve_lookalikes',
        groups,
        lambda: lookalikes.resolve_batch(groups),
    )
