"""Free, bounded and computed numeric inputs (docs/native/ops/number.*.md)."""
from __future__ import annotations

from ...expr import ExprError, evaluate
from ..values import Undefined
from . import op


def limits(args, states):
    """Finite limits of a numeric mover for locus and trial sampling."""
    bounds = {}
    for key in ('min', 'max'):
        arg = args.get(key) or {}
        if arg.get('kind') == 'number':
            bounds[key] = float(arg['value'])
        elif arg.get('kind') == 'ref':
            state = states.get(arg['elementId']) or {}
            if state.get('state') == 'defined' and state.get('type') == 'number':
                bounds[key] = state['value']['value']
    return bounds


def _clamped(value, lo, hi, step, unit):
    if lo is not None and hi is not None and lo > hi:
        return {'number': Undefined('invalid_parameter')}
    if step is not None and step <= 0:
        return {'number': Undefined('invalid_parameter')}
    v = float(value)
    if lo is not None and v < lo:
        v = lo
    if hi is not None and v > hi:
        v = hi
    return {'number': {'value': v, 'unit': unit}}


@op('number.free')
def free(args, ctx):
    return _clamped(ctx.input['value'], args['min'], args['max'], args['step'], 'scalar')


@op('number.angle')
def angle(args, ctx):
    return _clamped(ctx.input['value'], args['min'], args['max'], args['step'], 'angle')


@op('number.bounded')
@op('number.bounded_angle')
def bounded(args, ctx):
    lo = args['min'].value['value'] if 'min' in args else None
    hi = args['max'].value['value'] if 'max' in args else None
    unit = 'angle' if ctx.input['kind'] == 'angle' else 'scalar'
    return _clamped(ctx.input['value'], lo, hi, args['step'], unit)


@op('number.expression')
def expression(args, ctx):
    refs = [item.value['value'] for item in args['refs']]
    try:
        value = evaluate(args['expr'].value, refs)
    except ExprError as exc:
        return {'number': Undefined(exc.reason)}
    return {'number': {'value': value, 'unit': 'scalar'}}
