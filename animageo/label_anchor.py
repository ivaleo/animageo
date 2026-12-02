"""Where GeoGebra puts an element's label — the applet's own rule, per type.

GeoGebra draws a label with its LEFT edge on the BASELINE at a base point that
each ``Draw*`` class computes for its type, then adds the stored
``labelOffset`` (screen px). A label the user placed in the applet is only
reproduced if the renderer starts from that same base point: starting from a
type-agnostic spot (a segment's midpoint, bottom-centred) put hand-placed
labels onto the very line they label.

``ggb_label_anchor`` returns ``(anchor_xy, base_px)``:

* ``anchor_xy`` — the geometric point the label hangs off, construction units;
* ``base_px`` — the applet's fixed pixel step from it (x right, y UP), before
  ``labelOffset``.

The rules transcribe GeoGebra's ``DrawPoint`` / ``DrawSegment`` /
``DrawVectorModel`` / ``DrawRay`` / ``DrawPolygon`` / ``DrawConic`` /
``DrawConicPart`` and are checked against label ink measured on the live
applet (``tests/fixtures/label_anchor_types.*``). ``None`` means "no applet
rule to reproduce": a line's label depends on the applet WINDOW border, which
an export frame does not have, and angle labels follow animageo's own angle
logic.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .geo import construction as geo


def _unit(dx, dy):
    length = math.hypot(dx, dy)
    return (dx / length, dy / length, length) if length > 1e-12 else (0.0, 0.0, 0.0)


def _point(elem, construction, ptUnit_ggb):
    # DrawPoint: xLabel = x + 4, yLabel = yUL - pointSize with yUL = y - pointSize,
    # i.e. 4 px right and 2·pointSize px above the point.
    size = _source_size(elem, 'sourcePointSizePx', 'point_size')
    return elem.data.coords[:2], (4.0, 2.0 * size)


def _segment(elem, construction, ptUnit_ggb):
    # DrawSegment: midpoint + 16 px along the unit normal (Ay-By, Bx-Ax) in
    # screen coords (y down) → (dy, -dx)/|AB| with y up.
    p1, p2 = elem.data.endpoints
    ux, uy, length = _unit(float(p2[0] - p1[0]), float(p2[1] - p1[1]))
    mid = (np.asarray(p1[:2], dtype=float) + np.asarray(p2[:2], dtype=float)) / 2
    if length == 0.0:
        return mid, (0.0, -16.0)
    return mid, (16.0 * uy, -16.0 * ux)


def _vector(elem, construction, ptUnit_ggb):
    # DrawVectorModel: midpoint + (v_y, -v_x)/4 in screen coords, where v is
    # the direction scaled to the arrow factor (12 + thickness, or 3·thickness
    # from 8 up), capped at the vector's own screen length.
    p1, p2 = elem.data.endpoints
    ux, uy, length = _unit(float(p2[0] - p1[0]), float(p2[1] - p1[1]))
    mid = (np.asarray(p1[:2], dtype=float) + np.asarray(p2[:2], dtype=float)) / 2
    thickness = _source_size(elem, 'sourceLineThickness', 'line_thickness')
    factor = 12.0 + thickness if thickness < 8 else 3.0 * thickness
    if ptUnit_ggb:
        factor = min(factor, length * float(ptUnit_ggb))
    return mid, (-uy * factor / 4.0, ux * factor / 4.0)


def _source_size(elem, native_key, classic_key):
    source = getattr(elem, '_native_ggb_label_placement', None)
    if source is not None:
        return float(source.get(native_key, 5.0))
    raw = getattr(elem, 'ggb_raw', None) or {}
    try:
        return float(raw.get(classic_key, 5.0))
    except (TypeError, ValueError):
        return 5.0


def _ray(elem, construction, ptUnit_ggb):
    # DrawRay: start + v/2 + 16·(v_x, -v_y)/|v| in screen coords, v = the
    # ray's direction vector. For Ray(A, B) GeoGebra's direction is B - A, so
    # the anchor is the midpoint of A and B (the stored Line keeps only a unit
    # direction — the defining point comes from the command inputs).
    start = np.asarray(elem.data.start[:2], dtype=float)
    through = None
    state = getattr(construction, 'state', {}).get(elem.name) if construction is not None else None
    inputs = (state or {}).get('inputs') or []
    if len(inputs) >= 2:
        second = construction.element(inputs[1])
        data = getattr(second, 'data', None)
        if isinstance(data, geo.Point):
            through = np.asarray(data.coords[:2], dtype=float)
        elif isinstance(data, geo.Vector):
            through = start + np.asarray(data.direction[:2], dtype=float)
    if through is None:
        through = start + np.asarray(elem.data.direction[:2], dtype=float)
    ux, uy, length = _unit(*(through - start))
    if length == 0.0:
        return start, (0.0, -16.0)
    return (start + through) / 2, (16.0 * ux, -16.0 * uy)


def _polygon(elem, construction, ptUnit_ggb):
    # DrawPolygon: the plain average of the vertices, no pixel step.
    return np.mean(np.asarray(elem.data.vertices)[:, :2], axis=0), (0.0, 0.0)


def _ellipse_rule(center, a, b, rotation):
    # DrawConic.updateEllipse: local (-a/2, 0.85·b - 20/yscale) in the conic's
    # own axes, i.e. a point of the conic frame plus 20 px against its second
    # axis. A circle is the unrotated case.
    e0 = np.array([math.cos(rotation), math.sin(rotation)])
    e1 = np.array([-math.sin(rotation), math.cos(rotation)])
    anchor = np.asarray(center[:2], dtype=float) - (a / 2.0) * e0 + 0.85 * b * e1
    return anchor, (-20.0 * float(e1[0]), -20.0 * float(e1[1]))


def _circle(elem, construction, ptUnit_ggb):
    r = float(elem.data.radius)
    return _ellipse_rule(elem.data.center, r, r, 0.0)


def _conic(elem, construction, ptUnit_ggb):
    try:
        params = elem.data.as_ellipse()
    except Exception:
        params = None
    if not params:
        return None
    a, b = params['semi_axes']
    return _ellipse_rule(params['center'], float(a), float(b), float(params['rotation']))


def arc_mid_angle(elem):
    """Mid-parameter of the drawn arc/sector (the sweep its renderer draws)."""
    a1, a2 = elem.data.angles
    if isinstance(elem.data, geo.CircleSector):
        sweep = a2 - a1
    else:
        sweep = (a2 - a1) % (2 * math.pi)
    return a1 + sweep / 2.0


def _conic_part(elem, construction, ptUnit_ggb):
    # DrawConicPart: the arc point at the mid parameter, then (+6, -6) screen px.
    mid = arc_mid_angle(elem)
    c = np.asarray(elem.data.center[:2], dtype=float)
    r = float(elem.data.radius)
    return c + r * np.array([math.cos(mid), math.sin(mid)]), (6.0, 6.0)


# Order matters: Arc/CircleSector subclass Circle, Ray subclasses Line.
_RULES = (
    (geo.Point, _point),
    (geo.Segment, _segment),
    (geo.Vector, _vector),
    (geo.Ray, _ray),
    (geo.Polygon, _polygon),
    ((geo.Arc, geo.CircleSector), _conic_part),
    (geo.Circle, _circle),
    (geo.Conic, _conic),
)


def ggb_label_anchor(elem, construction=None, ptUnit_ggb=None):
    """``(anchor_xy, base_px)`` GeoGebra would start this element's label
    from, or ``None`` when there is no applet rule to reproduce."""
    data = getattr(elem, 'data', None)
    if data is None:
        return None
    for types, rule in _RULES:
        if isinstance(data, types):
            try:
                return rule(elem, construction, ptUnit_ggb)
            except Exception:
                return None
    return None


# ── Where on its element a label sits ────────────────────────────────────
#
# A GeoGebra labelOffset is screen px at the APPLET's zoom. Replayed wholly in
# font space (as a point label must be — a point has no extent), a label the
# user parked near a segment's endpoint drifts far past it once the export
# draws the figure at another scale. So an applet-placed label is re-attached
# to the point of its element nearest to where the applet drew it: that point
# scales with the figure, the rest of the offset stays in font space. A label
# inside a region (polygon, sector, the inside of a circle or an ellipse) is
# attached to its own spot of the region.

def _clamp_to_segment(p1, p2, xy):
    p1 = np.asarray(p1[:2], dtype=float)
    d = np.asarray(p2[:2], dtype=float) - p1
    length2 = float(d @ d)
    if length2 <= 1e-24:
        return p1
    t = min(max(float((xy - p1) @ d) / length2, 0.0), 1.0)
    return p1 + t * d


def _nearest_on_polyline(points, xy, closed=False):
    pts = [np.asarray(p[:2], dtype=float) for p in points]
    if closed:
        pts = pts + [pts[0]]
    best, best_d = None, math.inf
    for a, b in zip(pts, pts[1:]):
        q = _clamp_to_segment(a, b, xy)
        dist = float(np.linalg.norm(q - xy))
        if dist < best_d:
            best, best_d = q, dist
    return best


def _inside_polygon(points, xy):
    x, y = float(xy[0]), float(xy[1])
    inside = False
    pts = [np.asarray(p[:2], dtype=float) for p in points]
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def _on_circle(center, r, xy):
    c = np.asarray(center[:2], dtype=float)
    v = xy - c
    n = float(np.linalg.norm(v))
    return c + (np.array([r, 0.0]) if n < 1e-12 else v * (r / n))


def _in_span(angle, start, sweep):
    if sweep >= 0:
        return (angle - start) % (2 * math.pi) <= sweep + 1e-12
    return (start - angle) % (2 * math.pi) <= -sweep + 1e-12


def _arc_nearest(elem, xy):
    c = np.asarray(elem.data.center[:2], dtype=float)
    r = float(elem.data.radius)
    a1, a2 = elem.data.angles
    sweep = (a2 - a1) if isinstance(elem.data, (geo.CircleSector, geo.CircleSegment)) else (a2 - a1) % (2 * math.pi)
    v = xy - c
    if _in_span(math.atan2(v[1], v[0]), a1, sweep):
        return _on_circle(c, r, xy)
    ends = [c + r * np.array([math.cos(a), math.sin(a)]) for a in (a1, a1 + sweep)]
    return min(ends, key=lambda q: float(np.linalg.norm(q - xy)))


def _nearest_circle_segment(elem, xy):
    arc = _arc_nearest(elem, xy)
    c, r = elem.data.center[:2], elem.data.radius
    ends = [c + r * np.array([math.cos(a), math.sin(a)]) for a in elem.data.angles]
    chord = _clamp_to_segment(*ends, xy)
    return min((arc, chord), key=lambda q: float(np.linalg.norm(q - xy)))


def _nearest_segment_like(elem, xy):
    p1, p2 = elem.data.endpoints
    return _clamp_to_segment(p1, p2, xy)


def _nearest_ray(elem, xy):
    start = np.asarray(elem.data.start[:2], dtype=float)
    d = np.asarray(elem.data.direction[:2], dtype=float)
    n = float(np.linalg.norm(d))
    if n < 1e-12:
        return start
    d = d / n
    return start + max(0.0, float((xy - start) @ d)) * d


def _nearest_polygon(elem, xy):
    vertices = np.asarray(elem.data.vertices)[:, :2]
    if _inside_polygon(vertices, xy):
        return np.asarray(xy, dtype=float)
    return _nearest_on_polyline(vertices, xy, closed=True)


def _nearest_sector(elem, xy):
    c = np.asarray(elem.data.center[:2], dtype=float)
    r = float(elem.data.radius)
    a1, a2 = elem.data.angles
    v = xy - c
    if float(np.linalg.norm(v)) <= r and _in_span(math.atan2(v[1], v[0]), a1, a2 - a1):
        return np.asarray(xy, dtype=float)
    ends = [c + r * np.array([math.cos(a), math.sin(a)]) for a in (a1, a2)]
    candidates = [_arc_nearest(elem, xy), _clamp_to_segment(c, ends[0], xy), _clamp_to_segment(c, ends[1], xy)]
    return min(candidates, key=lambda q: float(np.linalg.norm(q - xy)))


def _nearest_circle(elem, xy):
    # Inside a closed curve the label belongs to the enclosed region (GeoGebra
    # itself parks a circle label inside, by the upper-left arc): attaching it
    # to the "nearest" arc point is unstable there and moves it across.
    c = np.asarray(elem.data.center[:2], dtype=float)
    r = float(elem.data.radius)
    if float(np.linalg.norm(xy - c)) <= r:
        return np.asarray(xy, dtype=float)
    return _on_circle(c, r, xy)


def _nearest_conic(elem, xy):
    try:
        params = elem.data.as_ellipse()
    except Exception:
        params = None
    if not params:
        return None
    a, b = (float(v) for v in params['semi_axes'])
    rot = float(params['rotation'])
    c = np.asarray(params['center'][:2], dtype=float)
    u = xy - c
    lx = u[0] * math.cos(rot) + u[1] * math.sin(rot)
    ly = -u[0] * math.sin(rot) + u[1] * math.cos(rot)
    if a > 0 and b > 0 and (lx / a) ** 2 + (ly / b) ** 2 <= 1.0:
        return np.asarray(xy, dtype=float)     # inside: the region, as for circles
    ts = np.linspace(0.0, 2 * math.pi, 721)
    local = np.stack([a * np.cos(ts), b * np.sin(ts)], axis=1)
    rotm = np.array([[math.cos(rot), -math.sin(rot)], [math.sin(rot), math.cos(rot)]])
    pts = c + local @ rotm.T
    return pts[int(np.argmin(np.linalg.norm(pts - xy, axis=1)))]


# Order matters as in _RULES. Points attach to themselves (no entry).
_NEAREST = (
    (geo.Segment, _nearest_segment_like),
    (geo.Vector, _nearest_segment_like),
    (geo.Ray, _nearest_ray),
    (geo.Polygon, _nearest_polygon),
    (geo.CircleSector, _nearest_sector),
    (geo.CircleSegment, _nearest_circle_segment),
    (geo.Arc, _arc_nearest),
    (geo.Circle, _nearest_circle),
    (geo.Conic, _nearest_conic),
)


def nearest_point(elem, xy, construction=None):
    """The point of ``elem``'s drawn geometry nearest to ``xy`` (a point inside
    a filled region is its own nearest point); ``None`` when the element has
    no extent to attach to (a point) or no rule for its type."""
    data = getattr(elem, 'data', None)
    if data is None:
        return None
    xy = np.asarray(xy[:2], dtype=float)
    for types, rule in _NEAREST:
        if isinstance(data, types):
            try:
                q = rule(elem, xy)
            except Exception:
                return None
            return None if q is None else np.asarray(q, dtype=float)
    return None


@dataclass(frozen=True)
class _GgbLabelSeat:
    spot: tuple
    origin: tuple
    center: tuple


def _ggb_label_seat(pos, base_px, offset_px, source_unit, style_unit,
                    source_font_px, font_px, ink, attach=None):
    """Place ink measured as (width, height, baseline depth) in world units.

    The source box selects a spot on the geometry. Only the residual travels
    in style pixels. On a font change, preserve the point of the source box
    facing that spot, even if it is in the interior of a face.
    """
    w, h, depth = ink
    if not math.isfinite(style_unit) or style_unit <= 0:
        raise ValueError('GeoGebra label placement requires a finite positive style unit')
    rel = (base_px[0] + float(offset_px[0]), base_px[1] + float(offset_px[1]))
    r = source_font_px / font_px if font_px > 1e-9 else 1.0
    if not math.isfinite(r) or r <= 0:
        raise ValueError('GeoGebra label placement requires a finite positive font ratio')
    if attach is not None and source_unit:
        g = float(source_unit)
        if not math.isfinite(g) or g <= 0:
            raise ValueError('GeoGebra label placement requires a finite positive source unit')
        w0_px, h0_px, d0_px = w * r * style_unit, h * r * style_unit, depth * r * style_unit
        center = (pos[0] + (rel[0] + w0_px / 2.0) / g,
                  pos[1] + (rel[1] - d0_px + h0_px / 2.0) / g)
        if not all(map(math.isfinite, center)):
            raise ValueError('Non-finite GeoGebra label attachment')
        spot = attach(center)
        if spot is not None:
            rel = (rel[0] + (float(pos[0]) - float(spot[0])) * g,
                   rel[1] + (float(pos[1]) - float(spot[1])) * g)
            pos = (float(spot[0]), float(spot[1]))
    origin = (pos[0] + rel[0] / style_unit, pos[1] + rel[1] / style_unit)
    if not all(math.isfinite(v) for v in (*pos[:2], *origin, w, h, depth)):
        raise ValueError('Non-finite GeoGebra label geometry')
    if w < 1e-9 or h < 1e-9:
        center = (origin[0] + w / 2.0, origin[1] - depth + h / 2.0)
    else:
        w0, h0, depth0 = w * r, h * r, depth * r
        if not (0 < w0 < math.inf and 0 < h0 < math.inf and math.isfinite(depth0)):
            raise ValueError('Invalid GeoGebra source ink box')
        left0, bottom0 = origin[0], origin[1] - depth0
        ax = min(max(float(pos[0]), left0), left0 + w0)
        ay = min(max(float(pos[1]), bottom0), bottom0 + h0)
        fx = (ax - left0) / w0
        fy = (ay - bottom0) / h0
        center = (ax + (0.5 - fx) * w, ay + (0.5 - fy) * h)
    if not all(map(math.isfinite, center)):
        raise ValueError('Non-finite GeoGebra label centre')
    return _GgbLabelSeat((float(pos[0]), float(pos[1])), origin, tuple(map(float, center)))
