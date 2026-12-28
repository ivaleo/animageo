"""Evaluation of a document: values, states and reasons by element ID.

Contract (``docs/native/kernel.md``), per operation in dependency order:

1. on a dependency cycle → ``error/cycle``;
2. not in the registry → ``unsupported/unknown_op`` (``newer_registry`` when
   the document's registry version is newer than the library's);
3. argument check, slots in registry order: an argument slot the op does not
   declare → ``error/schema``; then per declared input slot: missing →
   ``error/schema``, wrong argument kind or a list shorter than ``min`` →
   ``error/type_mismatch`` (a ``number`` slot also takes a number literal),
   each reference in order: missing element → ``error/dangling_ref``,
   element type not fitting the slot → ``error/type_mismatch``; then per
   param: not a number → ``error/type_mismatch``, a required one missing →
   ``error/schema``; a free operation without a valid input value →
   ``error/schema`` (the input is the value of the element of its first
   output slot; an ``angle`` input may be absent and defaults to ``0``);
4. an input not ``defined`` → the worst input state
   (``error > unsupported > undefined``), ``reason: upstream``, ``cause`` =
   that input's ``cause`` or its ID; ties go to the first input in registry
   slot order (list items in order). A temporarily undefined bound of
   a linked slider leaves that end of the range open (registry 1.17);
5. otherwise the implementation runs; a non-finite value becomes
   ``undefined/non_finite``, an exception ``error/internal`` plus a
   diagnostics entry.

Each element takes the result of its producer slot. An element whose
producer does not bind it, or whose slot the op does not declare, is
``error/schema``; one whose type differs from the slot type is
``error/type_mismatch``. Every element gets a record; the order of
evaluation does not change any record.

Checks (``checks.py``) run for an operation that ran, gave a value for every
slot of its result and whose every element (``producer.operationId``) is
``defined``.
"""
from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field, replace

from .._path_ops import IMPORTED_PATHS
from ..document import (
    NativeDocument,
    _text_block_registry,
    _version_tuple,
    as_document,
    bound_producer,
    cyclic_operations,
    is_newer_registry,
    iter_refs,
    op_dependencies,
)
from ..expr import problems as expr_problems
from ..expr import template_problems
from ..registry import FREE_INPUT_DEFAULTS, REGISTRY_VERSION, free_slot, input_set_matches, registry
from . import paths
from .numeric import Tolerances, scene_scale, tolerances
from .ops import IMPLEMENTATIONS, OpContext
from .region import chain_problem
from .values import (
    STATE_RANK,
    Detailed,
    Input,
    Undefined,
    defined_record,
    is_finite_value,
    state_record,
)

__all__ = ['EVALUATED_FORMAT', 'Arguments', 'Evaluated', 'GraphScope', 'evaluate', 'check_inputs', 'valid_input',
           'producer_values', 'number_literal', 'build_args', 'undefined_state']

EVALUATED_FORMAT = 'animageo-evaluated/v1'


def _library_version() -> str:
    from ... import __version__
    return __version__


@dataclass
class Evaluated:
    """The result of :func:`evaluate`; :meth:`to_dict` is ``animageo-evaluated/v1``."""

    document_id: str
    scale: float
    elements: dict
    diagnostics: list
    tolerances: Tolerances
    library: str = ''
    registry: str = REGISTRY_VERSION
    # operationId -> (op, args, result) for ops that ran and gave only values
    computed: dict = field(default_factory=dict, repr=False)
    # 1.9.0a4: ``evaluate(doc, t=…, timeline=…)`` — the time and the visibility
    # of every element at that time (``native.sample_timeline``); ``None`` otherwise
    t: float | None = None
    visible: dict | None = None

    def to_dict(self) -> dict:
        out = {
            'format': EVALUATED_FORMAT,
            'documentId': self.document_id,
            'kernel': {'library': self.library, 'registry': self.registry},
            'scale': self.scale,
            'elements': self.elements,
            'diagnostics': self.diagnostics,
        }
        if self.visible is not None:
            out['t'] = self.t
            out['visible'] = self.visible
        return out


def _free_elements(doc: NativeDocument, reg) -> dict:
    """``{elementId: free kind}`` for the elements holding the input of a free
    operation (bound to its first output slot)."""
    out = {}
    for el_id in doc.elements:
        producer = bound_producer(doc, el_id)
        if producer is None:
            continue
        record = reg.get(doc.operations[producer]['op'])
        if record is not None and record.get('free') is not None and \
                doc.elements[el_id]['producer']['slot'] == free_slot(record):
            out[el_id] = record['free']['kind']
    return out


