import psycopg
import pytest

from scraper.crawler import tasks

URL = 'http://t.test/a'


def outage() -> psycopg.OperationalError:
    return psycopg.OperationalError('terminating connection due to administrator command')


@pytest.fixture(autouse=True)
def no_bookkeeping(monkeypatch):
    # after_job would touch the database; the job under test only has to reach it.
    monkeypatch.setattr(tasks.state, 'after_job', lambda crawl_id: None)


# apply() runs the task in this process, and Celery then runs each retry straight away, without waiting.
def test_a_database_outage_at_the_start_puts_the_job_back_instead_of_losing_it(monkeypatch):
    calls = []

    def begin(crawl_id, url):
        calls.append(url)
        if len(calls) < 3:  # the database is down for the first two tries
            raise outage()
        return None  # then it answers: the URL is already finished, so the job ends quietly

    monkeypatch.setattr(tasks.state, 'begin', begin)
    result = tasks.process_url.apply(args=['crawl-1', URL, 0])
    assert result.successful()
    assert len(calls) == 3


def test_a_database_that_stays_down_gives_up_after_the_retry_limit(monkeypatch):
    calls = []

    def begin(crawl_id, url):
        calls.append(url)
        raise outage()

    monkeypatch.setattr(tasks.state, 'begin', begin)
    result = tasks.process_url.apply(args=['crawl-1', URL, 0])
    assert result.failed()
    assert len(calls) == tasks.DB_RETRIES + 1  # the first try plus every retry
