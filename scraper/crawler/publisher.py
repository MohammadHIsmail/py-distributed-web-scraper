from scraper.crawler.celery_app import app as celery_app


# The only place that sends crawl jobs to RabbitMQ, so tests can replace this one function.
def publish_url(crawl_id: str, url: str, depth: int) -> None:
    celery_app.send_task('crawl.process_url', args=[str(crawl_id), url, depth], queue='crawl')