def _finite(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _valid_point_input(value) -> bool:
    if not isinstance(value, dict) or value.get('kind') != 'point':
        return False
    xy = value.get('value')
    return isinstance(xy, (list, tuple)) and len(xy) == 2 and all(_finite(v) for v in xy)


PATH_KINDS = ('ellipse', 'hyperbola', 'parabola')     # registry 1.9: pathKind of a point on a conic


def _valid_path_input(value) -> bool:
    if not isinstance(value, dict) or value.get('kind') != 'pathParameter':
        return False
    if not set(value) <= {'kind', 'value', 'branch', 'pathKind'} or not _finite(value.get('value')):
        return False
    if 'pathKind' in value and value['pathKind'] not in PATH_KINDS:
        return False
    branch = value.get('branch', 1)
    return _finite(branch) and branch in (-1, 1)


def _valid_number_input(value) -> bool:
    if not isinstance(value, dict) or value.get('kind') != 'number':
        return False
    return set(value) == {'kind', 'value'} and _finite(value.get('value'))


def _valid_angle_input(value) -> bool:
    if not isinstance(value, dict) or value.get('kind') != 'angle':
        return False
    return set(value) == {'kind', 'value'} and _finite(value.get('value'))


_INPUT_VALIDATORS = {'point': _valid_point_input, 'pathParameter': _valid_path_input,
                     'number': _valid_number_input, 'angle': _valid_angle_input}
# A free input of these kinds may be absent from ``inputs``: it takes this value.
INPUT_DEFAULTS = FREE_INPUT_DEFAULTS
_INPUT_SHAPES = {
    'point': '{"kind": "point", "value": [x, y]} with finite numbers',
    'pathParameter': '{"kind": "pathParameter", "value": t, "branch"?: -1 | 1, '
                     '"pathKind"?: "ellipse" | "hyperbola" | "parabola"} with a finite t',
    'number': '{"kind": "number", "value": v} with a finite v',
    'angle': '{"kind": "angle", "value": radians} with a finite value',
}


def valid_input(kind: str, value) -> bool:
    """Whether ``value`` is a usable input value of a free input of ``kind``."""
    check = _INPUT_VALIDATORS.get(kind)
    return check is not None and check(value)


def check_inputs(doc: NativeDocument, inputs) -> dict:
    """Validate case ``inputs`` (overrides of free input values); raise ``ValueError``."""
    if inputs is None:
        return {}
    if not isinstance(inputs, dict):
        raise ValueError('inputs must be a mapping of element ID to input value')
    free = _free_elements(doc, registry())
    for el_id, value in inputs.items():
        if el_id not in doc.elements:
            raise ValueError(f'input for unknown element {el_id!r}')
        kind = free.get(el_id)
        if kind is None:
            raise ValueError(f'element {el_id!r} is not a free input')
        if not valid_input(kind, value):
            raise ValueError(f'input of {el_id!r} must be {_INPUT_SHAPES.get(kind, kind)}')
    return dict(inputs)


def producer_values(ref, elements, ops, states) -> tuple:
    """``(producer op name, {slot: value | [value…]})`` of a defined element:
    the values of the elements its producer's arguments reference."""
    producer = ops[elements[ref]['producer']['operationId']]
    values = {}
    for slot, arg in producer['args'].items():
        if arg.get('kind') == 'number':
            values[slot] = {'value': arg['value'], 'unit': 'scalar'}
            continue
        recs = [states.get(i) for i in iter_refs(arg)]
        if not recs or not all(r is not None and r['state'] == 'defined' for r in recs):
            continue
        vals = [r['value'] for r in recs]
        values[slot] = vals if arg.get('kind') == 'list' else vals[0]
    if producer['op'] in ('line.tangents_from_point_conic', 'line.tangents_parallel_conic'):
        slot = elements[ref]['producer']['slot']
        values['_output_slot'] = slot
        touch_slot = 'touch.'+slot.partition('.')[2]
        for output in producer['outputs']:
            if output['slot'] == touch_slot:
                touch = states.get(output['elementId'])
                if touch is not None and touch['state'] == 'defined':
                    values['_touch'] = touch['value']
                break
    return producer['op'], values


def path_frame(ref, elements, ops, states, scale=1.0, *, operation=None):
    """Frame for a path, respecting the path coordinate of the consuming operation."""
    name = (operation or {}).get('op')
    if name == 'point.on_ggb_product':
        from . import ggb_product
        if (elements[ref]['type'] != 'locus'
                or ops[elements[ref]['producer']['operationId']]['op'] != 'locus.distance_product_ggb'):
            return None
        component = (operation['args'].get('component') or {}).get('value')
        return ggb_product.frame(states[ref]['value'], component, tolerances(scale).decide_length)
    if name == 'point.on_ggb_locus':
        from . import ggb_locus
        params = [(operation['args'].get(k) or {}).get('value') for k in ('turns', 'scaleX', 'scaleY')]
        if not all(_finite(v) for v in params) or elements[ref]['type'] != 'locus':
            return None
        return ggb_locus.frame(states[ref]['value'], *params, tolerances(scale).decide_length)
    if name == 'point.on_ggb_conic':
        args = operation['args']
        axis = [(args.get(k) or {}).get('value') for k in ('axisX', 'axisY')]
        if not all(_finite(v) for v in axis) or elements[ref]['type'] != 'conic':
            return None
        return paths.ggb_conic_frame(states[ref]['value'], *axis)
    if name == 'point.on_ggb_line':
        from . import ggb_line
        refs = ggb_line.frame_refs(ref, elements, ops)
        if not refs or any(states.get(eid, {}).get('state') != 'defined' for eid in refs.values()):
            return None
        return ggb_line.frame(states[ref]['value'], {k: states[eid]['value'] for k, eid in refs.items()})
    producer_op, values = producer_values(ref, elements, ops, states)
    return paths.frame(elements[ref]['type'], states[ref]['value'], producer_op, values, scale=scale)


def side_end_slots(type_: str, producer_op: str):
    """``(slot_a, slot_b)`` of the producer arguments that are the two defining
    points of a line or ray: a path frame ``o = args.<slot_a>``,
    ``v = args.<slot_b> − args.<slot_a>`` (``line.by_points``: ``a``, ``b``;
    ``ray.by_points``: ``origin``, ``through``), else ``None``."""
    if type_ == 'segment':
        return None
    spec = registry().paths.get(type_) or {}
    rule = (spec.get('frames') or {}).get(producer_op)
    if rule is None:
        return None
    first, minus, second = rule['vector'].partition(' - ')
    if not minus or rule['origin'] != second or not first.startswith('args.') or not second.startswith('args.'):
        return None
    return second[len('args.'):], first[len('args.'):]


def _side_ends(ref, elements, ops, states):
    """The two defining points ``((ax, ay), (bx, by))`` of a defined line or
    ray (registry 1.5, an input with ``ends`` in its record), by
    :func:`side_end_slots`, else ``None``. A segment carries its ends in its
    value."""
    type_ = elements[ref]['type']
    if type_ == 'segment':
        return None
    producer_op, values = producer_values(ref, elements, ops, states)
    slots = side_end_slots(type_, producer_op)
    if slots is None:
        return None
    a = values.get(slots[0])
    b = values.get(slots[1])
    if not isinstance(a, dict) or not isinstance(b, dict):
        return None
    return (a['x'], a['y']), (b['x'], b['y'])


def build_args(record, resolved, elements, ops, states, scale=1.0, *, operation=None) -> dict:
    """The implementation arguments of a call whose inputs are all defined:
    params, number literals, ``expr``/``template`` arguments and the input
    values (a ``path`` slot with its frame, an ``ends`` slot with
    :func:`_side_ends`)."""
    args = dict(resolved.params)
    for slot, value in resolved.literals.items():
        args[slot] = number_literal(value)
    for slot, ast in resolved.exprs.items():
        args[slot] = Input('expr', ast)
    for slot, text in resolved.templates.items():
        args[slot] = Input('template', text)
    args.update({slot: Input('text-block', content) for slot, content in resolved.blocks.items()})
    path_slots = {item['slot'] for item in record['inputs'] if item['type'] == 'path'}
    if record['op'] in IMPORTED_PATHS:
        path_slots.add('path')
    end_slots = {item['slot'] for item in record['inputs'] if item.get('ends')}
    for slot, is_list, ids in resolved.refs:
        if slot in path_slots:
            items = [Input(elements[ref]['type'], states[ref]['value'],
                           path_frame(ref, elements, ops, states, scale, operation=operation), ref)
                     for ref in ids]
        elif slot in end_slots:
            items = [Input(elements[ref]['type'], states[ref]['value'],
                           _side_ends(ref, elements, ops, states), ref) for ref in ids]
        else:
            items = [Input(elements[ref]['type'], states[ref]['value'], None, ref) for ref in ids]
        args[slot] = items if is_list else items[0]
    return args


def undefined_state(reg, reason: str) -> str:
    """The state of an undefined result: ``unsupported`` for a reason whose
    catalog state is ``unsupported`` (``unsupported_signature``), ``error``
    for one whose state is ``error`` (registry 1.9: ``limit_exceeded`` of a
    region), else ``undefined``."""
    state = (reg.reasons.get(reason) or {}).get('state')
    return state if state in ('unsupported', 'error') else 'undefined'


def _order(op_ids, deps, cyclic) -> list:
    """Kahn's order, ties by operation ID; cycle members wait for nothing."""
    users = {op_id: [] for op_id in op_ids}
    indegree = {}
    for op_id in op_ids:
        needs = set() if op_id in cyclic else deps[op_id]
        indegree[op_id] = len(needs)
        for dep in needs:
            users[dep].append(op_id)
    heap = [op_id for op_id, n in indegree.items() if n == 0]
    heapq.heapify(heap)
    order = []
    while heap:
        op_id = heapq.heappop(heap)
        order.append(op_id)
        for user in users[op_id]:
            indegree[user] -= 1
            if indegree[user] == 0:
                heapq.heappush(heap, user)
    return order


# Operations that read the graph besides their arguments (``OpContext.scope``).
GRAPH_OPS = frozenset({'locus.of_point'})

# Rules of the structure of the arguments beyond their types (registry 1.9):
# ``rule(args, {elementId: type}) -> problem | None``; a problem is
# ``error/schema`` in evaluation and an issue of ``validate``.
STRUCTURE_RULES = {'region.by_boundary': chain_problem}

# Slots that may be undefined without skipping the checks of their operation
# (registry 1.5): the extension of an altitude is absent in every acute
# triangle, the checks use the altitude and the foot only.
CHECK_OPTIONAL_SLOTS = {
    'triangle.altitude': frozenset({'extension'}),
    # registry 1.6: the repeated slots of a search (``root.k`` by the base name)
    # are absent beyond the solutions found; the checks measure the defined ones
    'function.root': frozenset({'root'}),
    'function.roots_polynomial': frozenset({'root'}),
    'function.roots_interval': frozenset({'root'}),
    'function.extrema_interval': frozenset({'extremum'}),
    'function.extrema_polynomial': frozenset({'extremum'}),
    'function.extremum': frozenset({'extremum'}),
    'intersect.function_function': frozenset({'point'}),
    'intersect.function_line': frozenset({'point'}),
    # a parabola has one focus, one vertex and one axis; a line parallel to
    # the axis of a parabola or to an asymptote meets the conic once
    'conic.foci': frozenset({'second'}),
    'conic.vertices': frozenset({'second', 'third', 'fourth'}),
    'intersect.line_conic': frozenset({'second'}),
    # registry 1.8: fewer common points than four slots
    'intersect.conic_conic': frozenset({'third', 'fourth'}),
    'intersect.function_conic': frozenset({'point'}),
    'line.tangents_from_point_conic': frozenset({'tangent', 'touch'}),
    'line.tangents_parallel_conic': frozenset({'tangent', 'touch'}),
    'conic.directrices': frozenset({'directrix'}),
    'conic.asymptotes': frozenset({'asymptote'}),
}


def check_optional(op_name: str, slot: str) -> bool:
    """Whether an undefined ``slot`` of ``op_name`` leaves its checks on
    (:data:`CHECK_OPTIONAL_SLOTS`, a repeated slot by its base name)."""
    optional = CHECK_OPTIONAL_SLOTS.get(op_name, ())
    return slot in optional or slot.partition('.')[0] in optional


@dataclass
class GraphScope:
    """What a graph operation (``locus.of_point``) sees: the document, the
    states computed so far (read only), the input values, the bound elements,
    the operation dependencies and order, the tolerances and the decision
    log of the evaluation."""

    doc: object
    reg: object
    operation_id: str
    resolved: object
    states: dict
    values_in: dict
    bound: dict
    deps: dict
    order: list
    tol: object
    decisions: object = None


@dataclass
class Arguments:
    """The resolved arguments of a structurally valid call.

    ``refs`` — ``[(slot, list?, [elementId…])]`` of the reference input
    slots in registry order; ``literals`` — ``{slot: value}`` of number
    literals in ``number`` input slots (and ``limit`` slots, registry 1.9); ``params`` — ``{slot: float | None}``
    of every declared param (the default, or ``None``, when absent);
    ``exprs`` — ``{slot: ast}`` of the valid trees in ``expr`` input slots,
    ``templates`` — ``{slot: string}`` of the valid templates in
    ``template`` input slots (registry 1.4, a5).
    """

    refs: list
    literals: dict
    params: dict
    exprs: dict = field(default_factory=dict)
    templates: dict = field(default_factory=dict)
    blocks: dict = field(default_factory=dict)

    def __iter__(self):           # ``for slot, is_list, ids in arguments`` reads the refs
        return iter(self.refs)


def available_args(record, resolved, states):
    """Open just the undefined limits of a slider, retaining broken references.

    Structural checks and dependency ordering still use the entire graph.
    The effective bounds can differ at every sample, including inside a locus.
    """
    if record['op'] not in ('number.bounded', 'number.bounded_angle'):
        return resolved
    refs = [(slot, is_list, ids) for slot, is_list, ids in resolved.refs
            if states[ids[0]]['state'] != 'undefined']
    return replace(resolved, refs=refs) if len(refs) != len(resolved.refs) else resolved


def _argument_status(op, record, doc, reg):
    """``(state, reason)`` of a structurally broken call, else :class:`Arguments`.

    Order: an undeclared argument slot → ``error/schema``; input slots in
    registry order (missing → ``schema``, wrong kind or short list →
    ``type_mismatch``, dangling reference → ``dangling_ref``, element type
    not fitting → ``type_mismatch``; a ``number`` slot also takes a number
    literal, and so does a slot of a family of ``_types.json →
    numberLiteralSince`` (``limit``) in a document that declares registry
    1.9 or newer; an ``expr`` or ``template`` slot takes only an
    argument of that kind); an inputSets record requires exactly one
    alternative; registry 1.9: a rule of the structure of the arguments
    (:data:`STRUCTURE_RULES`, the chain of ``region.by_boundary``) →
    ``schema``; then params
    in registry order (wrong literal kind → ``type_mismatch``, a
    required one missing → ``schema``); last, a tree or a template that the
    rules refuse (with the item count of ``refs``) → ``error/formula``;
    registry 1.10: in a typed slot (``result``) the rules include the types
    of the elements of ``refs`` (docs/native/expr.md §6).
    """
    args = op['args']
    if op['op'] == 'text.block':
        required = _version_tuple(_text_block_registry(args))
        if _version_tuple(doc.registry_version) < required:
            return ('error', 'newer_registry')
    declared = {item['slot'] for item in record['inputs']} | {item['slot'] for item in record['params']}
    for slot in args:
        if slot not in declared:
            return ('error', 'schema')
    resolved = []
    literals = {}
    exprs = {}
    templates = {}
    blocks = {}
    if not input_set_matches(record, args):
        return ('error', 'schema')
    for item in record['inputs']:
        arg = args.get(item['slot'])
        if arg is None:
            if 'inputSets' in record:
                continue
            return ('error', 'schema')
        if not item.get('list') and reg.takes_number_literal(item['type'], doc.registry_version) \
                and arg.get('kind') == 'number':
            literals[item['slot']] = float(arg['value'])
            continue
        if item['type'] == 'text-block':
            if arg.get('kind') != 'text-block':
                return ('error', 'type_mismatch')
            from ..text_block import validate_text_block
            try:
                blocks[item['slot']] = validate_text_block(arg.get('value'))
            except ValueError:
                return ('error', 'schema')
            continue
        if item['type'] in ('expr', 'template'):
            if arg.get('kind') != item['type']:
                return ('error', 'type_mismatch')
            if item['type'] == 'expr':
                exprs[item['slot']] = arg.get('ast')
            else:
                templates[item['slot']] = arg.get('value')
            continue
        if item.get('list'):
            if arg.get('kind') != 'list':
                return ('error', 'type_mismatch')
            refs = arg.get('items') or []
            if len(refs) < (item.get('min') or 0):
                return ('error', 'type_mismatch')
        else:
            refs = [arg]
        ids = []
        for ref in refs:
            if ref.get('kind') != 'ref':
                return ('error', 'type_mismatch')
            target = doc.elements.get(ref.get('elementId'))
            if target is None:
                return ('error', 'dangling_ref')
            if not reg.accepts(item['type'], target['type']):
                return ('error', 'type_mismatch')
            ids.append(ref['elementId'])
        resolved.append((item['slot'], bool(item.get('list')), ids))
    if op['op'] in STRUCTURE_RULES:
        types = {el_id: doc.elements[el_id]['type'] for _slot, _is_list, ids in resolved for el_id in ids}
        if STRUCTURE_RULES[op['op']](args, types) is not None:
            return ('error', 'schema')
    params = {}
    for item in record['params']:
        arg = args.get(item['slot'])
        if arg is None:
            if not item.get('optional', False):
                return ('error', 'schema')
            default = item.get('default')
            params[item['slot']] = default if item['type'] == 'string' or default is None else float(default)
            continue
        if arg.get('kind') != item['type']:
            return ('error', 'type_mismatch')
        params[item['slot']] = arg['value'] if item['type'] == 'string' or op['op'] == 'text.block' else float(arg['value'])
    if exprs or templates:
        count = next((len(ids) for slot, _is_list, ids in resolved if slot == 'refs'), None)
        refs_ids = next((ids for slot, _is_list, ids in resolved if slot == 'refs'), ())
        operands = [doc.elements[el_id]['type'] for el_id in refs_ids]
        slots = {item['slot']: item for item in record['inputs']}
        if any(expr_problems(ast, count, slots[slot].get('vars') or (),
                             operands if slots[slot].get('result') else None, slots[slot].get('result'))
               for slot, ast in exprs.items()) \
                or any(template_problems(s, count) for s in templates.values()):
            return ('error', 'formula')
    return Arguments(resolved, literals, params, exprs, templates, blocks)


def number_literal(value: float) -> Input:
    """A number literal argument as an op input (``unit: "scalar"``)."""
    return Input('number', {'value': value, 'unit': 'scalar'})


def evaluate(doc, *, inputs=None, _decisions=None, _visible=None) -> Evaluated:
    """Evaluate ``doc``; ``inputs`` overrides input values of free elements.

    ``doc`` may be a :class:`NativeDocument` or anything :func:`load` reads.
    """
    doc = as_document(doc)
    reg = registry()
    overrides = check_inputs(doc, inputs)
    values_in = dict(doc.inputs)
    values_in.update(overrides)
    ops = doc.operations
    elements = doc.elements

    free = _free_elements(doc, reg)
    points = [tuple(values_in[e]['value']) for e in sorted(free)
              if free[e] == 'point' and _valid_point_input(values_in.get(e))]
    scale = scene_scale(doc.bounds, points)
    tol = tolerances(scale)

    states: dict = {}
    diagnostics: list = []
    computed: dict = {}

    # Elements the graph cannot place: wrong producer binding, unknown slot, wrong type.
    bound: dict = {}
    for el_id in sorted(elements):
        el = elements[el_id]
        producer = bound_producer(doc, el_id)
        if producer is None:
            states[el_id] = state_record('error', el['type'], 'schema')
            continue
        record = reg.get(ops[producer]['op'])
        if record is not None:
            out_type = reg.output_type(record, el['producer']['slot'], ops[producer]['args'], doc)
            if out_type is None:
                states[el_id] = state_record('error', el['type'], 'schema')
                continue
            if out_type != el['type']:
                states[el_id] = state_record('error', el['type'], 'type_mismatch')
                continue
        bound.setdefault(producer, []).append(el_id)

    deps = op_dependencies(doc)
    cyclic = cyclic_operations(deps)
    newer = is_newer_registry(doc.registry_version)

    def settle(op_id, state, reason, cause=None, detail=None):
        for el_id in bound.get(op_id, ()):
            states[el_id] = state_record(state, elements[el_id]['type'], reason, cause=cause, detail=detail)

    order = _order(list(ops), deps, cyclic)
    for op_id in order:
        op = ops[op_id]
        if op_id in cyclic:
            settle(op_id, 'error', 'cycle')
            continue
        record = reg.get(op['op'])
        if record is None:
            settle(op_id, 'unsupported', 'newer_registry' if newer else 'unknown_op')
            continue
        resolved = _argument_status(op, record, doc, reg)
        if isinstance(resolved, tuple):
            settle(op_id, *resolved)
            continue
        free_input = None
        if record.get('free') is not None:
            targets = [e for e in bound.get(op_id, ())
                       if elements[e]['producer']['slot'] == record['outputs'][0]['slot']]
            free_input = values_in.get(targets[0]) if targets else None
            if free_input is None:
                free_input = INPUT_DEFAULTS.get(record['free']['kind'])
            if targets and not valid_input(record['free']['kind'], free_input):
                settle(op_id, 'error', 'schema')
                continue
            if not targets:
                continue
        resolved = available_args(record, resolved, states)
        worst = None
        for _slot, _is_list, ids in resolved.refs:
            for ref in ids:
                rec = states[ref]
                if rec['state'] == 'defined':
                    continue
                if worst is None or STATE_RANK[rec['state']] > STATE_RANK[worst[0]]:
                    worst = (rec['state'], rec.get('cause', ref))
        if worst is not None:
            settle(op_id, worst[0], 'upstream', cause=worst[1])
            continue
        args = build_args(record, resolved, elements, ops, states, tol.scale, operation=op)
        scope = None
        if op['op'] in GRAPH_OPS:
            scope = GraphScope(doc, reg, op_id, resolved, states, values_in, bound, deps, order, tol,
                               _decisions)
        ctx = OpContext(tol, input=free_input, operation_id=op_id, decisions=_decisions, scope=scope,
                        bounds=doc.bounds)
        try:
            result = IMPLEMENTATIONS[op['op']](args, ctx)
        except Exception as exc:  # an implementation bug must not stop the evaluation
            diagnostics.append({'code': 'internal', 'operationId': op_id, 'op': op['op'],
                                'message': f'{type(exc).__name__}: {exc}'})
            settle(op_id, 'error', 'internal')
            continue
        details = {}
        for slot, value in list(result.items()):
            if isinstance(value, Detailed):
                result[slot] = value.value
                details[slot] = value.detail
        all_defined = True
        for el_id in bound.get(op_id, ()):
            slot = elements[el_id]['producer']['slot']
            value = result.get(slot)
            type_ = elements[el_id]['type']
            if isinstance(value, Undefined):
                states[el_id] = state_record(undefined_state(reg, value.reason), type_, value.reason,
                                             detail=value.detail)
            elif value is None:
                diagnostics.append({'code': 'internal', 'operationId': op_id, 'op': op['op'],
                                    'message': f'no value for slot {slot!r}'})
                states[el_id] = state_record('error', type_, 'internal')
            elif not is_finite_value(value):
                states[el_id] = state_record('undefined', type_, 'non_finite')
            else:
                states[el_id] = defined_record(type_, value, details.get(slot))
        for slot, value in result.items():
            if isinstance(value, Undefined) and check_optional(op['op'], slot):
                continue
            if isinstance(value, Undefined) or not is_finite_value(value):
                all_defined = False
                break
        if result and all(isinstance(v, Undefined) for v in result.values()):
            all_defined = False                       # a search that found nothing has nothing to check
        if all_defined:
            computed[op_id] = (op['op'], args, result)

    for el_id in elements:
        if el_id not in states:  # a free op without an input value, or never reached
            states[el_id] = state_record('error', elements[el_id]['type'], 'schema')

    # Checks need an op that ran and whose every claimed element is defined.
    for el_id, el in elements.items():
        if states[el_id]['state'] != 'defined':
            op_id = el['producer']['operationId']
            if op_id in ops and check_optional(ops[op_id]['op'], el['producer']['slot']) \
                    and states[el_id]['state'] == 'undefined':
                continue
            computed.pop(op_id, None)

    from ..visibility import apply_rules
    apply_rules(doc, states, _visible)
    return Evaluated(
        document_id=doc.document_id,
        scale=scale,
        elements={el_id: states[el_id] for el_id in sorted(states)},
        diagnostics=diagnostics,
        tolerances=tol,
        library=_library_version(),
        registry=REGISTRY_VERSION,
        computed=computed,
    )
