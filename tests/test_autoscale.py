from scraper.crawler.autoscale import desired_workers


# The worker count follows the queue depth, between a minimum of 1 and a maximum of 8.
def test_empty_queue_uses_the_minimum():
    assert desired_workers(0) == 1


def test_queue_depth_sets_the_worker_count():
    assert desired_workers(120) == 3


def test_the_maximum_is_respected():
    assert desired_workers(100000) == 8
