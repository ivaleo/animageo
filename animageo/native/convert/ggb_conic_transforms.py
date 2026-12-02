"""Lower GeoGebra similarity commands on conics, using the original XML operands."""
from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace

from .ggb_expr import ExprError, parse_number
from .ggb_inline import AngleFormula, angle_argument, argument_helper, origin_center
from .keys import operation_id
from .mapping import dsl_map

_COMMANDS = {'Translate': 'translate', 'Rotate': 'rotate', 'Dilate': 'dilate',
             'Mirror': 'reflect', 'Reflect': 'reflect'}
_AXES = ('xAxis', 'yAxis')
_RECOVERABLE = {'parse_error', 'no_registry_op', 'unsupported_signature'}


@dataclass
class Transform:
    signature: str
    operands: dict
    formula: AngleFormula | None = None
    error: tuple | None = None


def _plan(command, raw, kinds, norm, classic_kind):
    mode = _COMMANDS[command]
    centered = mode in ('rotate', 'dilate')
    if len(raw) not in ((2, 3) if centered else (2,)):
        raise ExprError('unsupported_signature', 'unsupported conic transform arity')
    source, other = raw[:2]
    kind = kinds.get(other)
    args = {'obj': norm[source]}
    formula = None
    if mode == 'translate' and kind == 'vector':
        args['vector'], code = norm[other], 'v'
    elif mode == 'reflect' and kind in ('point', 'line', 'segment'):
        slot = 'point' if kind == 'point' else 'line'
        args[slot], code = norm.get(other, other), kind[0]
    elif centered:
        slot = 'angle' if mode == 'rotate' else 'factor'
        code = ('A' if mode == 'rotate' and kind == 'angle' else
                'm' if mode == 'dilate' and kind == 'numeric' and classic_kind(norm[other]) == 'measure' else 'i')
        if kind == 'numeric' or (mode == 'rotate' and kind == 'angle'):
            args[slot] = norm[other]
        elif kind is None:
            ast, refs = parse_number(other, kinds)
            if set(ast) == {'num'}:
                args[slot] = {'kind': 'number', 'value': ast['num']}
            else:
                formula = AngleFormula(1, {}, ast, [norm[n] for n in refs])
        else:
            raise ExprError('unsupported_signature', f'{slot} requires a numeric operand')
        if len(raw) == 3:
            if kinds.get(raw[2]) != 'point':
                raise ExprError('unsupported_signature', 'the center must be a point')
            args['center'], code = norm[raw[2]], code + 'p'
    else:
        raise ExprError('unsupported_signature', 'unsupported conic transform operand')
    return Transform(f'{mode}_K{code}', args, formula)


def read_transforms(infos, norm, ctx, classic_kind):
    kinds = dict.fromkeys(_AXES, 'line') | {i['label']: i['type'] for i in infos}
    circles = set()
    for info in infos:
        if info['type'] != 'conic':
            continue
        label = info['label']
        command = info.get('command')
        raw = [s.strip() for s in info.get('inputs', ())]
        # An undefined classic circle has no Circle data. Its constructor
        # and transformation ancestry still keep it on the circle path.
        if (command in ('Circle', 'Incircle') or classic_kind(norm[label]) == 'circle'
                or command in _COMMANDS and raw and raw[0] in circles):
            circles.add(label)
            continue
        if command not in _COMMANDS or not raw or kinds.get(raw[0]) != 'conic':
            continue
        n = norm[label]
        try:
            plan = _plan(command, raw, kinds, norm, classic_kind)
        except ExprError as exc:
            plan = Transform(command, {}, error=(exc.reason, exc.detail))
        deps = [norm[s] for s in raw if s in norm]
        if plan.formula is not None:
            deps.extend(plan.formula.names)
        ctx.conic_transforms[n] = plan
        if ctx.forced.get(n, (None,))[0] in _RECOVERABLE:
            ctx.forced.pop(n)
        ctx.source_commands.append(SimpleNamespace(name=command, inputs=list(dict.fromkeys(deps)),
                                                   outputs=[n], source_signature=plan.signature))
        matrix = info.get('matrix')
        if matrix is not None and None not in matrix:
            ctx.expected[n] = {'kind': 'conic', 'value': matrix}
        elif info.get('matrix_undefined'):
            ctx.expected[n] = {'kind': 'conic', 'value': None}


def build_transform(builder, plan, rec):
    from .construction import _Untranslated

    if plan.error:
        raise _Untranslated(*plan.error)
    row = dsl_map().lookup(plan.signature)
    args = {}
    angle = None
    for slot, operand in plan.operands.items():
        if isinstance(operand, dict):
            args[slot] = operand
            continue
        if slot == 'line' and operand in _AXES:
            continue
        eid = builder.element_of.get(operand)
        if eid is None:
            raise _Untranslated('depends_on_unsupported', deps=[operand])
        type_ = builder.doc['elements'][eid]['type']
        allowed = {'obj': ('conic',), 'vector': ('vector',), 'line': ('line', 'segment'),
                   'center': ('point',), 'point': ('point',), 'angle': ('angle', 'number'),
                   'factor': ('number',)}[slot]
        if type_ not in allowed:
            raise _Untranslated('unsupported_signature', f'{slot} is not a supported conic transform operand')
        args[slot] = {'kind': 'ref', 'elementId': eid}
        if slot == 'angle' and type_ == 'angle':
            angle = args[slot]
    if plan.formula is not None:
        plan.formula.resolve(builder)
        args[row['args'][plan.formula.index]] = angle_argument(builder, plan.formula, rec, owned=True)
    elif angle is not None:
        args['angle'] = argument_helper(builder, rec, 1, 'measure.angle', {'angle': angle}, 'number')
    if plan.operands.get('line') in _AXES:
        args['line'] = builder.arg_for(plan.operands['line'], 'line', ())
    if row.get('originCenter'):
        args['center'] = origin_center(builder, rec)

    oid = operation_id(builder.ns, rec.key)
    eid = builder.add_element(rec.name, rec, oid, 'image', 'conic')
    builder.doc['operations'][oid] = {'id': oid, 'op': row['op'], 'args': args,
                                      'outputs': [{'slot': 'image', 'elementId': eid}]}
