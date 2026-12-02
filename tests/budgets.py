"""CPU-time budgets for in-process, CPU-bound tests (seconds)."""
import gc
import math
import signal
from contextlib import contextmanager
from time import process_time as cpu_time


def percentile(samples, q):
    """Nearest-rank percentile."""
    ordered = sorted(samples)
    return ordered[max(0, math.ceil(q * len(ordered)) - 1)]


def cpu_samples(call, *, runs=20, warmup=1):
    """Measure warmed calls without unrelated cyclic garbage collection."""
    for _ in range(warmup):
        call()
    gc_enabled = gc.isenabled()
    if gc_enabled:
        gc.collect()
        gc.disable()
    try:
        samples = []
        for _ in range(runs):
            start = cpu_time()
            call()
            samples.append(cpu_time() - start)
        return samples
    finally:
        if gc_enabled:
            gc.enable()


def cpu_p95(call, *, runs=20, warmup=1):
    return percentile(cpu_samples(call, runs=runs, warmup=warmup), 0.95)


class CpuDeadlineExceeded(BaseException):
    """Not caught by application handlers for ordinary exceptions."""


@contextmanager
def cpu_deadline(seconds):
    """Interrupt a CPU-bound hang without charging time off the CPU."""
    def expired(signum, frame):
        raise CpuDeadlineExceeded(f'the operation used more than {seconds} s of CPU time')

    old = signal.signal(signal.SIGPROF, expired)
    try:
        signal.setitimer(signal.ITIMER_PROF, seconds)
        yield
    finally:
        signal.setitimer(signal.ITIMER_PROF, 0)
        signal.signal(signal.SIGPROF, old)
