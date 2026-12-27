"""GeoGebra's second-root tangency rule, composed from existing operations."""
from __future__ import annotations

from .ggb_inline import argument_helper


def supports(builder, op_name, args):
    slots = {'intersect.line_circle': ('circle',), 'intersect.circle_circle': ('first', 'second')}.get(op_name)
    return slots is not None and all(
        builder.doc['elements'].get(args[slot].get('elementId'), {}).get('type') == 'circle' for slot in slots)


def _expr(ast, *refs):
    return {'expr': {'kind': 'expr', 'ast': ast}, 'refs': {'kind': 'list', 'items': list(refs)}}


def _binary(op, a, b):
    return {'op': op, 'args': [a, b]}


def _call(fn, *args):
    return {'fn': fn, 'args': list(args)}


def distinct_second_root(builder, op_id, rec, *, binding=None):
    """Gate the selected root on the same local gaps as the native solver.

    Only the original intersection applies part filters. Measuring a gap
    between already rounded intersection points can collapse a true secant,
    even when its local radius and distance clearly distinguish the roots.
    """
    def emit(suffix, op, args, slot, type_=None):
        return argument_helper(builder, rec, 'intersection/' + suffix, op, args, slot, type_=type_)

    op = builder.doc['operations'][op_id]
    operation, args = op['op'], op['args']
    out, = op['outputs']
    if binding is None:
        root = emit('root', operation, args, out['slot'], 'point')
    else:
        # Select by the shared point, retaining the original pair's gap test.
        root = emit('root', *binding, 'point', 'point')
    zero, a, b, d = ({'num': 0.0}, {'ref': 0}, {'ref': 1}, {'ref': 2})
    origin = emit('origin', 'point.expression', _expr({'pair': [zero, zero]}), 'point')
    if operation == 'intersect.line_circle':
        center = emit('center', 'point.center', {'of': args['circle']}, 'center', 'point')
        radius = emit('radius', 'measure.radius', {'of': args['circle']}, 'number')
        base = args['line']
        if builder.doc['elements'][base['elementId']]['type'] != 'line':
            # Reuse the carrier's unit direction but measure in its origin
            # frame, so the cross product uses exactly center - carrier origin.
            start = emit('start', 'point.on_path', {'path': base}, 'point')
            builder.doc['inputs'][start['elementId']] = {'kind': 'pathParameter', 'value': 0.0}
            center = emit('relative-center', 'point.expression', _expr(_binary('-', a, b), center, start), 'point')
            base = emit('local-carrier', 'line.parallel', {'point': origin, 'base': base}, 'line')
        h = emit('carrier-distance', 'measure.distance', {'point': center, 'to': base}, 'number')
        gap, operands = _binary('-', a, b), (h, radius)
    else:
        first, second = args['first'], args['second']
        c1 = emit('first-center', 'point.center', {'of': first}, 'center', 'point')
        c2 = emit('second-center', 'point.center', {'of': second}, 'center', 'point')
        r1 = emit('first-radius', 'measure.radius', {'of': first}, 'number')
        r2 = emit('second-radius', 'measure.radius', {'of': second}, 'number')
        distance = emit('center-distance', 'measure.distance', {'point': c1, 'to': c2}, 'number')
        external = _binary('-', d, _binary('+', a, b))
        internal = _binary('-', _call('abs', _binary('-', a, b)), d)
        gap, operands = _call('min', _call('abs', external), _call('abs', internal)), (r1, r2, distance)

    witness = emit('gap', 'point.expression', _expr({'pair': [gap, zero]}, *operands), 'point')
    # A zero-distance step stays at the origin unless the direction is
    # undefined. With both inputs on the x axis this tests |gap| <= tol.
    gate = emit('distinct', 'point.at_distance', {
        'a': origin, 'b': witness, 'distance': {'kind': 'number', 'value': 0.0},
    }, 'point')
    op['op'] = 'point.expression'
    op['args'] = _expr(_binary('+', a, b), root, gate)
    out['slot'] = 'point'
    builder.doc['elements'][out['elementId']]['producer']['slot'] = 'point'
    return root['elementId']
