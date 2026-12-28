"""Classic ``Construction`` → document by the table ``dsl_map.json`` (plan L5 §3.4).

:func:`translate` walks all definitions in dependency order, looks up each
command by its
classic key (``strFullCommand``) and builds operations of the registry with
IDs ``uuid5(namespace, key)`` (:mod:`.keys`). What does not translate gets a
reason; what depends on it is the closure. The document is checked by
``validate`` (an operation it rejects is untranslated with the issue as the
detail, its dependents the closure); the slots of ``byValue`` outputs are
chosen by value with one evaluation of a probe document in which every slot
is bound; the final document is evaluated once more and every translated
element is measured against its expected value (:mod:`.values`).

The classic code is loaded inside the functions only (it needs numpy; it
does not need manim).
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field

from ..registry import REGISTRY_VERSION, registry
from .keys import KeyMaker, document_id, element_id, operation_id
from .mapping import dsl_map
from .values import TOL_IMPORT, classic_report_value, compare, finite_xy, native_report_value

__all__ = ['ConvertError', 'Record', 'Context', 'Translation', 'translate', 'DOCUMENT_BOUNDS']

DOCUMENT_BOUNDS = [-10.0, -6.0, 10.0, 6.0]
AXES = ('xAxis', 'yAxis')
_XML_SHORTCUTS = {'point': 'p', 'segment': 's', 'line': 'l', 'ray': 'r', 'polygon': 'P', 'vector': 'v',
                  'numeric': 'i', 'angle': 'A', 'conicpart': 'C', 'conic': 'K', 'function': 'F'}


class ConvertError(ValueError):
    """``mode="strict"``: something does not translate; ``items`` — the records."""

    def __init__(self, items):
        self.items = list(items)
        first = self.items[0] if self.items else {}
        super().__init__(f'{len(self.items)} object(s) do not translate'
                         + (f', first {first.get("name")}: {first.get("reason")}' if first else ''))


@dataclass
class Record:
    """What became of one classic object."""

    name: str
    key: str
    display: str
    command: str | None = None          # command name (GGB / DSL factory), None — free
    signature: str | None = None        # classic key
    status: str = 'translated'          # translated | untranslated | closure
    reason: str | None = None
    detail: str | None = None
    free: bool = False
    native_ids: list = field(default_factory=list)
    inputs: list = field(default_factory=list)       # classic names of the direct inputs
    type: str | None = None             # native type of the first element
    value_check: str = 'not_checked'
    expected: dict | None = None
    native_value: dict | None = None
    delta: float | None = None
    op_id: str | None = None
    order: int = 0

    def to_item(self) -> dict:
        out = {'name': self.name, 'key': self.key, 'command': self.command, 'signature': self.signature,
               'reason': self.reason}
        if self.detail:
            out['detail'] = self.detail
        return out


@dataclass
class Context:
    """What the caller knows besides the construction (``from_ggb`` fills it)."""

    namespace: object
    prefix: str = 'dsl'
    mode: str = 'strict'
    display: dict = field(default_factory=dict)       # classic name → label / variable name
    keys: dict = field(default_factory=dict)          # classic name → key given by the caller (key_of)
    order: dict = field(default_factory=dict)         # classic name → position in the source
    expected: dict = field(default_factory=dict)      # classic name → report value (GGB XML)
    zero_segment_ends: dict = field(default_factory=dict)  # saved endpoints of zero-carrier Segment commands
    saved_conic_matrices: dict = field(default_factory=dict)  # raw XML evidence for native conics
    free_points: dict = field(default_factory=dict)   # classic name → [x, y] of a free point
    free_numbers: dict = field(default_factory=dict)  # classic name → {value, min?, max?, step?, angle?}
    slider_refs: dict = field(default_factory=dict)   # free number → min/max source names
    xml_types: dict = field(default_factory=dict)     # classic name → GGB element type
    forced: dict = field(default_factory=dict)        # classic name → (reason, detail) decided by the caller
    appearance: dict = field(default_factory=dict)    # classic name → appearance entry
    bounds: list | None = None
    origin_of: object = None
    inline_formulas: bool = False                     # a phantom formula goes into the formula that uses it
    # classic name → (AST v1, classic names of its refs): the expression of a number of a .ggb read by the
    # import itself (:mod:`.ggb_expr`, 1.10.0a3) — built where the classic does not translate it
    formulas: dict = field(default_factory=dict)
    functions: dict = field(default_factory=dict)     # source name → independently parsed FunctionSpec
    function_points: dict = field(default_factory=dict)  # source point → (function name, saved free x)
    locus_definitions: dict = field(default_factory=dict)  # source locus → (trace, mover, path)
    locus_segment_ends: dict = field(default_factory=dict)  # source mover path → saved segment endpoints
    locus_points: dict = field(default_factory=dict)     # source point → (locus name, explicit parameter)
    equations: dict = field(default_factory=dict)     # formula name → conic or line, variables x and y
    gated_roots: dict = field(default_factory=dict)  # named point ID → importer-owned ungated intersection
    output_positions: dict = field(default_factory=dict)  # unindexed GGB output label → original slot index
    # classic output name → (AST v1, classic names of its refs) or ('error', reason, detail): the angle
    # argument of a GGB Rotate read from its text (:func:`.ggb_inline.read_angle_arguments`)
    angle_formulas: dict = field(default_factory=dict)
    typed_formulas: dict = field(default_factory=dict)  # source/phantom → (AST, normalized refs, point|vector, text)
    typed_errors: dict = field(default_factory=dict)    # source/phantom → explicit formula refusal
    missing_refs: dict = field(default_factory=dict)    # output → first missing source label
    source_commands: list = field(default_factory=list)  # XML commands absent from the classic graph
    function_analysis: dict = field(default_factory=dict)  # source output -> grouped analysis plan
    tangency: dict = field(default_factory=dict)      # source output -> grouped tangency plan
    conic_elements: dict = field(default_factory=dict)  # source output -> grouped conic element plan
    xml_only: set = field(default_factory=set)         # source outputs checked only against saved XML
    segment_angle_sectors: dict = field(default_factory=dict)  # source output -> saved vertex and headings
    products: dict = field(default_factory=dict)      # source implicit curve -> four cyclic anchors
    product_points: dict = field(default_factory=dict)  # glider -> saved branch and phase
    dilations: dict = field(default_factory=dict)     # source graph -> dilation operands
    conic_transforms: dict = field(default_factory=dict)  # source output -> conic similarity arguments


@dataclass
class Translation:
    document: dict
    records: dict          # classic name → Record
    names: list            # classic names in source order
    warnings: list
    scale: float = 1.0


def _ref(eid):
    return {'kind': 'ref', 'elementId': eid}


def _num(v):
    return {'kind': 'number', 'value': float(v)}


_CURVE_REFUSAL_DETAIL = 'коники, функции и координаты пока не переносятся в редактируемый чертёж'

# the notes of ``dsl_map.json`` (English, for the table) → ``detail`` of the report (for people, in Russian)
NOTE_DETAILS = {
    'coordinates, conics and functions: the ops come with stage L4':
        _CURVE_REFUSAL_DETAIL,
    'arithmetic of points, vectors, angles or segments (number.expression takes numbers only)':
        'вычисление с точками, векторами, углами или отрезками пока не переносится',
    'a check or a boolean, not a construction': 'проверка или логическое значение, а не построение',
    'the registry intersects lines, circles and sectors only': 'пересекаются только прямые, окружности и дуги',
    'this kind of object or argument is not transformed by the op': 'такой объект или аргумент операция не принимает',
    'a point by coordinates or a fixed path parameter given by numbers':
        'точка задана числами (координаты или параметр на пути)',
}


class _Untranslated(Exception):
    def __init__(self, reason, detail=None, deps=()):
        super().__init__(reason)
        self.reason = reason
        self.detail = detail
        self.deps = list(deps)


def _literal(data):
    """A classic constant as a finite float (``None`` — not a number, or not a
    finite one: an integer past the float range, ``inf``, ``nan``)."""
    from ...geo.lib_vars import AngleSize, Measure
    if isinstance(data, bool):
        return None
    try:
        if isinstance(data, (int, float)):
            value = float(data)
        elif isinstance(data, (AngleSize, Measure)):
            value = float(data.value)
        else:
            return None
    except (OverflowError, TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


class _Builder:
    def __init__(self, constr, ctx: Context):
        from ...geo.lib_commands import strFullCommand, type_to_shortcut
        from ...geo.lib_elements import Point
        self._strFullCommand = strFullCommand
        self._shortcuts = type_to_shortcut
        self._Point = Point
        self.constr = constr
        self.ctx = ctx
        self.ns = ctx.namespace
        self.reg = registry()
        self.table = dsl_map()
        self.keys = KeyMaker(ctx.prefix, ctx.display)
        self.keys.keys.update(ctx.keys)
        self.records: dict = {}
        self.doc = {
            'format': 'animageo-construction/v1',
            'documentId': document_id(self.ns),
            'operationRegistryVersion': REGISTRY_VERSION,
            'operations': {},
            'elements': {},
            'inputs': {},
            'appearance': {},
            'viewDefaults': {'bounds': list(ctx.bounds or DOCUMENT_BOUNDS)},
            'bindings': {'legacyNames': {}},
        }
        self.element_of: dict = {}       # classic name → native element ID
        self.on_path: list = []          # (classic name, element ID)
        self.by_value: dict = {}         # op ID → {slots, outputs: [(name, provisional slot)]}
        self.warnings: list = []

    # -- helpers ------------------------------------------------------------
    def data_of(self, name):
        obj = self.constr.objectByName(name) if isinstance(name, str) else None
        return obj.data if obj is not None else None

    def is_object(self, name) -> bool:
        return isinstance(name, str) and self.constr.objectByName(name) is not None

    def signature(self, cmd, inputs) -> str:
        datas = []
        for inp in inputs:
            if isinstance(inp, str):
                datas.append(self.constr.dataByStr(inp))
            else:
                datas.append(getattr(inp, 'data', inp))
        key = self._strFullCommand(cmd.name, datas)
        if '?' in key:
            codes = []
            for inp, data in zip(inputs, datas):
                code = self._shortcuts.get(type(data))
                if code is None and isinstance(inp, str):
                    code = _XML_SHORTCUTS.get(self.ctx.xml_types.get(self.ctx.display.get(inp, inp)))
                codes.append(code or '?')
            from ...geo.lib_commands import strCommand
            base = strCommand(cmd.name)
            key = base if base == 'polygon' and set(codes) == {'p'} else f'{base}_{"".join(codes)}'
        return key

    def key_for(self, name, signature=None, input_keys=(), number=0) -> str:
        if KeyMaker.is_phantom(name):
            return self.keys.phantom(name, signature or 'value', input_keys, number)
        return self.keys.named(name)

    def record(self, name, **kw) -> Record:
        rec = self.records.get(name)
        if rec is None:
            display = '' if KeyMaker.is_phantom(name) else self.ctx.display.get(name, name)
            rec = Record(name=name, key=kw.pop('key'), display=display,
                         order=self.ctx.order.get(name, 10 ** 6 + len(self.records)))
            self.records[name] = rec
        else:
            kw.pop('key', None)
        for k, v in kw.items():
            setattr(rec, k, v)
        return rec

    def add_element(self, name, rec, op_id, slot, type_):
        eid = element_id(self.ns, rec.key) if not rec.native_ids else element_id(self.ns, f'{rec.key}/{slot}')
        el = {'id': eid, 'type': type_, 'producer': {'operationId': op_id, 'slot': slot},
              'displayName': rec.display}
        if self.ctx.origin_of is not None:
            origin = self.ctx.origin_of(name)
            if isinstance(origin, dict):
                el['origin'] = origin
        self.doc['elements'][eid] = el
        if rec.display:
            self.doc['bindings']['legacyNames'][eid] = rec.display
        rec.native_ids.append(eid)
        rec.type = rec.type or type_
        self.element_of[name] = eid
        app = self.ctx.appearance.get(name)
        if app:
            self.doc['appearance'][eid] = copy.deepcopy(app)
        return eid

    # -- free objects -------------------------------------------------------
    def point_xy(self, name):
        """Read a finite planar pair without guessing a missing XML axis."""
        xy = self.ctx.free_points.get(name)
        if xy is None:
            # The classic parser reads attributes positionally. A malformed
            # saved pair can leave a short array or put z in place of y.
            saved = self.ctx.expected.get(name)
            if saved and saved['kind'] == 'point' and saved['value'] is None:
                return None
            data = self.data_of(name)
            if not isinstance(data, self._Point):
                return None
            xy = data.coords
        return finite_xy(xy)

    def free_point(self, name, rec, xy):
        op_id = operation_id(self.ns, rec.key)
        self.doc['operations'][op_id] = {'id': op_id, 'op': 'point.free', 'args': {},
                                         'outputs': [{'slot': 'point', 'elementId': None}]}
        eid = self.add_element(name, rec, op_id, 'point', 'point')
        self.doc['operations'][op_id]['outputs'][0]['elementId'] = eid
        self.doc['inputs'][eid] = {'kind': 'point', 'value': [float(xy[0]), float(xy[1])]}
        rec.op_id = op_id
        rec.free = True

    def free_number(self, name, rec, value, *, angle=False, slider=None):
        op_id = operation_id(self.ns, rec.key)
        args = {}
        for k in ('min', 'max', 'step'):
            v = (slider or {}).get(k)
            if v is not None and math.isfinite(float(v)):
                args[k] = _num(v)
        op = 'number.angle' if angle else 'number.free'
        refs = self.ctx.slider_refs.get(name)
        if refs:
            from .ggb_slider import bound_arguments
            rec.inputs = list(dict.fromkeys(refs.values()))
            linked = bound_arguments(self, rec, refs)
            if linked is None:
                rec.status, rec.reason = 'closure', 'depends_on_unsupported'
                return
            args.update(linked)
            op = 'number.bounded_angle' if angle else 'number.bounded'
        self.doc['operations'][op_id] = {'id': op_id, 'op': op, 'args': args,
                                         'outputs': [{'slot': 'number', 'elementId': None}]}
        eid = self.add_element(name, rec, op_id, 'number', 'number')
        self.doc['operations'][op_id]['outputs'][0]['elementId'] = eid
        self.doc['inputs'][eid] = {'kind': 'angle' if angle else 'number', 'value': float(value)}
        rec.op_id = op_id
        rec.free = True

    def free_object(self, name):
        from ...geo.lib_vars import AngleSize, Boolean, Var
        obj = self.constr.objectByName(name)
        if isinstance(obj, Var) and KeyMaker.is_phantom(name):
            key = self.key_for(name, 'value', (str(_literal(obj.data)),), 0)
            self.record(name, key=key, status='constant')
            return
        rec = self.record(name, key=self.key_for(name), command=None, inputs=[])
        forced = self.ctx.forced.get(name)
        if forced:
            rec.status, rec.reason, rec.detail = 'untranslated', forced[0], forced[1]
            return
        data = obj.data
        info = self.ctx.free_numbers.get(name, {})
        if info.get('checkbox'):
            self.free_number(name, rec, info['value'], slider=info)
            self.doc['appearance'].setdefault(self.element_of[name], {})['control'] = {'kind': 'checkbox'}
            return
        if isinstance(obj, Var):
            if isinstance(data, Boolean):
                rec.status, rec.reason = 'untranslated', 'ui_object'
                return
            # A forward reference may leave the classic Var empty even
            # when the XML supplies an independent, finite input later.
            value = info.get('value') if data is None and info.get('independent') else _literal(data)
            if value is None or not math.isfinite(value):
                rec.status, rec.reason = 'untranslated', 'formula_unsupported'
                return
            angle = isinstance(data, AngleSize) or bool(info.get('angle'))
            self.free_number(name, rec, info.get('value', value), angle=angle, slider=info)
            return
        if isinstance(data, self._Point) or name in self.ctx.free_points:
            xy = self.point_xy(name)
            if xy is None:
                rec.status, rec.reason = 'untranslated', 'no_registry_op'
                rec.detail = 'точка без конечных координат'
                return
            self.free_point(name, rec, xy)
            return
        kind = type(data).__name__ if data is not None else None
        rec.status = 'untranslated'
        rec.reason = 'formula_unsupported' if kind in ('Line', 'Conic', 'Function', 'ImplicitCurve') else \
            'no_registry_op'
        rec.detail = f'свободный объект {kind}' if kind else None

    # -- commands -----------------------------------------------------------
    def arg_for(self, inp, slot, params):
        """The argument of classic input ``inp`` for ``slot`` (or raise)."""
        if isinstance(inp, str) and inp in AXES:
            if self.ctx.prefix != 'ggb':
                raise _Untranslated('no_registry_op', 'оси координат не входят в документ')
            from .ggb_conic import axis_ref
            return axis_ref(self, inp)
        if self.is_object(inp):
            eid = self.element_of.get(inp)
            if eid is not None:
                if slot in params:
                    raise _Untranslated('unsupported_signature', f'параметр {slot} задан объектом')
                return _ref(eid)
            rec = self.records.get(inp)
            if rec is not None and rec.status in ('untranslated', 'closure'):
                raise _Untranslated('depends_on_unsupported', deps=[inp])
            value = _literal(self.data_of(inp))
            if value is not None and KeyMaker.is_phantom(inp):
                return _num(value)
            raise _Untranslated('depends_on_unsupported', deps=[inp])
        if isinstance(inp, str) and (inp in self.ctx.functions or inp in self.ctx.typed_formulas
                                    or inp in self.ctx.typed_errors
                                    or self.ctx.inline_formulas and inp in self.ctx.display):
            # a function the import read itself (the classic did not): its element, once translated
            eid = self.element_of.get(inp)
            if eid is None:
                raise _Untranslated('depends_on_unsupported', deps=[inp])
            if slot in params:
                raise _Untranslated('unsupported_signature', f'параметр {slot} задан объектом')
            return _ref(eid)
        value = _literal(self.constr.dataByStr(inp) if isinstance(inp, str) else inp)
        if value is None or not math.isfinite(value):
            raise _Untranslated('formula_unsupported', f'аргумент {inp!r}')
        return _num(value)

    def phantom_formula(self, inp):
        """``(ast, refs)`` of the ``number.expression`` of phantom ``inp`` when
        ``ctx.inline_formulas`` (``from_ggb``: an arithmetic expression of a
        ``.ggb`` is one formula, its parts are no objects), else ``None``."""
        if not (self.ctx.inline_formulas and isinstance(inp, str) and KeyMaker.is_phantom(inp)):
            return None
        eid = self.element_of.get(inp)
        el = self.doc['elements'].get(eid) if eid else None
        op = self.doc['operations'].get(el['producer']['operationId']) if el else None
        if op is None or op['op'] != 'number.expression':
            return None
        return op['args']['expr']['ast'], op['args']['refs']['items']

    def formula_args(self, template, inputs):
        """The ``expr`` and ``refs`` of ``number.expression`` from the formula of a
        row: ``{"input": i}`` becomes ``{"ref": k}`` of the element of input ``i``
        (a number of the document, one ``refs`` item per element), ``{"num": v}``
        of a constant input or the formula of a phantom input
        (:meth:`phantom_formula`)."""
        from ..expr.validate import problems
        refs: list = []
        index: dict = {}

        def ref_to(arg):
            eid = arg['elementId']
            if self.doc['elements'][eid]['type'] != 'number':
                raise _Untranslated('unsupported_signature', 'аргумент вычисления — не число')
            if eid not in index:
                index[eid] = len(refs)
                refs.append(arg)
            return {'ref': index[eid]}

        def inlined(ast, items):
            if 'ref' in ast:
                return ref_to(items[ast['ref']])
            if 'args' in ast:
                return {**{k: v for k, v in ast.items() if k != 'args'}, 'args': [inlined(a, items) for a in ast['args']]}
            return dict(ast)

        def node(tpl):
            if 'input' in tpl:
                i = tpl['input']
                if i >= len(inputs):
                    raise _Untranslated('unsupported_signature', 'не хватает аргументов')
                phantom = self.phantom_formula(inputs[i])
                if phantom is not None:
                    return inlined(*phantom)
                arg = self.arg_for(inputs[i], 'refs', set())
                if arg['kind'] == 'number':
                    return {'num': arg['value']}
                return ref_to(arg)
            if 'args' in tpl:
                return {**{k: v for k, v in tpl.items() if k != 'args'}, 'args': [node(a) for a in tpl['args']]}
            return dict(tpl)

        ast = node(template)
        if problems(ast, len(refs)):
            raise _Untranslated('formula_unsupported', 'выражение выходит за пределы формул (expr.md §2)')
        return {'expr': {'kind': 'expr', 'ast': ast}, 'refs': {'kind': 'list', 'items': refs}}

    def formula(self, name):
        """The ``number.expression`` of ``ctx.formulas[name]`` (an expression of a
        ``.ggb`` the classic does not translate, 1.10.0a3): its refs are the
        elements of the objects it names; an object not translated makes the
        closure, an object that is not a number of the document the reason
        ``formula_unsupported``."""
        from ..expr.validate import problems
        function = self.ctx.functions.get(name)
        if function is not None:
            from .ggb_function import coordinate_suffix, source_ref_names
            from .ggb_tangency import point_coordinate
            definition = function.call or function
            ast, names = definition.ast, source_ref_names(definition, self.ctx)
        else:
            ast, names = self.ctx.formulas[name]
        rec = self.record(name, key=self.key_for(name))
        rec.command, rec.signature, rec.inputs = 'Expression', None, list(dict.fromkeys(names))
        rec.status, rec.reason, rec.detail, rec.free = 'translated', None, None, False
        try:
            if function is not None and function.call:
                rec.inputs.insert(0, function.call.base)
                base = self.element_of.get(function.call.base)
                if base is None or self.doc['elements'][base]['type'] != 'function':
                    raise _Untranslated('depends_on_unsupported', deps=[function.call.base])
            items = []
            for index, ref in enumerate(names):
                eid = self.element_of.get(ref)
                if eid is None:
                    raise _Untranslated('depends_on_unsupported', deps=[ref])
                binding = definition.refs[index] if function is not None else ref
                expected_type = 'point' if isinstance(binding, tuple) else 'number'
                if self.doc['elements'][eid]['type'] != expected_type:      # an angle of a figure, …
                    raise _Untranslated('formula_unsupported', NOTE_DETAILS[
                        'arithmetic of points, vectors, angles or segments (number.expression takes numbers only)'])
                items.append(_ref(eid))
            variables = ('x', 'y') if name in self.ctx.equations else ()
            if function is not None:
                variables = ('x', 'y') if function.call else ('x',)
            if problems(ast, len(items), vars=variables):
                raise _Untranslated('formula_unsupported', 'выражение выходит за пределы формул (expr.md §2)')
        except _Untranslated as exc:
            rec.status = 'closure' if exc.reason == 'depends_on_unsupported' else 'untranslated'
            rec.reason, rec.detail = exc.reason, exc.detail
            return
        op_id = operation_id(self.ns, rec.key)
        if function is not None:
            for index, binding in enumerate(definition.refs):
                if isinstance(binding, tuple):
                    items[index] = point_coordinate(self, rec, op_id, items[index], binding[1], coordinate_suffix(index))
        equation = name in self.ctx.equations
        op = {'id': op_id, 'op': 'function.expr' if function is not None else
              self.ctx.equations[name] + '.equation' if equation else 'number.expression',
              'args': {'expr': {'kind': 'expr', 'ast': copy.deepcopy(ast)}, 'refs': {'kind': 'list', 'items': items}},
              'outputs': []}
        self.doc['operations'][op_id] = op
        if function is not None:
            if function.call:
                op['op'] = 'function.from_graph'
                op['args']['base'] = _ref(base)
            for key, value in zip(('min', 'max'), function.domain):
                if value is not None:
                    op['args'][key] = _num(value)
        slot = 'function' if function is not None else self.ctx.equations[name] if equation else 'number'
        eid = self.add_element(name, rec, op_id, slot, slot)
        op['outputs'].append({'slot': slot, 'elementId': eid})
        rec.op_id = op_id

    def segment_ends(self, inp):
        eid = self.element_of.get(inp) if isinstance(inp, str) else None
        if eid is None:
            if self.is_object(inp):
                raise _Untranslated('depends_on_unsupported', deps=[inp])
            raise _Untranslated('unsupported_signature', 'нужен отрезок')
        el = self.doc['elements'][eid]
        op = self.doc['operations'][el['producer']['operationId']]
        slot = el['producer']['slot']
        if op['op'] == 'segment.by_points':
            return op['args']['a'], op['args']['b']
        if op['op'] == 'polygon.by_points' and slot.startswith('side.'):
            items = op['args']['vertices']['items']
            k = int(slot.split('.')[1])
            return items[k - 1], items[k % len(items)]
        if op['op'] in ('polygon.regular', 'polygon.regular_ggb') and slot.startswith('side.'):
            n = int(op['args']['n']['value'])
            k = int(slot.split('.')[1])

            def vertex(index):
                if index <= 2:
                    return op['args']['a' if index == 1 else 'b']
                vslot = f'vertex.{index}'
                existing = next((o['elementId'] for o in op['outputs'] if o['slot'] == vslot), None)
                if existing is None:
                    existing = element_id(self.ns, f'{self.records[inp].key}#vertex{index}')
                    self.doc['elements'][existing] = {'id': existing, 'type': 'point', 'displayName': '',
                        'producer': {'operationId': op['id'], 'slot': vslot}}
                    op['outputs'].append({'slot': vslot, 'elementId': existing})
                return _ref(existing)

            return vertex(k), vertex(k % n + 1)
        raise _Untranslated('unsupported_signature', 'концы отрезка не являются входами документа')

    def source_definition(self, name):
        if name in self.ctx.typed_formulas or name in self.ctx.typed_errors:
            from .ggb_typed import build_expression
            build_expression(self, name)
            return
        if name in self.ctx.locus_points:
            path, parameter = self.ctx.locus_points[name]
            needs = [path] + ([parameter] if isinstance(parameter, str) else [])
            rec = self.record(name, key=self.key_for(name), command='Point', signature='point_L',
                              inputs=needs, free=False)
            if any(n not in self.element_of for n in needs):
                rec.status, rec.reason = 'closure', 'depends_on_unsupported'
                return
            op_id = operation_id(self.ns, rec.key)
            arg = _ref(self.element_of[parameter]) if isinstance(parameter, str) else _num(parameter)
            op = {'id': op_id, 'op': 'point.on_locus',
                  'args': {'locus': _ref(self.element_of[path]), 'parameter': arg}, 'outputs': []}
            self.doc['operations'][op_id] = op
            eid = self.add_element(name, rec, op_id, 'point', 'point')
            op['outputs'].append({'slot': 'point', 'elementId': eid})
            rec.status, rec.reason, rec.detail, rec.op_id = 'translated', None, None, op_id
            return
        if name not in self.ctx.function_points:
            self.formula(name)
            return
        function, x = self.ctx.function_points[name]
        rec = self.record(name, key=self.key_for(name), command='Point', signature='point_F',
                          inputs=[function], free=False)
        function_id = self.element_of.get(function)
        if function_id is None:
            rec.status, rec.reason = 'closure', 'depends_on_unsupported'
            return
        op_id = operation_id(self.ns, rec.key)
        op = {'id': op_id, 'op': 'point.on_function', 'args': {'function': _ref(function_id)}, 'outputs': []}
        self.doc['operations'][op_id] = op
        eid = self.add_element(name, rec, op_id, 'point', 'point')
        op['outputs'].append({'slot': 'point', 'elementId': eid})
        self.doc['inputs'][eid] = {'kind': 'pathParameter', 'value': x}
        rec.status, rec.reason, rec.detail, rec.op_id = 'translated', None, None, op_id

    def command(self, cmd):
        outs = [str(getattr(o, 'name', o)) for o in cmd.outputs if str(getattr(o, 'name', o))]
        if not outs:
            return
        again = [o for o in outs if o in self.records and self.records[o].command is not None]
        if again:
            # a second definition of an output (a damaged file): the first one stands
            for o in again:
                self.warnings.append({'code': 'duplicate_definition', 'name': o})
            return
        inputs = list(cmd.inputs)
        sig = getattr(cmd, 'source_signature', None) or self.signature(cmd, inputs)
        in_names = [i for i in inputs if isinstance(i, str) and (self.is_object(i)
                    or i in self.ctx.typed_formulas or i in self.ctx.typed_errors
                    or self.ctx.inline_formulas and i in self.ctx.display)]
        input_keys = []
        for i in inputs:
            if isinstance(i, str) and i in self.records:
                input_keys.append(self.records[i].key)
            else:
                input_keys.append(str(getattr(i, 'name', i)))
        recs = [self.record(o, key=self.key_for(o, sig, input_keys, n), command=cmd.name, signature=sig,
                            inputs=in_names) for n, o in enumerate(outs)]
        try:
            forced = [o for o in outs if o in self.ctx.forced]
            if forced and len(forced) == len(outs):
                raise _Untranslated(*self.ctx.forced[forced[0]])
            self.build(cmd, sig, inputs, outs, recs)
            # a forced output drops alone:
            # the operation keeps its other outputs, its dependents make the closure
            for o, rec in zip(outs, recs):
                if o in self.ctx.forced:
                    rec.status, (rec.reason, rec.detail) = 'untranslated', self.ctx.forced[o]
        except _Untranslated as exc:
            for rec in recs:
                if rec.native_ids:
                    continue
                if exc.reason == 'depends_on_unsupported':
                    rec.status, rec.reason = 'closure', 'depends_on_unsupported'
                else:
                    rec.status, rec.reason, rec.detail = 'untranslated', exc.reason, exc.detail
        # an expression of a .ggb the classic read but cannot translate (abs of a computed value, …):
        # the formula the import read itself (1.10.0a3)
        for o, rec in zip(outs, recs):
            if (o in self.ctx.formulas or o in self.ctx.functions or o in self.ctx.function_points
                    or o in self.ctx.typed_formulas or o in self.ctx.typed_errors
                    or o in self.ctx.locus_points) \
                    and rec.status != 'translated' and not rec.native_ids:
                self.source_definition(o)

    def build(self, cmd, sig, inputs, outs, recs):
        if outs[0] in self.ctx.products or outs[0] in self.ctx.product_points:
            from .ggb_product import build_product
            build_product(self, recs[0])
            return
        if outs[0] in self.ctx.dilations:
            from .ggb_dilation import build_dilation
            build_dilation(self, self.ctx.dilations[outs[0]], recs[0])
            return
        if outs[0] in self.ctx.conic_transforms:
            from .ggb_conic_transforms import build_transform
            build_transform(self, self.ctx.conic_transforms[outs[0]], recs[0])
            return
        if outs[0] in self.ctx.conic_elements:
            from .ggb_conic_elements import build_elements
            build_elements(self, self.ctx.conic_elements[outs[0]], outs, recs)
            return
        if outs[0] in self.ctx.tangency:
            from .ggb_tangency import build_tangency
            build_tangency(self, self.ctx.tangency[outs[0]], outs, recs)
            return
        if outs[0] in self.ctx.function_analysis:
            from .ggb_function_analysis import build_analysis
            build_analysis(self, self.ctx.function_analysis[outs[0]], outs, recs)
            return
        if len(outs) == 1 and outs[0] in self.ctx.typed_errors:
            raise _Untranslated(*self.ctx.typed_errors[outs[0]])
        if len(outs) == 1 and outs[0] in self.ctx.typed_formulas:
            _, names, kind, _ = self.ctx.typed_formulas[outs[0]]
            if kind == 'point' and names:
                self.source_definition(outs[0])
                return
        if len(outs) == 1 and (outs[0] in self.ctx.equations or outs[0] in self.ctx.functions
                              or outs[0] in self.ctx.function_points or outs[0] in self.ctx.locus_points):
            self.source_definition(outs[0])
            return
        row = getattr(cmd, 'source_row', None) or self.table.lookup(sig)
        from .ggb_inline import angle_argument, rotate_angle
        # the angle of a GGB Rotate given by angle arithmetic the classic does not translate: read from its text
        angle = rotate_angle(self, cmd, sig, inputs, outs)
        if angle is not None:
            row = angle.row
        # a dependency that did not translate makes the closure first
        for n, name in enumerate(inputs):
            if angle is not None and n == angle.index or not (isinstance(name, str) and self.is_object(name)):
                continue
            rec = self.records.get(name)
            if rec is not None and rec.status in ('untranslated', 'closure'):
                raise _Untranslated('depends_on_unsupported', deps=[name])
        if getattr(cmd, 'source_adapter', None) is not None:
            from .ggb_source_commands import build_small_geometry
            build_small_geometry(self, cmd, inputs, recs[0])
            return
        if angle is not None:
            angle.resolve(self)
        from .ggb_inline import vector_expression
        if len(recs) == 1 and vector_expression(self, sig, inputs, recs[0]):
            return
        from .ggb_conic_elements import build_classic_elements
        if build_classic_elements(self, cmd, sig, inputs, outs, recs):
            return
        if row is None:
            same = [k for k in self.table.commands if k.rpartition('_')[0] == sig.rpartition('_')[0]
                    and 'op' in self.table.commands[k]]
            raise _Untranslated('unsupported_signature' if same else 'no_registry_op',
                                f'{cmd.name}: такие аргументы не переносятся ({sig})' if same
                                else f'команда {cmd.name} не переносится')
        if 'unmapped' in row:
            raise _Untranslated(row['unmapped'], NOTE_DETAILS.get(row.get('note')))
        from .ggb_tangency import build_classic_tangency
        if build_classic_tangency(self, row, inputs, outs, recs):
            return
        if 'free' in row and row['free'] in ('number', 'angle'):
            # a DSL AngleSize(0.7): a free angle when its argument is a literal
            arg = inputs[0] if inputs else None
            named = isinstance(arg, str) and self.is_object(arg) and getattr(self.records.get(arg), 'status',
                                                                              None) != 'constant'
            value = _literal(self.constr.dataByStr(arg) if isinstance(arg, str) else arg)
            if named or value is None or not math.isfinite(value):
                raise _Untranslated('formula_unsupported', 'значение задано выражением')
            self.free_number(outs[0], recs[0], value, angle=row['free'] == 'angle')
            return
        if 'free' in row:
            # a DSL Point(0.3, 0.2): a free point when its coordinates are literals (the DSL passes the
            # values of its variables); coordinates given by objects of a .ggb ((A1, B1)) would lose the
            # dependency — the ops of points by coordinates come with L4 (1.10.0a3)
            if any(isinstance(arg, str) and self.is_object(arg)
                   and getattr(self.records.get(arg), 'status', None) != 'constant' for arg in inputs):
                raise _Untranslated('unsupported_signature', NOTE_DETAILS[
                    'a point by coordinates or a fixed path parameter given by numbers'])
            xy = self.point_xy(outs[0])
            if xy is None:
                raise _Untranslated('no_registry_op', 'точка без координат')
            self.free_point(outs[0], recs[0], xy)
            return
        op_name = row['op']
        if self.ctx.prefix == 'ggb' and op_name == 'polygon.regular':
            op_name = 'polygon.regular_ggb'
        if op_name.startswith('transform.') and sig.rpartition('_')[2].startswith('K'):
            eid = self.element_of.get(inputs[0])
            if eid is not None and self.doc['elements'][eid]['type'] != 'conic':
                # The XML shorthand K also describes undefined classic circles.
                # A new K overload must not change the result of that fallback.
                raise _Untranslated('no_registry_op', _CURVE_REFUSAL_DETAIL)
        record = self.reg.ops[op_name]
        params = {p['slot'] for p in record.get('params', ())}
        args = {}
        spec = row.get('args', [])
        if 'formula' in row:
            args = self.formula_args(row['formula'], inputs)
        elif isinstance(spec, dict):
            args[spec['variadic']] = {'kind': 'list', 'items': [self.arg_for(i, spec['variadic'], params)
                                                                for i in inputs]}
        else:
            if len(inputs) < sum(1 for s in spec if s is not None):
                raise _Untranslated('unsupported_signature', 'не хватает аргументов')
            for i, slot in enumerate(spec):
                if slot is None:
                    continue
                if isinstance(slot, dict):
                    a, b = self.segment_ends(inputs[i])
                    args[slot['ends'][0]], args[slot['ends'][1]] = a, b
                elif angle is not None and i == angle.index:
                    args[slot] = None            # emitted last: a failed argument leaves no helper behind
                else:
                    args[slot] = self.arg_for(inputs[i], slot, params)
            if angle is not None:
                args[spec[angle.index]] = angle_argument(self, angle, recs[0])
        if row.get('originCenter'):
            from .ggb_inline import origin_center
            args['center'] = origin_center(self, recs[0])
        if (op_name == 'transform.rotate' and angle is None and isinstance(inputs[1], str)
                and inputs[1] in self.ctx.segment_angle_sectors):
            from .ggb_inline import argument_helper
            args['angle'] = argument_helper(self, recs[0], 'segment-angle', 'measure.angle',
                                            {'angle': args['angle']}, 'number')
        # outputs → slots
        out_spec = row['outputs']
        index = None
        if row.get('index') is not None:
            raw = inputs[row['index']['input']]
            value = _literal(self.constr.dataByStr(raw) if isinstance(raw, str) else raw)
            if value is None or value != int(value) or value < row['index'].get('base', 1):
                raise _Untranslated('unsupported_signature', 'номер выхода не задан числом')
            index = int(value) - row['index'].get('base', 1)
        if isinstance(out_spec, list):
            slots = list(out_spec)
        elif 'byValue' in out_spec:
            cands = out_spec['byValue']
            if index is not None and index >= len(cands):
                raise _Untranslated('unsupported_signature', 'номер выхода вне допустимого диапазона')
            slots = [cands[index]] if index is not None and index < len(cands) else list(cands)
        elif out_spec.get('pattern') == 'polygon_sides':
            slots = ['polygon'] + [f'side.{k}' for k in range(1, len(inputs) + 1)]
        else:      # regular
            n = int(args['n']['value']) if args.get('n', {}).get('kind') == 'number' else 0
            if not 3 <= n <= 100:            # polygon.regular takes 3..100 vertices
                raise _Untranslated('unsupported_signature', 'число сторон не от 3 до 100')
            slots = ['polygon'] + [f'side.{k}' for k in range(1, n + 1)] + [f'vertex.{k}' for k in range(3, n + 1)]
        op_id = operation_id(self.ns, recs[0].key)
        op = {'id': op_id, 'op': op_name, 'args': args, 'outputs': []}
        self.doc['operations'][op_id] = op
        graph = self.doc
        bound = []
        for n, (name, rec) in enumerate(zip(outs, recs)):
            slot = slots[n] if n < len(slots) else None
            if isinstance(out_spec, dict) and index is None and ('byValue' in out_spec or out_spec.get('pattern') == 'regular'):
                position = self.ctx.output_positions.get(name, n)
                slot = slots[position] if position < len(slots) else None
            if slot is None:
                rec.status, rec.reason, rec.detail = 'untranslated', 'unsupported_signature', 'лишний выход команды'
                continue
            type_ = self.reg.output_type(record, slot, args, graph)
            if type_ is None:
                rec.status, rec.reason, rec.detail = 'untranslated', 'unsupported_signature', f'нет слота {slot}'
                continue
            eid = self.add_element(name, rec, op_id, slot, type_)
            op['outputs'].append({'slot': slot, 'elementId': eid})
            rec.op_id = op_id
            bound.append((name, slot))
        if not op['outputs']:
            del self.doc['operations'][op_id]
            return
        if isinstance(out_spec, dict) and 'byValue' in out_spec:
            match = {'slots': list(out_spec['byValue']), 'outputs': bound}
            if self.ctx.prefix == 'ggb' and index == 1 and len(bound) == 1:
                from .ggb_indexed_intersection import supports
                match['distinct_second'] = supports(self, op_name, args)
            self.by_value[op_id] = match
        if row.get('input') == 'pathParameter':
            if (self.ctx.prefix == 'ggb' and op_name == 'point.on_path'
                    and args['path'].get('kind') == 'ref'):
                from ..kernel import ggb_line
                path = args['path']['elementId']
                elements, ops = graph['elements'], graph['operations']
                source = ops[elements[path]['producer']['operationId']]
                if source['op'] in ggb_line.DERIVED:
                    if ggb_line.frame_refs(path, elements, ops):
                        op['op'] = 'point.on_ggb_line'
                    else:
                        self.warnings.append({'name': outs[0], 'code': 'line_parameter_fallback',
                                              'detail': 'Unknown line scale. Using the native path frame.'})
            eid = op['outputs'][0]['elementId']
            self.doc['inputs'][eid] = {'kind': 'pathParameter', 'value': 0.0}
            self.on_path.append((outs[0], eid))


def _drop_operation(builder: _Builder, op_id: str, reason: str, detail: str | None):
    op = builder.doc['operations'].pop(op_id, None)
    if op is None:
        return
    for out in op['outputs']:
        eid = out['elementId']
        builder.doc['elements'].pop(eid, None)
        builder.doc['inputs'].pop(eid, None)
        builder.doc['appearance'].pop(eid, None)
        builder.doc['bindings']['legacyNames'].pop(eid, None)
    builder.by_value.pop(op_id, None)
    for rec in builder.records.values():
        if rec.op_id == op_id:
            for eid in rec.native_ids:
                builder.element_of.pop(rec.name, None)
            rec.native_ids = []
            rec.op_id = None
            rec.status, rec.reason, rec.detail = 'untranslated', reason, detail


def _close(builder: _Builder):
    """Drop every operation that refers to a missing element (repeat to the fixpoint)."""
    from ..document import iter_refs
    changed = True
    while changed:
        changed = False
        elements = builder.doc['elements']
        for op_id, op in list(builder.doc['operations'].items()):
            missing = [r for arg in op['args'].values() if isinstance(arg, dict) for r in iter_refs(arg)
                       if r not in elements]
            if missing:
                _drop_operation(builder, op_id, 'depends_on_unsupported', None)
                for rec in builder.records.values():
                    if rec.status == 'untranslated' and rec.reason == 'depends_on_unsupported':
                        rec.status = 'closure'
                changed = True


def _validate(builder: _Builder):
    from ..document import load, validate
    for _ in range(64):
        _close(builder)
        doc = load(builder.doc, strict=False)
        issues = [i for i in validate(doc) if getattr(i, 'severity', 'error') == 'error']
        if not issues:
            return doc
        dropped = False
        for issue in issues:
            op_id = issue.operationId
            if op_id is None and issue.elementId is not None:
                el = builder.doc['elements'].get(issue.elementId)
                op_id = el['producer']['operationId'] if el else None
            if op_id is None and issue.path.startswith('/operations/'):
                op_id = issue.path.split('/')[2]
            if op_id in builder.doc['operations']:
                _drop_operation(builder, op_id, 'unsupported_signature', f'{issue.code}: {issue.message}'[:200])
                dropped = True
        if not dropped:
            raise RuntimeError('validate: ' + '; '.join(f'{i.code} {i.path}' for i in issues[:3]))
    raise RuntimeError('validate: no fixpoint')


def _expected(builder: _Builder, rec: Record):
    return _source_expected(builder.ctx, rec, builder.data_of)


def _source_expected(ctx: Context, rec: Record, data_of):
    exp = ctx.expected.get(rec.name)
    if rec.native_value is not None and rec.name in ctx.zero_segment_ends:
        return ctx.zero_segment_ends[rec.name]
    if rec.type == 'conic' and rec.name in ctx.saved_conic_matrices:
        return {'kind': 'conic', 'value': ctx.saved_conic_matrices[rec.name]}
    if rec.name in ctx.conic_transforms:
        return exp  # Only the XML matrix constitutes saved-value evidence.
    if rec.name in ctx.xml_only or rec.name in ctx.function_analysis or rec.name in ctx.tangency \
            or rec.name in ctx.conic_elements:
        return exp  # Missing source coordinates are not classic value evidence.
    if exp is not None:
        return exp
    if rec.type is None:
        return None
    return classic_report_value(rec.type, data_of(rec.name))


def _check_record_value(rec: Record, st, *, ctx, operations, scale, data_of, element_of):
    """Check one record against the same source evidence on any evaluated graph."""
    value = st.get('value') if st.get('state') == 'defined' else None
    rec.native_value = native_report_value(rec.type, value)
    conic = value if rec.type == 'conic' else None
    if rec.type == 'locus' and rec.name in ctx.products:
        from .ggb_product import verify_product
        rec.value_check = verify_product(ctx.products[rec.name], rec, value, operations, ctx, element_of, scale)
        return
    if rec.type == 'function' and rec.name in ctx.dilations:
        from .ggb_dilation import verify_dilation
        rec.value_check = verify_dilation(ctx.dilations[rec.name], rec, st, operations, ctx, element_of)
        return
    if rec.type == 'function':
        from .ggb_function import coordinate_suffix, source_ref_names, source_ref_values, verify_function
        spec = ctx.functions.get(rec.name)
        definition = (spec.call or spec) if spec is not None else None
        names = source_ref_names(definition, ctx) if definition is not None else []
        expected_ids = [element_id(ctx.namespace, f'{rec.key}/inline/{coordinate_suffix(i)}/signed')
                        if isinstance(definition.refs[i], tuple) else element_of(n)
                        for i, n in enumerate(names)]
        op = operations[rec.op_id]
        actual_ids = [item.get('elementId') for item in op['args']['refs']['items']]
        if spec is not None and spec.call:
            expected_ids.insert(0, element_of(spec.call.base))
            actual_ids.insert(0, op['args'].get('base', {}).get('elementId'))
        rec.expected = ctx.expected.get(rec.name)
        rec.value_check, rec.delta = verify_function(spec, st.get('value'), actual_ids, expected_ids,
            source_ref_values(spec, ctx) if spec is not None else None, scale)
        if spec is not None and spec.inlined_calls and spec.call is None:
            rec.detail = ('Снимок формулы без живой связи с вызываемыми графиками: '
                          + ', '.join(spec.inlined_calls))
        return
    if rec.free:
        rec.expected = ctx.expected.get(rec.name) or rec.native_value
        status, delta = compare(rec.expected, rec.native_value, scale, conic=conic)
        rec.value_check, rec.delta = ('passed', 0.0) if status == 'not_checked' else (status, delta)
        return
    rec.expected = _source_expected(ctx, rec, data_of)
    rec.value_check, rec.delta = compare(rec.expected, rec.native_value, scale, conic=conic)


def _match_outputs(outputs, expected, values, scale):
    """Match small branch groups injectively, preferring finite evidence."""
    from itertools import permutations

    def score(slots):
        defined, undefined, original = 0, 0, 0
        for exp, (_name, provisional), slot in zip(expected, outputs, slots):
            if exp is not None and compare(exp, values[slot], scale)[0] == 'passed':
                if exp.get('value') is None:
                    undefined += 1
                else:
                    defined += 1
            original += slot == provisional
        return defined, undefined, original

    return max(permutations(values, len(outputs)), key=score)


def _resolve_by_value(builder: _Builder, doc, scale: float):
    """Bind each output of a ``byValue`` operation to the slot whose value matches it."""
    from ..kernel.evaluate import evaluate, _order
    from ..document import op_dependencies
    from .ggb_intersection import bind_shared, shared_bindings, warn_branch
    if not builder.by_value and not builder.on_path:
        return {}
    gated_roots = builder.ctx.gated_roots
    paths = {builder.records[name].op_id: (name, eid) for name, eid in builder.on_path
             if eid in builder.doc['elements']}
    for op_id in _order(list(builder.doc['operations']), op_dependencies(doc), set()):
        if op_id in paths:
            _project_on_path(builder, [paths[op_id]])
        info = builder.by_value.get(op_id)
        if info is None:
            continue
        if info.get('conic_elements'):
            from .ggb_conic_element_slots import resolve_slots
            resolve_slots(builder, op_id, info, scale)
            continue
        if info.get('tangency'):
            from .ggb_tangency import resolve_slots
            resolve_slots(builder, op_id, info, scale)
            continue
        if info.get('common_tangency'):
            from .ggb_tangency import resolve_common_slots
            resolve_common_slots(builder, info, scale)
            continue
        if info.get('function_analysis'):
            from .ggb_function_analysis import resolve_slots
            resolve_slots(builder, op_id, info, scale)
            continue
        # Earlier bindings may feed this operation. Probe the updated graph,
        # rather than evaluating every intersection with provisional ancestors.
        probe = copy.deepcopy(builder.doc)
        op = probe['operations'][op_id]
        record = builder.reg.ops[op['op']]
        probe_ids = {out['slot']: out['elementId'] for out in op['outputs']}
        for n, slot in enumerate(info['slots']):
            if slot in probe_ids:
                continue
            eid = f'probe{n}'
            type_ = builder.reg.output_type(record, slot, op['args'], probe)
            probe['elements'][eid] = {'id': eid, 'type': type_, 'producer': {'operationId': op_id, 'slot': slot},
                                      'displayName': ''}
            op['outputs'].append({'slot': slot, 'elementId': eid})
            probe_ids[slot] = eid
        ev = evaluate(probe)
        values = {}
        for slot, eid in probe_ids.items():
            st = ev.elements.get(eid, {})
            type_ = probe['elements'][eid]['type']
            values[slot] = native_report_value(type_, st.get('value')) if st.get('state') == 'defined' else None
        outputs = info['outputs']
        expected = [_expected(builder, builder.records[name]) for name, _slot in outputs]

        # Solve the whole assignment. A missing/undefined output still reserves
        # one slot; a finite sibling must never take that same slot a second time.
        selected = _match_outputs(outputs, expected, {s: values[s] for s in info['slots']}, scale)
        by_id = {builder.element_of[name]: slot for (name, _old), slot in zip(outputs, selected)}
        for out in builder.doc['operations'][op_id]['outputs']:
            out['slot'] = by_id[out['elementId']]
            builder.doc['elements'][out['elementId']]['producer']['slot'] = out['slot']
        states = {s: ev.elements[e] for s, e in probe_ids.items()}
        # Some files retain a finite second point at a double root.
        # When the saved value verifies it, keep that branch contract.
        slot = selected[0]
        saved_contact = (states[slot].get('detail', {}).get('multiplicity') == 2 and values[slot] is not None
                         and compare(expected[0], values[slot], scale)[0] == 'passed')
        warn_branch(builder, op, info, selected, states, saved_contact)
        bindings = shared_bindings(builder, op, outputs, selected, values, ev, scale, gated_roots)
        if info.get('distinct_second') and not saved_contact:
            from .ggb_indexed_intersection import distinct_second_root
            name = outputs[0][0]
            gated_roots[builder.element_of[name]] = distinct_second_root(
                builder, op_id, builder.records[name], binding=bindings.get(name))
            continue
        bind_shared(builder, bindings)
    return {}


def _project_on_path(builder: _Builder, points):
    from .. import _project_with_frame
    for name, eid in points:
        if eid not in builder.doc['elements']:
            continue
        xy = builder.point_xy(name)
        try:
            entry, frame = _project_with_frame(builder.doc, eid, xy) if xy is not None else (None, None)
        except ValueError:
            entry = None
        if entry is None or not math.isfinite(entry['value']):
            builder.warnings.append({'code': 'path_parameter_default', 'name': name})
            continue
        builder.doc['inputs'][eid] = dict(entry, value=float(entry['value']))
        if builder.ctx.prefix == 'ggb' and entry.get('pathKind') in ('ellipse', 'hyperbola'):
            op = builder.doc['operations'][builder.records[name].op_id]
            path = op['args']['path']['elementId']
            source = builder.doc['elements'][path]['producer']['operationId']
            curve = frame.curve
            op['op'] = 'point.on_ggb_conic'
            op['args'].update(axisX=_num(curve['axis'][0]), axisY=_num(curve['axis'][1]))
            if builder.doc['operations'][source]['op'] == 'conic.five_points':
                builder.warnings.append({'code': 'conic_branch_ambiguous', 'name': name,
                    'detail': 'A five-point conic can change kind. Its point then remains undefined '
                              'until the saved kind returns. The file does not specify a transition.'})


def translate(constr, ctx: Context) -> Translation:
    """Translate ``constr`` with what ``ctx`` knows; see the module doc."""
    from ..kernel.evaluate import evaluate
    from .dependencies import populate
    builder = _Builder(constr, ctx)
    populate(builder)
    doc = _validate(builder)
    ev0 = evaluate(doc)
    scale = float(ev0.tolerances.scale)
    ambiguous = _resolve_by_value(builder, doc, scale)
    doc = _validate(builder)
    ev = evaluate(doc)
    if ctx.segment_angle_sectors:
        from .ggb_source_commands import unmatched_segment_angles
        incompatible = list(unmatched_segment_angles(ctx, builder.records, ev.elements, scale))
        if incompatible:
            for op_id in incompatible:
                _drop_operation(builder, op_id, 'unsupported_signature',
                                'сохранённое значение или сектор угла не воспроизводится')
            _close(builder)
    for rec in builder.records.values():
        if rec.status != 'translated' or not rec.native_ids:
            continue
        _check_record_value(rec, ev.elements.get(rec.native_ids[0], {}), ctx=ctx,
                            operations=builder.doc['operations'], scale=scale,
                            data_of=builder.data_of, element_of=builder.element_of.get)
        if rec.name in ambiguous:
            rec.reason = 'slot_ambiguous'
    if ctx.locus_definitions:
        from .ggb_locus import check_loci
        check_loci(builder, ev, scale)
    # assign seq by source order
    order = sorted(builder.records.values(), key=lambda r: (r.order, r.name))
    seq = 0
    seen = set()
    for rec in order:
        if rec.op_id and rec.op_id in builder.doc['operations'] and rec.op_id not in seen:
            seen.add(rec.op_id)
            seq += 1
            builder.doc['operations'][rec.op_id]['seq'] = seq
    if not builder.doc['bindings']['legacyNames']:
        builder.doc['bindings'] = {}
    names = [r.name for r in order if r.status != 'constant']
    return Translation(document=builder.doc, records=builder.records, names=names, warnings=builder.warnings,
                       scale=scale)


TOL = TOL_IMPORT
