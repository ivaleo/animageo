"""Bind saved GeoGebra roots to a shared construction point when provable."""
from __future__ import annotations

import math

from .keys import operation_id
from .values import compare

# Point inputs which lie on the output whenever the latter exists.
_THROUGH = {
    'circle.center_point': ('through',),
    'circle.three_points': ('a', 'b', 'c'),
    'conic.ellipse_foci_point': ('through',),
    'conic.hyperbola_foci_point': ('through',),
    'conic.five_points': ('a', 'b', 'c', 'd', 'e'),
    'line.by_points': ('a', 'b'),
    'line.angle_bisector': ('vertex',),
    'line.parallel': ('point',),
    'line.perpendicular': ('point',),
    'line.tangents_from_point': ('point',),
    'segment.by_points': ('a', 'b'),
    'ray.by_points': ('origin', 'through'),
    'ray.by_vector': ('origin',),
}
_PAIR = {
    'intersect.circle_circle': ('first', 'second'),
    'intersect.line_circle': ('line', 'circle'),
    'intersect.line_conic': ('line', 'conic'),
}
_ON = {
    **_PAIR,
    'intersect.line_line': ('first', 'second'),
    'intersect.nearest': ('first', 'second'),
    'intersect.other_than': ('first', 'second'),
    'point.on_path': ('path',),
    'point.on_ggb_line': ('path',),
    'point.on_ggb_conic': ('path',),
    'point.at_parameter': ('path',),
}


def _producer(doc, eid):
    source = doc['elements'][eid]['producer']
    return doc['operations'][source['operationId']]


def _references(op, slots):
    return {op['args'][key]['elementId'] for key in slots.get(op['op'], ())
            if op['args'][key].get('kind') == 'ref'}


def _shared(doc, a, b, gated_roots):
    """Require a structural link on both sides, never a coordinate coincidence.

    A witness must directly define at least one input, so adding its
    reference to the intersection cannot introduce a dependency cycle.
    """
    def paths(point):
        # Only wrappers created during this import certify incidence. An
        # arbitrary point expression can change its result after a drag.
        return _references(_producer(doc, gated_roots.get(point, point)), _ON)

    first = _references(_producer(doc, a), _THROUGH)
    second = _references(_producer(doc, b), _THROUGH)
    common = first & second
    common.update(p for p in first - second if b in paths(p))
    common.update(p for p in second - first if a in paths(p))
    return next(iter(common)) if len(common) == 1 else None


def shared_bindings(builder, op, outputs, selected, values, ev, scale, gated_roots):
    """Return per-name operations only for a uniquely verified saved assignment."""
    if builder.ctx.prefix != 'ggb' or op['op'] not in _PAIR or not all(values.values()):
        return {}
    first, second = (op['args'][slot] for slot in _PAIR[op['op']])
    known = _shared(builder.doc, first['elementId'], second['elementId'], gated_roots)
    point = ev.elements.get(known, {}).get('value')
    if point is None:
        return {}
    # Use the same tolerance as intersect.other_than for its explicit witness.
    hits = [slot for slot, v in values.items()
            if math.dist((point['x'], point['y']), v['value']) <= ev.tolerances.decide_length]
    if len(hits) != 1:
        return {}
    bindings = {}
    for (name, _), slot in zip(outputs, selected):
        saved = builder.ctx.expected.get(name)
        matches = [s for s, v in values.items() if compare(saved, v, scale)[0] == 'passed']
        if matches != [slot]:
            return {}
        args = {'first': first, 'second': second}
        if slot == hits[0]:
            operation, extra = 'intersect.nearest', 'near'
        else:
            operation, extra = 'intersect.other_than', 'known'
        args[extra] = {'kind': 'ref', 'elementId': known}
        bindings[name] = operation, args
    return bindings


def bind_shared(builder, bindings):
    """Split a pair into two named operations without changing element IDs."""
    for name, (operation, args) in bindings.items():
        rec = builder.records[name]
        eid = builder.element_of[name]
        oid = rec.op_id = operation_id(builder.ns, rec.key)
        builder.doc['operations'][oid] = {'id': oid, 'op': operation, 'args': args,
                                         'outputs': [{'slot': 'point', 'elementId': eid}]}
        builder.doc['elements'][eid]['producer'] = {'operationId': oid, 'slot': 'point'}


def warn_branch(builder, op, info, selected, states, saved_contact):
    """Report ambiguous name assignments separately from equation failures."""
    if builder.ctx.prefix != 'ggb' or op['op'] not in (*_PAIR, 'intersect.ggb_ray_arc'):
        return
    outputs = info['outputs']
    defined = sum(s.get('state') == 'defined' for s in states.values())
    contact = any(s.get('detail', {}).get('multiplicity') == 2 for s in states.values())
    filtered = any(s.get('reason') == 'outside_part' for s in states.values())
    for (name, provisional), slot in zip(outputs, selected):
        if name not in builder.ctx.display:
            continue
        alternative = 'second' if slot == 'first' else 'first'
        if op['op'] == 'intersect.ggb_ray_arc':
            if defined < 2 and slot == provisional:
                continue
            detail = (f'The arc and ray use slot {slot}. After a drag GeoGebra can '
                      f'assign this name to {alternative} instead.')
        elif info.get('distinct_second') and contact:
            policy = 'retains the second point' if saved_contact else 'requires two distinct points'
            detail = (f'At contact the carrier has one double root. The import {policy}. '
                      'GeoGebra can change whether the second index is defined after a move.')
        elif len(outputs) == 2 and filtered:
            detail = (f'The import keeps slot {slot}. One or both roots are outside the path. '
                      f'GeoGebra can assign this name to {alternative} when a single root is admissible.')
        elif len(outputs) == 2 and contact:
            detail = (f'The roots coincide at contact. The import keeps slot {slot}. '
                      f'The saved coordinates cannot distinguish it from {alternative}.')
        else:
            continue
        builder.warnings.append({'code': 'intersection_branch_ambiguous', 'name': name, 'detail': detail})
