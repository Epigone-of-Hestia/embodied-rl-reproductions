"""Synchronization-aware timer. GPU callers must supply a real synchronize fn."""
import math
import statistics
import time


def summary(samples):
    if not samples or any(not math.isfinite(x) or x < 0 for x in samples):
        raise ValueError('Need finite nonnegative samples')
    ordered = sorted(samples)
    return {'samples': len(samples), 'median_ms': statistics.median(samples),
            'p95_ms': ordered[math.ceil(0.95 * len(ordered)) - 1], 'p95_method': 'nearest_rank'}


def timed_call(call, synchronize, clock=time.perf_counter):
    synchronize()
    start = clock()
    value = call()
    synchronize()
    return value, (clock() - start) * 1000


def repeat_fixed(call, synchronize, warmup=5, repeats=20):
    if warmup < 0 or repeats < 1:
        raise ValueError('Invalid repeat counts')
    for _ in range(warmup):
        call()
    synchronize()
    samples = [timed_call(call, synchronize)[1] for _ in range(repeats)]
    return {'warmup': warmup, 'samples_ms': samples, **summary(samples)}

