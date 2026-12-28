"""Values of the import report and ``value_check`` (plan L5 §3.6).

Report form of a value (``ggb_value``, ``native_value``): ``{"kind": k,
"value": v}`` with

- ``point`` — ``[x, y]``; ``number`` — a float; ``angle`` — radians;
- ``line`` — normalized coefficients ``[a, b, c]`` of ``a·x + b·y + c = 0``
  (``a² + b² = 1``, the first non-zero of ``a``, ``b`` positive) — also the
  carrier of a segment or a ray in the XML;
- ``segment``, ``vector`` — ``[[x1, y1], [x2, y2]]``; ``ray`` —
  ``{"origin", "direction"}`` (unit); ``circle`` — ``{"center", "radius"}``;
  ``conic`` — the six GGB matrix entries; ``arc`` — ``{"center", "radius",
  "a0", "a1"}``; ``polygon`` — the vertices;
- ``text`` — ``{"kind": "text", "text", "anchor": [x, y] | null}``.
- ``function`` — ``{expr, refs: [number values], domain: [min|null, max|null]}``;
  checked by source definition and ordered binding identity in ggb_function,
  not by generic numeric comparison or successful evaluation alone.

:func:`compare` measures a native value against an expected one by its
kind (distance of points, coefficients of lines, centre and radius, vertices,
the difference of numbers, angles on the circle) and returns ``(status,
delta)``: ``passed`` within ``tol``, ``failed`` otherwise, ``not_checked``
when the kinds do not meet. ``tol.import = 1e-6·S`` (``S`` — scene scale,
spike C2: GeoGebra writes doubles in full, the classic values agree to
≤ 1e-12·S). Saved conic matrices use the same relative tolerance in the
dimensionless frame of the evaluated curve instead of the scene frame.
"""
from __future__ import annotations

import copy
import math
from fractions import Fraction

__all__ = ['TOL_IMPORT', 'compare', 'native_report_value', 'line_coefficients', 'circle_from_matrix',
           'classic_report_value']

TOL_IMPORT = 1e-6          # · S


def _f(v) -> float:
    return float(v)


def finite_xy(coords):
    """The first two coordinates of a flat point, or no usable position."""
    if getattr(coords, 'ndim', 1) != 1:
        return None
    try:
        x, y = map(float, coords[:2])
    except (TypeError, ValueError, OverflowError):
        return None
    return [x, y] if math.isfinite(x) and math.isfinite(y) else None


def line_coefficients(a: float, b: float, c: float):
    """Normalized ``[a, b, c]`` (``None`` for a degenerate line)."""
    n = math.hypot(a, b)
    if math.isinf(n) and all(math.isfinite(v) for v in (a, b, c)):
        scale = max(abs(a), abs(b))
        a, b, c = a / scale, b / scale, c / scale
        n = math.hypot(a, b)
    if not (math.isfinite(n) and n > 0 and math.isfinite(c)):
        return None
    a, b, c = a / n, b / n, c / n
    if a < -1e-15 or (abs(a) <= 1e-15 and b < 0):
        a, b, c = -a, -b, -c
    return [a, b, c]


def _line_through(p, d):
    """Coefficients of the line through ``p`` along ``d``."""
    a, b = -float(d[1]), float(d[0])
    return line_coefficients(a, b, -(a * float(p[0]) + b * float(p[1])))


def circle_from_matrix(m):
    """``{"center", "radius"}`` of a GGB conic matrix ``A0…A5`` that is a
    circle (``A0 = A1``, ``A3 = 0``), else ``None``."""
    a0, a1, a2, a3, a4, a5 = (float(v) for v in m)
    if a0 == 0 or abs(a0 - a1) > 1e-9 * max(abs(a0), abs(a1)) or abs(a3) > 1e-9 * abs(a0):
        return None
    cx, cy = -a4 / a0, -a5 / a0
    r2 = cx * cx + cy * cy - a2 / a0
    if not (r2 >= 0 and math.isfinite(r2)):
        return None
    return {'center': [cx, cy], 'radius': math.sqrt(r2)}


