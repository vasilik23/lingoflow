"""Bounded request-local concurrency for independent HTTP repository reads.

Never pass ORM work, writes or mutable request state. Owner tokens and
repository timeouts remain unchanged; no cross-request data is cached.
"""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor, wait
from contextvars import copy_context

_POOL_MAX_WORKERS = (8, 8, 4)
_POOL_LOCK = threading.Lock()
_POOLS: dict[int, ThreadPoolExecutor] = {}
_THREAD_STATE = threading.local()


def _get_pool(depth: int) -> ThreadPoolExecutor:
    pool = _POOLS.get(depth)
    if pool is not None:
        return pool
    with _POOL_LOCK:
        pool = _POOLS.get(depth)
        if pool is None:
            pool = ThreadPoolExecutor(
                max_workers=_POOL_MAX_WORKERS[depth],
                thread_name_prefix=f"lf-read-d{depth}",
            )
            _POOLS[depth] = pool
        return pool


def _run_in_worker(ctx, next_depth: int, operation):
    previous = getattr(_THREAD_STATE, "depth", 0)
    _THREAD_STATE.depth = next_depth
    try:
        return ctx.run(operation)
    finally:
        _THREAD_STATE.depth = previous


def shutdown_pools(*, wait_for_tasks: bool = True) -> None:
    """Cleanly shut down reusable worker pools (primarily for tests/shutdown)."""
    with _POOL_LOCK:
        pools = list(_POOLS.values())
        _POOLS.clear()
    for pool in pools:
        pool.shutdown(wait=wait_for_tasks)


def parallel_reads(*operations):
    if not operations:
        return ()
    if len(operations) == 1:
        return (operations[0](),)

    depth = getattr(_THREAD_STATE, "depth", 0)
    if depth < len(_POOL_MAX_WORKERS):
        pool = _get_pool(depth)
        futures = [
            pool.submit(_run_in_worker, copy_context(), depth + 1, operation)
            for operation in operations[1:]
        ]
        try:
            first = operations[0]()
        except BaseException:
            for future in futures:
                future.cancel()
            wait(futures)
            raise
        results = [first]
        try:
            for future in futures:
                results.append(future.result())
        except BaseException:
            for future in futures:
                future.cancel()
            wait(futures)
            raise
        return tuple(results)

    with ThreadPoolExecutor(
        max_workers=min(4, len(operations)),
        thread_name_prefix="lf-read-overflow",
    ) as overflow_pool:
        futures = [
            overflow_pool.submit(_run_in_worker, copy_context(), depth + 1, operation)
            for operation in operations
        ]
        return tuple(future.result() for future in futures)
