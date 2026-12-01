import psycopg
import pytest

from scraper.crawler import tasks
from scraper.crawler.fetch import RetryableError
from scraper.crawler.ratelimit import RateLimitTimeout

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


# The database goes away while the job is already running: the job is put back, and the failed
# database call does not count as a failed attempt of the page.
def test_a_database_outage_during_the_job_puts_the_job_back(monkeypatch):
    runs = []
    failures = []

    def run(crawl_id, url, depth, redelivered):
        runs.append(url)
        if len(runs) < 3:  # the database is down for the first two runs
            raise outage()

    monkeypatch.setattr(tasks.state, 'begin', lambda crawl_id, url: 1)
    monkeypatch.setattr(tasks.pipeline, 'run', run)
    monkeypatch.setattr(tasks.state, 'record_failure', lambda *args: failures.append(args))
    result = tasks.process_url.apply(args=['crawl-1', URL, 0])
    assert result.successful()
    assert len(runs) == 3
    assert failures == []


# The failure handling needs the database too. When that call fails, the job must not be lost.
def test_a_database_outage_while_recording_a_failure_puts_the_job_back(monkeypatch):
    runs = []
    recorded = []

    def run(crawl_id, url, depth, redelivered):
        runs.append(url)
        if len(runs) == 1:
            raise RetryableError('HTTP 503')

    def record_failure(crawl_id, url, error):
        recorded.append(error)
        if len(recorded) == 1:  # the database is still down when the failure is recorded
            raise outage()

    monkeypatch.setattr(tasks.state, 'begin', lambda crawl_id, url: 1)
    monkeypatch.setattr(tasks.pipeline, 'run', run)
    monkeypatch.setattr(tasks.state, 'record_failure', record_failure)
    result = tasks.process_url.apply(args=['crawl-1', URL, 0])
    assert result.successful()
    assert len(runs) >= 2  # the job ran again instead of being lost


# The site's rate limit is busy: the worker gives the job back instead of sitting on it. This is not a
# failed attempt, so the attempt that begin() counted is released and no failure is recorded.
def test_a_busy_rate_limit_gives_the_job_back_without_counting_a_failed_attempt(monkeypatch):
    runs = []
    released = []
    failures = []

    def run(crawl_id, url, depth, redelivered):
        runs.append(url)
        if len(runs) < 3:  # the limit is busy for the first two tries
            raise RateLimitTimeout('t.test', 4.0)

    monkeypatch.setattr(tasks.state, 'begin', lambda crawl_id, url: 1)
    monkeypatch.setattr(tasks.state, 'release', lambda crawl_id, url: released.append(url))
    monkeypatch.setattr(tasks.state, 'record_failure', lambda *args: failures.append(args))
    monkeypatch.setattr(tasks.pipeline, 'run', run)
    result = tasks.process_url.apply(args=['crawl-1', URL, 0])
    assert result.successful()
    assert len(runs) == 3
    assert len(released) == 2
    assert failures == []
