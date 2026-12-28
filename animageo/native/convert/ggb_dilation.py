"""Source plans and binding checks for Dilate(function, factor[, center])."""
from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace

from ..expr import evaluate
from ..expr.evaluate import ExprError as EvaluationError
from .ggb_expr import ExprError
from .ggb_function import _parse_domain
from .ggb_inline import argument_helper, origin_center
from .keys import element_id, operation_id


@dataclass
class Dilation:
    base: str
    center: str | None
    factor: dict
    names: list


def read_dilations(infos, norm, ctx):
    kinds = {e['label']: e['type'] for e in infos}
    for info in infos:
        if info['type'] != 'function' or info.get('command') != 'Dilate':
            continue
        name = norm[info['label']]
        forced = ctx.forced.get(name)
        if forced and forced[0] not in ('parse_error', 'unsupported_signature', 'no_registry_op'):
            continue
        raw = [s.strip() for s in info.get('inputs', ())]
        if (len(raw) not in (2, 3) or kinds.get(raw[0]) != 'function'
                or len(raw) == 3 and kinds.get(raw[2]) != 'point'):
            ctx.forced[name] = ('unsupported_signature', 'a graph, scale and optional point are required')
            continue
        try:
            ast, labels = _parse_domain(raw[1], kinds)
            if not labels:
                ast = {'num': evaluate(ast)}
        except (ExprError, EvaluationError):
            ctx.forced[name] = ('formula_unsupported', 'unsupported graph scale')
            continue
        base = norm[raw[0]]
        center = norm[raw[2]] if len(raw) == 3 else None
        names = [norm[label] for label in labels]
        deps = [base, *names] + ([center] if center is not None else [])
        ctx.forced.pop(name, None)
        ctx.dilations[name] = Dilation(base, center, ast, names)
        ctx.source_commands.append(SimpleNamespace(name='Dilate', inputs=deps, outputs=[name],
                                                   source_signature='dilate_Fnp' if center else 'dilate_Fn'))


def _ref(eid):
    return {'kind': 'ref', 'elementId': eid}


def _formula(plan, ids):
    return {'expr': {'kind': 'expr', 'ast': plan.factor},
            'refs': {'kind': 'list', 'items': [_ref(eid) for eid in ids]}}


def build_dilation(builder, plan, rec):
    from .construction import _Untranslated

    def resolve(name, kind):
        eid = builder.element_of.get(name)
        if eid is None:
            raise _Untranslated('depends_on_unsupported', deps=[name])
        if builder.doc['elements'][eid]['type'] != kind:
            raise _Untranslated('unsupported_signature', f'graph dilation requires a {kind}')
        return eid

    base = resolve(plan.base, 'function')
    center = resolve(plan.center, 'point') if plan.center is not None else None
    ids = [resolve(n, 'number') for n in plan.names]
    if 'num' in plan.factor:
        factor = {'kind': 'number', 'value': plan.factor['num']}
    elif 'ref' in plan.factor:
        factor = _ref(ids[plan.factor['ref']])
    else:
        factor = argument_helper(builder, rec, 'factor', 'number.expression', _formula(plan, ids), 'number')
    args = {'base': _ref(base), 'factor': factor,
            'center': _ref(center) if center is not None else origin_center(builder, rec)}
    oid = operation_id(builder.ns, rec.key)
    rec.op_id = oid
    eid = builder.add_element(rec.name, rec, oid, 'function', 'function')
    builder.doc['operations'][oid] = {'id': oid, 'op': 'function.dilate_ggb', 'args': args,
                                      'outputs': [{'slot': 'function', 'elementId': eid}]}


def verify_dilation(plan, rec, state, operations, ctx, element_of):
    """The XML gives a construction and no separate expression or samples.

    Check the operator, the exact named operands and the complete definitions
    of anonymous operands. A zero factor is a proved undefined graph. A
    budget failure or any other missing value cannot certify this command.
    """
    op = operations[rec.op_id]
    args = op['args']

    def helper(slot, suffix, operation, expected):
        key = f'{rec.key}/inline/{suffix}'
        found = operations.get(operation_id(ctx.namespace, key), {})
        return (args.get(slot) == _ref(element_id(ctx.namespace, key)) and found.get('op') == operation
                and found.get('args') == expected)

    if op['op'] != 'function.dilate_ggb' or args.get('base') != _ref(element_of(plan.base)):
        return 'failed'
    if plan.center is not None:
        valid = args.get('center') == _ref(element_of(plan.center))
    else:
        valid = helper('center', 'origin', 'point.expression', {
            'expr': {'kind': 'expr', 'ast': {'pair': [{'num': 0.}, {'num': 0.}]}},
            'refs': {'kind': 'list', 'items': []}})
    ids = [element_of(n) for n in plan.names]
    if 'num' in plan.factor:
        valid = valid and args.get('factor') == {'kind': 'number', 'value': plan.factor['num']}
    elif 'ref' in plan.factor:
        valid = valid and args.get('factor') == _ref(ids[plan.factor['ref']])
    else:
        valid = valid and helper('factor', 'factor', 'number.expression', _formula(plan, ids))
    if not valid:
        return 'failed'
    values = [(ctx.expected.get(name) or {}).get('value') for name in plan.names]
    if any(not isinstance(v, (int, float)) for v in values):
        return 'not_checked'
    try:
        k = evaluate(plan.factor, values)
    except EvaluationError:
        return 'not_checked'
    if k == 0:
        return 'passed' if state.get('reason') == 'invalid_parameter' else 'failed'
    return 'passed' if state.get('state') == 'defined' else 'failed'
