"""The two branches of a cyclic quadrilateral's distance-product curve.

With a, b, c, d in cyclic order, |z-a||z-c| = |z-b||z-d| is the inverse
image of the unit circle under (z-a)(z-c)/((z-b)(z-d)). Fixing its phase
leaves a quadratic. A continuous choice of its square root distinguishes
the oval from the branch through infinity, independently of the viewport.
"""
from __future__ import annotations

import cmath
from dataclasses import dataclass
from itertools import combinations
import math

from .function import golden_min

SEGMENTS = 1024
PROJECTION_STEPS = 128


@dataclass(frozen=True)
class Profile:
    origin: complex
    scale: float
    b: complex
    c: complex
    d: complex
    sign: int
    longer_ac: bool

    def point(self, component, t):
        """Evaluate the selected sheet, with a pole on sheet zero at t=0."""
        t %= math.tau
        b, c, d = self.b, self.c, self.d
        if min(t, math.tau-t) <= 1.e-12:
            if component == 0:
                return None
            return self.origin + self.scale*(-b*d/(c-b-d))
        w = complex(math.cos(t), math.sin(t))
        u, v, h = 1-w, c-w*(b+d), -w*b*d
        disc = v*v-4*u*h
        # Both discriminant roots have modulus |a-c|/|b-d|. Factoring
        # out the longer diagonal squared leaves a product of two numbers
        # in the open right half-plane, away from the square-root cut.
        q = -c if self.longer_ac else w*(b-d)
        r = self.sign*q*cmath.sqrt(disc/(q*q))
        if component:
            r = -r
        # Use the product of the roots when the numerator would cancel.
        z = (v+r)/(2*u) if abs(v+r) >= abs(v-r) else 2*h/(v-r)
        return self.origin + self.scale*z

    def residual(self, point):
        z = (point-self.origin)/self.scale
        a, b, c, d = abs(z), abs(z-self.b), abs(z-self.c), abs(z-self.d)
        return self.scale*(abs(a*c-b*d)/max(1., a, b, c, d))

    def phase(self, point):
        z = (point-self.origin)/self.scale
        if z in (0., self.b, self.c, self.d) or not cmath.isfinite(z):
            return None
        # Use ratios: a target can be very far outside the view.
        w = (z/(z-self.b))*((z-self.c)/(z-self.d))
        return cmath.phase(w) % math.tau if cmath.isfinite(w) and w else None

    def bind(self, point):
        """Identify the component by the XML point, before any clipping."""
        t = self.phase(point)
        if t is None:
            return None
        p, q = self.point(0, t), self.point(1, t)
        return (0 if p is not None and abs(point-p) <= abs(point-q) else 1), t

    def project(self, component, target, tol):
        """Nearest phase on a fixed component, with exact inverse on the curve."""
        def distance(t):
            p = self.point(component, t)
            return math.inf if p is None else abs(target-p)

        initial = self.phase(target)
        candidates = []
        if initial is not None:
            distance0 = distance(initial)
            if distance0 <= tol:
                return initial
            candidates.append((distance0, initial))
        n = PROJECTION_STEPS
        grid = [(distance(math.tau*i/n), math.tau*i/n) for i in range(n)]
        candidates.extend(grid)
        for i, (cost, _) in enumerate(grid):
            if cost <= grid[i-1][0] and cost < grid[(i+1) % n][0]:
                t, value = golden_min(distance, math.tau*(i-1)/n, math.tau*(i+1)/n)
                candidates.append((value, t % math.tau))
        cost, t = min(candidates)
        return t if math.isfinite(cost) else None

    def samples(self, bounds):
        """Clip each sheet to the document window, never the exact path."""
        xmin, ymin, xmax, ymax = bounds
        out = []

        def inside(p):
            return p is not None and xmin <= p.real <= xmax and ymin <= p.imag <= ymax

        def emit(p):
            xy = None if p is None else [p.real, p.imag]
            if not out or out[-1] != xy:
                out.append(xy)

        for component in (0, 1):
            emit(None)
            prev, prev_t = None, 0.
            for i in range(SEGMENTS+1):
                t = math.tau*i/SEGMENTS
                p = self.point(component, t)
                if i and inside(prev) != inside(p):
                    lo, hi, edge = (prev_t, t, prev) if inside(prev) else (t, prev_t, p)
                    for _ in range(32):
                        mid = (lo+hi)/2
                        q = self.point(component, mid)
                        if inside(q):
                            lo, edge = mid, q
                        else:
                            hi = mid
                    emit(edge)
                emit(p if inside(p) else None)
                prev, prev_t = p, t
        return out


def profile(quad, tol):
    """A strict cyclic order with unequal diagonals certifies two sheets."""
    if not isinstance(quad, (list, tuple)) or len(quad) != 4:
        return None
    if any(not isinstance(p, (list, tuple)) or len(p) != 2 for p in quad):
        return None
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) for p in quad for v in p):
        return None
    try:
        points = [complex(x, y) for x, y in quad]
    except OverflowError:
        return None
    if not all(map(cmath.isfinite, points)):
        return None
    lengths = [math.hypot(x.real-y.real, x.imag-y.imag) for x, y in combinations(points, 2)]
    scale = max(lengths)
    if min(lengths) <= max(tol, 1.e-10*scale) or not math.isfinite(scale):
        return None
    origin = points[0]
    z = [(p-origin)/scale for p in points]
    _, b, c, d = z
    edges = [z[(i+1) % 4]-p for i, p in enumerate(z)]
    turns = [(edges[i-1].conjugate()*edges[i]).imag for i in range(4)]
    if not (min(turns) > 1.e-10 or max(turns) < -1.e-10):
        return None
    ratio = b*(d-c)/((b-c)*d)
    if ratio.real >= 0. or abs(ratio.imag) > 1.e-8*max(1., abs(ratio.real)):
        return None
    if abs(abs(c)-abs(b-d)) <= 1.e-8 or c-b-d == 0.:
        return None
    longer_ac = abs(c) > abs(b-d)
    q0 = -c if longer_ac else b-d
    sign = 1 if ((c-b-d)/q0).real >= 0 else -1
    return Profile(origin, scale, b, c, d, sign, longer_ac)


def frame(value, component, tol):
    """A phase on a chosen sheet, independent of the clipped display path."""
    from .paths import Frame

    if isinstance(component, bool) or component not in (0, 1):
        return None
    shape = profile(value.get('product'), tol)
    if shape is None:
        return None
    return Frame('ggb_product', curve={'profile': shape, 'component': component})
