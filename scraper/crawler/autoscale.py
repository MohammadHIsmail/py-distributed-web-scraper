import math


# One worker per 50 queued jobs (rounded up), kept between min_workers and max_workers.
def desired_workers(
    queue_depth: int, jobs_per_worker: int = 50, min_workers: int = 1, max_workers: int = 8
) -> int:
    target = math.ceil(queue_depth / jobs_per_worker) if queue_depth > 0 else min_workers
    return max(min_workers, min(max_workers, target))
