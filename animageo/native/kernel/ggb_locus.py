"""Adaptive chords of a verified circular GeoGebra locus.

Only the continuous run is a path. The isolated copies of the trace
before and after this run cannot be reached by projecting a point.
"""
from __future__ import annotations

import math

from .paths import Frame

MIN_STEP = 1e-8
MAX_STEP = math.tau / 128
MAX_PIXELS = 5.
MAX_VERTICES = 4096


def frame(value, turns, sx, sy, tol):
    """A polyline in the saved view, with a fractional link index as input."""
    from .ops.locus import SAMPLES

    samples = value['points']
    if (turns not in (1, 2) or sx <= 0 or sy <= 0 or not value['closed']
            or value['range'] != [0., math.tau] or len(samples) != SAMPLES or None in samples):
        return None
    a, b = samples[0], samples[SAMPLES // (2 * int(turns))]
    cx, cy = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    vx, vy = a[0] - cx, a[1] - cy
    if not all(math.isfinite(k) for k in (cx, cy, vx, vy, sx, sy)):
        return None

    def at(t):
        c, s = math.cos(turns*t), math.sin(turns*t)
        return cx + (vx*c - vy*s), cy + (vx*s + vy*c)

    if any(not math.dist(p, at(i*math.tau/SAMPLES)) <= tol for i, p in enumerate(samples)):
        return None
    if math.hypot(vx, vy) <= tol:
        return Frame('locus', vertices=((cx, cy), (cx, cy)))

    step = MIN_STEP
    t = -math.pi + step
    points = [at(t)]
    while step >= MIN_STEP:
        if t + step > math.pi:
            step *= .5
            continue
        x, y = at(t + step)
        a, b = points[-1]
        if abs(x - a)*sx > MAX_PIXELS or abs(y - b)*sy > MAX_PIXELS:
            step *= .5
            if step < MIN_STEP:
                return None
            continue
        if len(points) >= MAX_VERTICES:
            return None
        points.append((x, y))
        t += step
        step = min(step * 2, MAX_STEP)
    return Frame('polyline', vertices=tuple(points))