def native_report_value(type_: str, value):
    """A kernel value of an element of ``type_`` in report form (``None`` when
    the kind has no report form)."""
    if value is None:
        return None
    try:
        if type_ == 'point':
            return {'kind': 'point', 'value': finite_xy((value['x'], value['y']))}
        if type_ in ('segment', 'vector'):
            return {'kind': type_, 'value': [[_f(v) for v in value['a']], [_f(v) for v in value['b']]]}
        if type_ == 'line':
            return {'kind': 'line', 'value': _line_through(value['p'], value['dir'])}
        if type_ == 'ray':
            d = value['dir']
            n = math.hypot(_f(d[0]), _f(d[1])) or 1.0
            return {'kind': 'ray', 'value': {'origin': [_f(v) for v in value['origin']],
                                             'direction': [_f(d[0]) / n, _f(d[1]) / n]}}
        if type_ == 'circle':
            return {'kind': 'circle', 'value': {'center': [_f(v) for v in value['c']], 'radius': _f(value['r'])}}
        if type_ in ('arc', 'sector'):
            return {'kind': 'arc', 'value': {'center': [_f(v) for v in value['c']], 'radius': _f(value['r']),
                                             'a0': _f(value['a0']), 'a1': _f(value['a1'])}}
        if type_ == 'polygon':
            return {'kind': 'polygon', 'value': [[_f(x), _f(y)] for x, y in value['vertices']]}
        if type_ == 'conic':
            from ..kernel.conic import matrix
            m = matrix(value)
            entries = [m[0][0], m[1][1], m[2][2], m[0][1], m[0][2], m[1][2]]
            return {'kind': 'conic', 'value': entries} if all(map(math.isfinite, entries)) else None
        if type_ == 'number':
            kind = 'angle' if value.get('unit') == 'angle' else 'number'
            return {'kind': kind, 'value': _f(value['value'])}
        if type_ == 'function':
            return {'kind': 'function', 'value': copy.deepcopy(value)}
        if type_ == 'angle':
            return {'kind': 'angle', 'value': _f(value['size'])}
    except (KeyError, TypeError, ValueError, IndexError, ArithmeticError):
        return None
    return None


_KIND_OF_TYPE = {'point': 'point', 'segment': 'segment', 'vector': 'vector', 'line': 'line', 'ray': 'ray',
                 'circle': 'circle', 'arc': 'arc', 'sector': 'arc', 'polygon': 'polygon', 'number': 'number',
                 'angle': 'angle', 'conic': 'conic'}


def classic_report_value(type_: str, data):
    """The value of a classic data object in report form (through the bridge's
    ``from_classic``); ``{"kind", "value": None}`` — undefined in the classic
    (an intersection that does not exist, a number that is ``nan`` or
    infinite); ``None`` when the kind has no form."""
    if data is None:
        kind = _KIND_OF_TYPE.get(type_)
        return {'kind': kind, 'value': None} if kind else None
    try:
        if type_ == 'conic' and hasattr(data, 'matrix'):
            m = data.matrix
            return {'kind': 'conic', 'value': [float(m[i][j]) for i, j in ((0, 0), (1, 1), (2, 2), (0, 1), (0, 2), (1, 2))]}
        from ..kernel.bridge import from_classic
        out = native_report_value(type_, from_classic(type_, data))
    except Exception:       # noqa: BLE001 — a classic object of another kind: no value
        return None
    if out is not None and out['kind'] in ('number', 'angle') and not math.isfinite(out['value']):
        return {'kind': out['kind'], 'value': None}      # nan, inf: no value, as an undefined one of the kernel
    return out


def _dist(p, q) -> float:
    return math.hypot(_f(p[0]) - _f(q[0]), _f(p[1]) - _f(q[1]))


def _angle_diff(a: float, b: float) -> float:
    d = (a - b) % (2 * math.pi)
    return min(d, 2 * math.pi - d)


def _compare_conic(saved, value, tol):
    """Compare the saved polynomial in the dimensionless frame of the native curve."""
    if not all(map(math.isfinite, saved)):
        return 'not_checked', None
    ux, uy = map(Fraction, value['axis'])
    if value.get('kind') == 'parabola':
        a = b = Fraction(value['p'])
        center = value['vertex']
        model = (0, 1, 0, 0, -1, 0)  # y² - 2x
    else:
        a = Fraction(value['a'])
        b = Fraction(value['b'])
        center = value['c']
        model = (1, -1 if value.get('kind') == 'hyperbola' else 1, -1, 0, 0, 0)
    x = (a * ux, a * uy, 0)
    y = (-b * uy, b * ux, 0)
    origin = (*map(Fraction, center), 1)

    # Exact arithmetic avoids new cancellation when moving a far-away
    # matrix. It cannot recover bits already rounded off in the XML.
    coeffs = tuple(map(Fraction, saved))
    uncertainty = tuple(Fraction(math.ulp(v)) / 2 for v in saved)

    def entry(left, right):
        x1, y1, w1 = left
        x2, y2, w2 = right
        weights = (x1*x2, y1*y2, w1*w2, x1*y2 + y1*x2, x1*w2 + w1*x2, y1*w2 + w1*y2)
        return (sum(w * c for w, c in zip(weights, coeffs)),
                sum(abs(w) * e for w, e in zip(weights, uncertainty)))

    coeffs_local, errors = zip(*(entry(u, v) for u, v in
                               ((x, x), (y, y), (origin, origin), (x, y), (x, origin), (y, origin))))
    pivot = max((i for i, v in enumerate(model) if v), key=lambda i: abs(coeffs_local[i]) - errors[i])
    factor = coeffs_local[pivot] * model[pivot]
    lower, upper = abs(factor) - errors[pivot], abs(factor) + errors[pivot]
    if lower <= 0:
        return 'not_checked', None
    tolerance = Fraction(tol)
    residuals = [abs(c - v * factor) for c, v in zip(coeffs_local, model)]
    bounds = [(r, e + abs(v) * errors[pivot]) for i, (r, e, v) in
              enumerate(zip(residuals, errors, model)) if i != pivot]
    # A pass must survive the entire rounding interval, not just its midpoint.
    if any(r - e > tolerance * upper for r, e in bounds):
        status = 'failed'
    elif all(r + e <= tolerance * lower for r, e in bounds):
        status = 'passed'
    else:
        return 'not_checked', None
    try:
        delta = float(max(residuals) * max(a, b) / abs(factor))
    except OverflowError:
        delta = None
    return status, delta


