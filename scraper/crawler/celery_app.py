from celery import Celery
from kombu import Queue

from scraper.common.config import get_settings

settings = get_settings()

app = Celery(
    'scraper',
    broker=settings.amqp_url,
    include=[
        'scraper.crawler.tasks',
        'scraper.rag.tasks',
        'scraper.rag.qa_task',
        'scraper.graph.tasks',
    ],
)
app.conf.update(
    task_default_queue='crawl',
    task_queues=(
        Queue('crawl', durable=True),
        Queue('embed', durable=True),
        Queue('extract', durable=True),
        Queue('qa', durable=True),
    ),
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_ignore_result=True,
    task_serializer='json',
    accept_content=['json'],
    broker_heartbeat=10,
    broker_connection_retry_on_startup=True,
    broker_transport_options={'confirm_publish': True},
)
