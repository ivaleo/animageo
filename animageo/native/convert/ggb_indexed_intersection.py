"""Compatibility for the indexed second root of a circular intersection."""
from __future__ import annotations

from .ggb_inline import argument_helper

SUPPORTED = frozenset({'intersect.line_circle', 'intersect.circle_circle'})


def distinct_second_root(builder, op_id, rec):
    """Keep the selected root, but require a direction away from it.

    At tangency that direction is undefined. For a line/part, use the
    chord midpoint on the carrier so the other root need not be on the
    segment, ray or arc. The selected root itself keeps all part filters.
    """
    op = builder.doc['operations'][op_id]
    operation, args = op['op'], op['args']
    out, = op['outputs']
    slot = out['slot']
    root = argument_helper(builder, rec, 'intersection/root', operation, args, slot, type_='point')
    if operation == 'intersect.line_circle':
        center = argument_helper(builder, rec, 'intersection/center', 'point.center',
                                 {'of': args['circle']}, 'center', type_='point')
        witness = argument_helper(builder, rec, 'intersection/chord-midpoint', 'point.projection',
                                  {'base': args['line'], 'point': center}, 'foot', type_='point')
    else:
        opposite = 'first' if slot == 'second' else 'second'
        witness = argument_helper(builder, rec, 'intersection/opposite', operation, args, opposite, type_='point')
    op['op'] = 'point.at_distance'
    op['args'] = {'a': root, 'b': witness, 'distance': {'kind': 'number', 'value': 0.0}}
    out['slot'] = 'point'
    builder.doc['elements'][out['elementId']]['producer']['slot'] = 'point'
