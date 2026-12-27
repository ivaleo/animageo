"""Affine frames of imported GeoGebra points on derived lines.

The native value of a line has unit direction. Recover the original
length from the construction, including through parallel and orthogonal
steps. The native direction carries the orientation through a reversal.
"""
from __future__ import annotations

import math

from .paths import Frame


DERIVED = frozenset(('line.parallel', 'line.perpendicular',
                     'line.perpendicular_bisector', 'line.common_tangents'))


def _intersection_points(anchor, elements, ops):
    """Recover the homogeneous weight of two intersecting two-point lines."""
    def producer(eid):
        return ops.get(elements[eid]['producer']['operationId'], {})

    point = producer(anchor)
    if point.get('op') != 'intersect.line_line':
        return
    lines = [producer(point['args'][slot]['elementId']) for slot in ('first', 'second')]
    if all(line.get('op') == 'line.by_points' for line in lines):
        return [line['args'][s]['elementId'] for line in lines for s in ('a', 'b')]


def frame_refs(path_id, elements, ops) -> dict | None:
    """The few references needed for the anchor and the original length.

    Use the same lookup for import, the kernel and the classic bridge.
    A segment already contains its length, even for a polygon side.
    """
    refs = {}
    seen = set()
    weights = 0
    current = path_id
    while current in elements and current not in seen:
        seen.add(current)
        el = elements[current]
        if el['type'] == 'segment' and current != path_id:
            return dict(refs, segment=current)
        producer = ops.get(el['producer']['operationId'])
        if producer is None or (current == path_id and producer['op'] not in DERIVED):
            return None
        op = producer['op']
        args = producer['args']
        if op in ('line.parallel', 'line.perpendicular'):
            anchor = args['point']['elementId']
            if current == path_id:
                refs['anchor'] = anchor
            points = _intersection_points(anchor, elements, ops)
            if points:
                refs.update({f'weight{weights}_{key}': eid for key, eid in zip('abcd', points)})
                weights += 1
            current = args['base']['elementId']
            continue
        if op == 'line.common_tangents':
            return dict(refs, first=args['first']['elementId'])
        if op in ('line.perpendicular_bisector', 'line.by_points', 'ray.by_points'):
            a, b = ('origin', 'through') if op == 'ray.by_points' else ('a', 'b')
            return dict(refs, a=args[a]['elementId'], b=args[b]['elementId'])
        return None
    return None


def frame(line: dict, values: dict | None) -> Frame | None:
    """Build a frame from the live line and the values at :func:`frame_refs`."""
    if not values:
        return None
    dx, dy = line['dir']
    if 'anchor' in values:
        origin = values['anchor']['x'], values['anchor']['y']
    elif 'first' in values:
        # The first centre projects onto the common tangent at its contact.
        px, py = line['p']
        cx, cy = values['first']['c']
        t = (cx - px) * dx + (cy - py) * dy
        origin = px + t * dx, py + t * dy
    else:
        a, b = values['a'], values['b']
        origin = (a['x'] + b['x']) / 2, (a['y'] + b['y']) / 2
    if 'first' in values:
        length = values['first']['r']
    elif 'segment' in values:
        length = values['segment']['length']
    else:
        a, b = values['a'], values['b']
        length = math.hypot(b['x'] - a['x'], b['y'] - a['y'])
    # A through-point with homogeneous coordinates (x, y, z) scales
    # the inherited direction by z, including when its sign changes.
    i = 0
    while f'weight{i}_a' in values:
        a, b, c, d = (values[f'weight{i}_{key}'] for key in 'abcd')
        length *= ((b['x'] - a['x']) * (d['y'] - c['y'])
                   - (b['y'] - a['y']) * (d['x'] - c['x']))
        i += 1
    if not 0 < abs(length) < math.inf:
        return None
    return Frame('affine', origin, (dx * length, dy * length))