def _delta(expected: dict, actual: dict, scale: float):
    """The discrepancy in world units (``None`` — the kinds do not compare)."""
    ek, ak = expected.get('kind'), actual.get('kind')
    ev, av = expected.get('value'), actual.get('value')
    if ev is None or av is None:
        return None
    if ek == 'point' and ak == 'point':
        return _dist(ev, av)
    if ek == 'circle' and ak == 'conic':
        circle = circle_from_matrix(av)
        return math.inf if circle is None else max(_dist(ev['center'], circle['center']), abs(ev['radius'] - circle['radius']))
    if ek in ('number',) and ak in ('number', 'angle'):
        return abs(_f(ev) - _f(av)) * scale / max(1.0, scale, abs(_f(ev)))
    if ek == 'angle' and ak in ('angle', 'number'):
        a = _f(av)
        d = _angle_diff(_f(ev), a)
        if expected.get('range') in ('minor', 'reflex'):
            # <angleStyle val="1|2"> (not reflex / reflex): GGB files hold either the ccw size native keeps
            # or the size shown within 0–180° / 180–360°; the same angle either way
            a %= 2 * math.pi
            shown = min(a, 2 * math.pi - a) if expected['range'] == 'minor' else max(a, 2 * math.pi - a)
            d = min(d, _angle_diff(_f(ev), shown))
        return d * scale
    if ek == 'line':
        if ak == 'line':
            other = av
        elif ak in ('segment', 'vector'):
            other = _line_through(av[0], [av[1][0] - av[0][0], av[1][1] - av[0][1]])
        elif ak == 'ray':
            other = _line_through(av['origin'], av['direction'])
        else:
            return None
        if other is None:
            return math.inf
        # A normal with an almost zero leading coefficient can change
        # canonical sign under rounding without changing the saved line.
        return min(max(abs(ev[0] - sign * other[0]) * scale,
                       abs(ev[1] - sign * other[1]) * scale, abs(ev[2] - sign * other[2]))
                   for sign in (1, -1))
    if ek == 'vector' and ak == ek and expected.get('components'):
        return _dist([ev[1][i] - ev[0][i] for i in range(2)],
                     [av[1][i] - av[0][i] for i in range(2)])
    if ek in ('segment', 'vector') and ak == ek:
        ends = max(_dist(ev[0], av[0]), _dist(ev[1], av[1]))
        return max(ends, abs(_dist(*ev) - _dist(*av))) if ek == 'segment' else ends
    if ek == 'ray' and ak == 'ray':
        return max(_dist(ev['origin'], av['origin']), _dist(ev['direction'], av['direction']) * scale)
    if ek == 'circle' and ak in ('circle', 'arc'):
        return max(_dist(ev['center'], av['center']), abs(_f(ev['radius']) - _f(av['radius'])))
    if ek == 'arc' and ak == 'arc':
        r = max(_f(ev['radius']), 0.0)
        return max(_dist(ev['center'], av['center']), abs(_f(ev['radius']) - _f(av['radius'])),
                   _angle_diff(_f(ev['a0']), _f(av['a0'])) * r,
                   abs((_f(ev['a1']) - _f(ev['a0'])) - (_f(av['a1']) - _f(av['a0']))) * r)
    if ek == 'polygon' and ak == 'polygon':
        if len(ev) != len(av):
            return math.inf
        return max((_dist(p, q) for p, q in zip(ev, av)), default=0.0)
    return None


def compare(expected, actual, scale: float, *, tol: float = TOL_IMPORT, conic=None):
    """``(status, delta)`` of ``actual`` (native, report form or ``None`` —
    undefined) against ``expected`` (report form; ``{"kind": k, "value":
    None}`` — undefined in GeoGebra). For saved conic matrices, ``conic``
    provides the evaluated frame without a lossy world-matrix round-trip."""
    if expected is None:
        return 'not_checked', None
    if expected.get('value') is None:
        return ('passed', 0.0) if actual is None and conic is None else ('failed', None)
    if conic is not None and expected.get('kind') == 'conic':
        return _compare_conic(expected['value'], conic, tol)
    if actual is None:
        return 'failed', None
    delta = _delta(expected, actual, scale)
    if delta is None:
        return 'not_checked', None
    if not math.isfinite(delta):
        return 'failed', None
    return ('passed' if delta <= tol * scale else 'failed'), delta
