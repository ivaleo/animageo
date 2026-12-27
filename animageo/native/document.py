"""The ``animageo-construction/v1`` document: load, validate, dump.

``load`` checks the structure (the rules of ``schema/construction.v1.schema.json``
plus ``xmin < xmax``, ``ymin < ymax`` of ``viewDefaults.bounds``) without a
``jsonschema`` dependency. ``validate`` adds the graph rules against the
registry; see ``docs/native/kernel.md`` for the issue codes.

``load → dump`` keeps the document as given: no defaults are added and keys
the library does not know are preserved, so the canonical dump of a canonical
input is byte-for-byte the input.
"""
from __future__ import annotations

import copy
import json
import math
import os
import re
from dataclasses import dataclass
from pathlib import Path

from .canonical import canonical_json, sha256_of
from .expr import MAX_TEMPLATE_LENGTH, template_problems
from .expr import problems as expr_problems
from .paint_order import PAINT_ORDER_REQUIREMENT, valid_paint_order
from .registry import FREE_INPUT_DEFAULTS, REGISTRY_VERSION, free_slot, input_set_matches, registry

__all__ = [
    'DOCUMENT_FORMAT',
    'NativeDocument',
    'LoadError',
    'Issue',
    'load',
    'validate',
    'dump',
    'dumps',
    'content_hash',
    'iter_refs',
    'min_registry_version',
]

DOCUMENT_FORMAT = 'animageo-construction/v1'

ID_RE = re.compile(r'^[A-Za-z0-9_-]{1,64}$')
SLOT_RE = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')
OUTPUT_SLOT_RE = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*(\.[1-9][0-9]*)?$')
OP_RE = re.compile(r'^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$')
TYPE_RE = re.compile(r'^[a-z][a-z0-9_]*$')
VERSION_RE = re.compile(r'^[0-9]+\.[0-9]+$')

_GGB_APPEARANCE_FIELDS = ('png', 'polygonSide', 'showIf', 'control')
_TEXT_BLOCK_REGISTRIES = {'text-block/v1': '1.14', 'text-block/v2': '1.16'}

_REQUIRED = ('format', 'documentId', 'operationRegistryVersion', 'operations', 'elements')
STEP_KINDS = ('given', 'group', 'condition')     # explicit steps of a document (1.9.0a1)
ROLES = ('given', 'aux', 'sought')               # appearance.<id>.role (1.9.0a1)
CONDITION_MODES = ('construct', 'check')                                         # conditions[] (1.9.0a2)
CONDITION_SOURCES = ('panel', 'command', 'sketch', 'assistant', 'shape', 'tool')
MARK_KINDS = ('right_angle', 'equal_segments', 'equal_angles', 'parallel')                  # suppressedMarks[].kind


@dataclass(frozen=True)
class Issue:
    """One problem of a document. ``severity`` is ``"error"`` or ``"warning"``."""

    code: str
    path: str
    message: str
    elementId: str | None = None
    operationId: str | None = None
    severity: str = 'error'

    def to_dict(self) -> dict:
        out = {'code': self.code, 'path': self.path, 'message': self.message, 'severity': self.severity}
        if self.elementId is not None:
            out['elementId'] = self.elementId
        if self.operationId is not None:
            out['operationId'] = self.operationId
        return out


class LoadError(ValueError):
    """The document cannot be read; ``issues`` lists the reasons."""

    def __init__(self, issues):
        self.issues = list(issues)
        head = '; '.join(f'{i.path or "/"}: {i.message}' for i in self.issues[:5])
        more = f' (+{len(self.issues) - 5} more)' if len(self.issues) > 5 else ''
        super().__init__(f'invalid {DOCUMENT_FORMAT} document: {head}{more}')


class NativeDocument:
    """A loaded document. ``data`` is the JSON object; treat it as read-only."""

    __slots__ = ('_data', 'schema_issues')

    def __init__(self, data: dict, schema_issues=()):
        self._data = data
        self.schema_issues = tuple(schema_issues)

    @property
    def data(self) -> dict:
        return self._data

    @property
    def document_id(self):
        return self._data.get('documentId')

    @property
    def registry_version(self):
        return self._data.get('operationRegistryVersion')

    @property
    def operations(self) -> dict:
        return self._data.get('operations') or {}

    @property
    def elements(self) -> dict:
        return self._data.get('elements') or {}

    @property
    def inputs(self) -> dict:
        return self._data.get('inputs') or {}

    @property
    def bounds(self):
        """``viewDefaults.bounds`` or ``None``."""
        view = self._data.get('viewDefaults')
        return view.get('bounds') if isinstance(view, dict) else None

    @property
    def _source_background(self) -> str | None:
        """The saved source color, before applying a style."""
        view = self._data.get('viewDefaults')
        return view.get('sourceBackground') if isinstance(view, dict) else None

    def __repr__(self):
        return (f'NativeDocument({self.document_id!r}, operations={len(self.operations)}, '
                f'elements={len(self.elements)})')


# ── JSON reading ─────────────────────────────────────────────────────────


def _pointer(*parts) -> str:
    return ''.join('/' + str(p).replace('~', '~0').replace('/', '~1') for p in parts)


def _reject_constant(name):
    raise ValueError(f'{name} is not valid JSON')


def _no_duplicates(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f'duplicate key {key!r}')
        out[key] = value
    return out


def _parse_json(text: str):
    try:
        return json.loads(text, parse_constant=_reject_constant, object_pairs_hook=_no_duplicates)
    except ValueError as exc:
        raise LoadError([Issue('schema', '', f'not valid JSON: {exc}')]) from None


def _read_source(source):
    if isinstance(source, NativeDocument):
        return source.data
    if isinstance(source, dict):
        return source
    if isinstance(source, (bytes, bytearray)):
        return _parse_json(bytes(source).decode('utf-8'))
    if isinstance(source, os.PathLike):
        return _parse_json(Path(source).read_text(encoding='utf-8'))
    if isinstance(source, str):
        if source.lstrip()[:1] in ('{', '['):
            return _parse_json(source)
        return _parse_json(Path(source).read_text(encoding='utf-8'))
    raise TypeError(f'cannot load a document from {type(source).__name__}')


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


_GGB_LABEL_BOUNDS = {
    'offsetPx': (-1e6, 1e6),
    'sourceUnitPxPerWorld': (1e-6, 1e6),
    'sourceFontSizePx': (1e-6, 1e6),
    'sourcePointSizePx': (0, 1e4),
    'sourceLineThickness': (0, 1e4),
}


def _ggb_label_number_in_range(key, value):
    low, high = _GGB_LABEL_BOUNDS[key]
    return _is_number(value) and low <= value <= high


def _is_finite_number(value) -> bool:
    return _is_number(value) and math.isfinite(value)


def _json_clean(value) -> bool:
    """``True`` when ``value`` is plain JSON (exact built-in types, finite
    numbers, string keys); anything else goes to :func:`_json_issues`, which
    builds the pointers only then."""
    t = type(value)
    if t is str or t is int or t is bool or value is None:
        return True
    if t is float:
        return math.isfinite(value)
    if t is dict:
        return all(type(k) is str and _json_clean(v) for k, v in value.items())
    if t is list:
        return all(_json_clean(v) for v in value)
    return False


def _json_issues(value, path, out):
    """Values a JSON document cannot hold (NaN, ∞, non-string keys, objects)."""
    if _json_clean(value):
        return
    if value is None or isinstance(value, (bool, str)):
        return
    if _is_number(value):
        if not math.isfinite(value):
            out.append(Issue('schema', path, 'numbers must be finite'))
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                out.append(Issue('schema', path, f'object key {key!r} is not a string'))
                continue
            _json_issues(item, path + _pointer(key), out)
        return
    if isinstance(value, list):
        for i, item in enumerate(value):
            _json_issues(item, path + _pointer(i), out)
        return
    out.append(Issue('schema', path, f'{type(value).__name__} is not a JSON value'))


# ── structure (mirror of construction.v1.schema.json) ───────────────────


_WORK_INTENT_KEYS = ('condition', 'forbid', 'assumptions', 'briefRevision')
_CONDITION_SOURCES = ('typed', 'photo', 'voice')
_FORBID = ('solution', 'move_given', 'extra_points')
_CONDITION_TEXT_MAX = 4000
_ASSUMPTIONS_MAX = 10
_ASSUMPTION_MAX = 200


class _Structure:
    def __init__(self):
        self.issues = []

    def add(self, path, message, **ids):
        self.issues.append(Issue('schema', path, message, **ids))

    def object(self, value, path, what) -> bool:
        if not isinstance(value, dict):
            self.add(path, f'{what} must be an object')
            return False
        return True

    def string(self, value, path, what, pattern=None) -> bool:
        if not isinstance(value, str):
            self.add(path, f'{what} must be a string')
            return False
        if pattern is not None and not pattern.match(value):
            self.add(path, f'{what} {value!r} does not match {pattern.pattern}')
            return False
        return True

    def keys(self, value, path, what, required, allowed=None, **ids):
        for key in required:
            if key not in value:
                self.add(path, f'{what} misses required key {key!r}', **ids)
        if allowed is not None:
            for key in value:
                if key not in allowed:
                    self.add(path + _pointer(key), f'{what} does not allow key {key!r}', **ids)

    def numbers(self, value, path, what, count) -> bool:
        if not isinstance(value, list) or len(value) != count or not all(_is_number(v) for v in value):
            self.add(path, f'{what} must be an array of {count} numbers')
            return False
        return True

    def argument(self, arg, path, op_id):
        if not self.object(arg, path, 'an argument'):
            return
        kind = arg.get('kind')
        if 'kind' not in arg:
            self.add(path, "an argument misses required key 'kind'", operationId=op_id)
            return
        if kind == 'ref':
            self.keys(arg, path, 'a ref argument', ('kind', 'elementId'), ('kind', 'elementId'), operationId=op_id)
            if 'elementId' in arg:
                self.string(arg['elementId'], path + '/elementId', 'elementId', ID_RE)
        elif kind == 'list':
            self.keys(arg, path, 'a list argument', ('kind', 'items'), ('kind', 'items'), operationId=op_id)
            items = arg.get('items')
            if 'items' in arg:
                if not isinstance(items, list):
                    self.add(path + '/items', 'items must be an array', operationId=op_id)
                else:
                    for i, item in enumerate(items):
                        self.argument(item, f'{path}/items/{i}', op_id)
        elif kind == 'number':
            self.keys(arg, path, 'a number argument', ('kind', 'value'), ('kind', 'value'), operationId=op_id)
            if 'value' in arg and not _is_number(arg['value']):
                self.add(path + '/value', 'value must be a number', operationId=op_id)
        elif kind == 'string':
            self.keys(arg, path, 'a string argument', ('kind', 'value'), ('kind', 'value'), operationId=op_id)
            if 'value' in arg:
                self.string(arg['value'], path + '/value', 'value')
        elif kind == 'text-block':
            from .text_block import validate_text_block
            self.keys(arg, path, 'a text-block argument', ('kind', 'value'), ('kind', 'value'), operationId=op_id)
            try:
                validate_text_block(arg.get('value'))
            except ValueError as exc:
                self.issues.append(Issue(getattr(exc, 'code', 'schema'),
                                         path + '/value' + getattr(exc, 'path', ''),
                                         str(exc), operationId=op_id))
        elif kind == 'expr':           # registry 1.4 (a5): the tree itself is checked by validate (formula)
            self.keys(arg, path, 'an expr argument', ('kind', 'ast'), ('kind', 'ast'), operationId=op_id)
            if 'ast' in arg:
                self.object(arg['ast'], path + '/ast', 'ast')
        elif kind == 'template':       # registry 1.4 (a5): inserts are checked by validate (formula)
            self.keys(arg, path, 'a template argument', ('kind', 'value'), ('kind', 'value'), operationId=op_id)
            value = arg.get('value')
            if 'value' in arg and (not isinstance(value, str) or len(value) > MAX_TEMPLATE_LENGTH):
                self.add(path + '/value', f'value must be a string of at most {MAX_TEMPLATE_LENGTH} characters',
                         operationId=op_id)
        else:
            self.add(path + '/kind', f'unknown argument kind {kind!r} (ref, list, number, expr, template)',
                     operationId=op_id)

    def operation(self, key, op, path):
        if not self.object(op, path, 'an operation'):
            return
        self.keys(op, path, 'an operation', ('id', 'op', 'args', 'outputs'),
                  ('id', 'op', 'args', 'outputs', 'branch', 'seq'), operationId=key)
        if 'id' in op:
            self.string(op['id'], path + '/id', 'id', ID_RE)
        if 'seq' in op and (not isinstance(op['seq'], int) or isinstance(op['seq'], bool) or op['seq'] < 1):
            self.add(path + '/seq', 'seq must be an integer >= 1', operationId=key)
        if 'op' in op:
            self.string(op['op'], path + '/op', 'op', OP_RE)
        args = op.get('args')
        if 'args' in op and self.object(args, path + '/args', 'args'):
            for slot, arg in args.items():
                self.string(slot, path + '/args' + _pointer(slot), 'an argument slot', SLOT_RE)
                self.argument(arg, path + '/args' + _pointer(slot), key)
        outputs = op.get('outputs')
        if 'outputs' in op:
            if not isinstance(outputs, list):
                self.add(path + '/outputs', 'outputs must be an array', operationId=key)
            else:
                for i, out in enumerate(outputs):
                    opath = f'{path}/outputs/{i}'
                    if not self.object(out, opath, 'an output'):
                        continue
                    self.keys(out, opath, 'an output', ('slot', 'elementId'), ('slot', 'elementId'), operationId=key)
                    if 'slot' in out:
                        self.string(out['slot'], opath + '/slot', 'slot', OUTPUT_SLOT_RE)
                    if 'elementId' in out:
                        self.string(out['elementId'], opath + '/elementId', 'elementId', ID_RE)
        if 'branch' in op and op['branch'] is not None:
            branch = op['branch']
            bpath = path + '/branch'
            if self.object(branch, bpath, 'branch'):
                self.keys(branch, bpath, 'branch', ('policy', 'selector'), ('policy', 'selector'), operationId=key)
                for name in ('policy', 'selector'):
                    if name in branch:
                        self.string(branch[name], f'{bpath}/{name}', name)

    def element(self, key, el, path):
        if not self.object(el, path, 'an element'):
            return
        self.keys(el, path, 'an element', ('id', 'type', 'producer', 'displayName'),
                  ('id', 'type', 'producer', 'displayName', 'origin', 'paintOrder'), elementId=key)
        if 'id' in el:
            self.string(el['id'], path + '/id', 'id', ID_RE)
        if 'type' in el:
            self.string(el['type'], path + '/type', 'type', TYPE_RE)
        if 'displayName' in el:
            self.string(el['displayName'], path + '/displayName', 'displayName')
        if 'origin' in el:
            self.object(el['origin'], path + '/origin', 'origin')
        if 'paintOrder' in el and not valid_paint_order(el['paintOrder']):
            self.add(path + '/paintOrder', PAINT_ORDER_REQUIREMENT, elementId=key)
        prod = el.get('producer')
        if 'producer' in el and self.object(prod, path + '/producer', 'producer'):
            ppath = path + '/producer'
            self.keys(prod, ppath, 'producer', ('operationId', 'slot'), ('operationId', 'slot'), elementId=key)
            if 'operationId' in prod:
                self.string(prod['operationId'], ppath + '/operationId', 'operationId', ID_RE)
            if 'slot' in prod:
                self.string(prod['slot'], ppath + '/slot', 'slot', OUTPUT_SLOT_RE)

    def input_value(self, key, value, path):
        if not self.object(value, path, 'an input'):
            return
        kind = value.get('kind')
        if kind == 'pathParameter':
            self.keys(value, path, 'a path parameter input', ('kind', 'value'),
                      ('kind', 'value', 'branch', 'pathKind'), elementId=key)
            if 'value' in value and not _is_number(value['value']):
                self.add(path + '/value', 'a path parameter must be a number', elementId=key)
            if 'branch' in value and (not _is_number(value['branch']) or value['branch'] not in (-1, 1)):
                self.add(path + '/branch', 'a path branch must be -1 or 1', elementId=key)
            if 'pathKind' in value and value['pathKind'] not in ('ellipse', 'hyperbola', 'parabola'):
                self.add(path + '/pathKind', 'a path kind must be "ellipse", "hyperbola" or "parabola"',
                         elementId=key)
            return
        if kind in ('number', 'angle'):
            self.keys(value, path, f'a{"n" if kind == "angle" else ""} {kind} input', ('kind', 'value'),
                      ('kind', 'value'), elementId=key)
            if 'value' in value and not _is_number(value['value']):
                self.add(path + '/value', f'a{"n" if kind == "angle" else ""} {kind} input must be a number',
                         elementId=key)
            return
        self.keys(value, path, 'an input', ('kind', 'value'), ('kind', 'value'), elementId=key)
        if 'kind' in value and kind != 'point':
            self.add(path + '/kind', f'unknown input kind {kind!r} (point, pathParameter, number, angle)',
                     elementId=key)
        if 'value' in value:
            self.numbers(value['value'], path + '/value', 'a point value', 2)

    def _view_step(self, holder, path):
        if 'step' not in holder or holder['step'] is None:
            return
        step = holder['step']
        if not _is_number(step) or not step > 0:
            self.add(path + '/step', 'step must be a positive number or null')

    def view_axes_grid(self, view):
        """``viewDefaults.axes`` and ``viewDefaults.grid`` (registry 1.6, ``view.py``)."""
        from .view import AXIS_LABEL_MAX, GRID_KINDS
        if 'axes' in view and self.object(view['axes'], '/viewDefaults/axes', 'axes'):
            axes = view['axes']
            self.keys(axes, '/viewDefaults/axes', 'axes', (), ('show', 'numbers', 'step', 'labels'))
            for key in ('show', 'numbers'):
                if key in axes and not isinstance(axes[key], bool):
                    self.add('/viewDefaults/axes/' + key, f'{key} must be a boolean')
            self._view_step(axes, '/viewDefaults/axes')
            if 'labels' in axes and self.object(axes['labels'], '/viewDefaults/axes/labels', 'labels'):
                labels = axes['labels']
                self.keys(labels, '/viewDefaults/axes/labels', 'labels', (), ('x', 'y'))
                for key in ('x', 'y'):
                    if key in labels and (not isinstance(labels[key], str) or len(labels[key]) > AXIS_LABEL_MAX):
                        self.add(f'/viewDefaults/axes/labels/{key}',
                                 f'an axis label must be a string of at most {AXIS_LABEL_MAX} characters')
        if 'grid' in view and self.object(view['grid'], '/viewDefaults/grid', 'grid'):
            grid = view['grid']
            self.keys(grid, '/viewDefaults/grid', 'grid', (), ('kind', 'step'))
            if 'kind' in grid and grid['kind'] not in GRID_KINDS:
                self.add('/viewDefaults/grid/kind', f'grid kind must be one of {", ".join(GRID_KINDS)}')
            self._view_step(grid, '/viewDefaults/grid')

    def work_intent(self, intent, path):
        if not self.object(intent, path, 'workIntent'):
            return
        self.keys(intent, path, 'workIntent', (), _WORK_INTENT_KEYS)
        condition = intent.get('condition')
        cpath = path + '/condition'
        if 'condition' in intent and self.object(condition, cpath, 'condition'):
            self.keys(condition, cpath, 'condition', ('text',), ('text', 'source', 'quote', 'mediaRef'))
            for name in ('text', 'quote', 'mediaRef'):
                if name in condition:
                    self.string(condition[name], f'{cpath}/{name}', name)
            text = condition.get('text')
            if isinstance(text, str) and len(text) > _CONDITION_TEXT_MAX:
                self.add(cpath + '/text', f'the condition text is longer than {_CONDITION_TEXT_MAX} characters')
            if 'source' in condition and condition['source'] not in _CONDITION_SOURCES:
                self.add(cpath + '/source', f"source must be one of {', '.join(_CONDITION_SOURCES)}")
        forbid = intent.get('forbid')
        if 'forbid' in intent:
            if not isinstance(forbid, list):
                self.add(path + '/forbid', 'forbid must be an array')
            else:
                for i, item in enumerate(forbid):
                    if not isinstance(item, str) or item not in _FORBID:
                        self.add(f'{path}/forbid/{i}', f"forbid items must be one of {', '.join(_FORBID)}")
                if len(set(map(repr, forbid))) != len(forbid):
                    self.add(path + '/forbid', 'forbid items must be unique')
        assumptions = intent.get('assumptions')
        if 'assumptions' in intent:
            if not isinstance(assumptions, list):
                self.add(path + '/assumptions', 'assumptions must be an array')
            else:
                if len(assumptions) > _ASSUMPTIONS_MAX:
                    self.add(path + '/assumptions', f'at most {_ASSUMPTIONS_MAX} assumptions')
                for i, item in enumerate(assumptions):
                    ipath = f'{path}/assumptions/{i}'
                    if self.string(item, ipath, 'an assumption') and len(item) > _ASSUMPTION_MAX:
                        self.add(ipath, f'an assumption is longer than {_ASSUMPTION_MAX} characters')
        if 'briefRevision' in intent:
            value = intent['briefRevision']
            if not (_is_number(value) and math.isfinite(value) and value == int(value) and value >= 0):
                self.add(path + '/briefRevision', 'briefRevision must be a non-negative integer')

    def steps(self, steps, path):
        if not isinstance(steps, list):
            self.add(path, 'steps must be an array')
            return
        for i, step in enumerate(steps):
            spath = f'{path}/{i}'
            if not self.object(step, spath, 'a step'):
                continue
            self.keys(step, spath, 'a step', ('id', 'kind', 'operationIds'),
                      ('id', 'kind', 'title', 'text', 'operationIds'))
            if 'id' in step:
                self.string(step['id'], spath + '/id', 'id', ID_RE)
            if 'kind' in step and step['kind'] not in STEP_KINDS:
                self.add(spath + '/kind', f'kind must be one of {", ".join(STEP_KINDS)}')
            for name in ('title', 'text'):
                if name in step:
                    self.string(step[name], f'{spath}/{name}', name)
            ids = step.get('operationIds')
            if 'operationIds' in step:
                if not isinstance(ids, list):
                    self.add(spath + '/operationIds', 'operationIds must be an array')
                else:
                    for k, op_id in enumerate(ids):
                        self.string(op_id, f'{spath}/operationIds/{k}', 'an operation ID', ID_RE)

    def conditions(self, conditions, path):
        if not isinstance(conditions, list):
            self.add(path, 'conditions must be an array')
            return
        for i, cond in enumerate(conditions):
            cpath = f'{path}/{i}'
            if not self.object(cond, cpath, 'a condition'):
                continue
            self.keys(cond, cpath, 'a condition', ('id', 'mode', 'statement'),
                      ('id', 'seq', 'mode', 'statement', 'receiver', 'recipe', 'operationIds', 'receiverOrigin',
                       'source', 'shapeId'))
            if 'id' in cond:
                self.string(cond['id'], cpath + '/id', 'id', ID_RE)
            if 'seq' in cond:
                seq = cond['seq']
                if isinstance(seq, bool) or not isinstance(seq, int) or seq < 1:
                    self.add(cpath + '/seq', 'seq must be an integer >= 1')
            if 'mode' in cond and cond['mode'] not in CONDITION_MODES:
                self.add(cpath + '/mode', f'mode must be one of {", ".join(CONDITION_MODES)}')
            if 'statement' in cond:
                self.object(cond['statement'], cpath + '/statement', 'statement')
            for name, pattern in (('receiver', ID_RE), ('recipe', None), ('shapeId', ID_RE)):
                if cond.get(name) is not None:
                    self.string(cond[name], f'{cpath}/{name}', name, pattern)
            if cond.get('receiverOrigin') is not None:
                self.object(cond['receiverOrigin'], cpath + '/receiverOrigin', 'receiverOrigin')
            if 'source' in cond and cond['source'] not in CONDITION_SOURCES:
                self.add(cpath + '/source', f'source must be one of {", ".join(CONDITION_SOURCES)}')
            ids = cond.get('operationIds')
            if 'operationIds' in cond:
                if not isinstance(ids, list):
                    self.add(cpath + '/operationIds', 'operationIds must be an array')
                else:
                    for k, op_id in enumerate(ids):
                        self.string(op_id, f'{cpath}/operationIds/{k}', 'an operation ID', ID_RE)

    def suppressed_marks(self, marks, path):
        if not isinstance(marks, list):
            self.add(path, 'suppressedMarks must be an array')
            return
        for i, mark in enumerate(marks):
            mpath = f'{path}/{i}'
            if not self.object(mark, mpath, 'a suppressed mark'):
                continue
            self.keys(mark, mpath, 'a suppressed mark', ('source', 'kind'), ('source', 'kind'))
            if 'source' in mark:
                self.string(mark['source'], mpath + '/source', 'source', ID_RE)
            if 'kind' in mark:
                self.string(mark['kind'], mpath + '/kind', 'kind')

    def drag(self, hint, path):
        """``appearance.<id>.drag = {"via": ID | [ID, …]}`` (a list: at least
        one ID, no repeats); the graph rules are in :func:`validate`."""
        if not self.object(hint, path, 'drag'):
            return
        self.keys(hint, path, 'drag', ('via',), ('via',))
        if 'via' not in hint:
            return
        via = hint['via']
        if isinstance(via, list):
            if not via:
                self.add(path + '/via', 'via must list at least one ID')
            for i, item in enumerate(via):
                self.string(item, f'{path}/via/{i}', 'an element ID', ID_RE)
            if len({v for v in via if isinstance(v, str)}) < len([v for v in via if isinstance(v, str)]):
                self.add(path + '/via', 'via must not repeat an ID')
        else:
            self.string(via, path + '/via', 'via (an element ID or a list of them)', ID_RE)

    def mark_appearance(self, doc, key, entry):
        """The two typed overrides of an equality or a parallel mark; other
        looks stay open.

        This check needs the producer operation, which JSON Schema cannot
        follow from an appearance ID. The reusable schemas are in
        construction.v1.schema.json#/$defs/equalityMarkOverrides and
        #/$defs/parallelMarkOverrides.
        """
        elements, operations = doc.get('elements'), doc.get('operations')
        el = elements.get(key) if isinstance(elements, dict) else None
        if not isinstance(el, dict) or el.get('type') != 'mark':
            return
        producer = el.get('producer')
        op_id = producer.get('operationId') if isinstance(producer, dict) else None
        op = operations.get(op_id) if isinstance(operations, dict) and isinstance(op_id, str) else None
        if not isinstance(op, dict) or op.get('op') not in ('mark.equal_segments', 'mark.equal_angles',
                                                             'mark.parallel'):
            return
        overrides = entry.get('overrides') if isinstance(entry, dict) else None
        if not isinstance(overrides, dict):
            return
        path = '/appearance' + _pointer(key) + '/overrides'
        what, count = ('parallel mark', 'parallel_count') if op['op'] == 'mark.parallel' \
            else ('equality mark', 'tick_count')
        if 'stroke' in overrides and (not isinstance(overrides['stroke'], str) or
                                     re.fullmatch(r'#[0-9a-fA-F]{6}', overrides['stroke']) is None):
            self.add(path + '/stroke', f'{what} stroke must be a 6-digit hex color')
        if count in overrides and (type(overrides[count]) is not int or overrides[count] not in range(4)):
            self.add(path + '/' + count, f'{what} {count} must be an integer from 0 to 3')
        if op['op'] == 'mark.parallel' and 'parallel_direction' in overrides and \
                overrides['parallel_direction'] not in ('forward', 'backward'):
            self.add(path + '/parallel_direction', "parallel mark parallel_direction must be 'forward' or 'backward'")

    def ggb_placement(self, value, path):
        if not self.object(value, path, 'ggbPlacement'):
            return
        required = ('version', 'offsetPx', 'sourceUnitPxPerWorld')
        optional = ('sourceFontSizePx', 'sourcePointSizePx', 'sourceLineThickness')
        self.keys(value, path, 'ggbPlacement', required, required + optional)
        if 'version' in value and (type(value['version']) is not int or value['version'] != 1):
            self.add(path + '/version', 'ggbPlacement version must be 1')
        def bounded(key, number, field):
            if not _ggb_label_number_in_range(key, number):
                low, high = _GGB_LABEL_BOUNDS[key]
                self.add(field, f'{key} must be a finite number in [{low:g}, {high:g}]')

        if 'offsetPx' in value and self.numbers(value['offsetPx'], path + '/offsetPx', 'offsetPx', 2):
            for i, number in enumerate(value['offsetPx']):
                bounded('offsetPx', number, f'{path}/offsetPx/{i}')
        for key in ('sourceUnitPxPerWorld', *optional):
            if key in value:
                bounded(key, value[key], path + '/' + key)

    def document(self, doc):
        self.keys(doc, '', 'the document', _REQUIRED)
        if 'format' in doc and doc['format'] != DOCUMENT_FORMAT:
            self.add('/format', f'format must be {DOCUMENT_FORMAT!r}')
        if 'documentId' in doc:
            self.string(doc['documentId'], '/documentId', 'documentId', ID_RE)
        if 'operationRegistryVersion' in doc:
            self.string(doc['operationRegistryVersion'], '/operationRegistryVersion',
                        'operationRegistryVersion', VERSION_RE)
        for section, check in (('operations', self.operation), ('elements', self.element),
                               ('inputs', self.input_value)):
            if section not in doc:
                continue
            records = doc[section]
            if not self.object(records, '/' + section, section):
                continue
            for key, record in records.items():
                path = '/' + section + _pointer(key)
                self.string(key, path, f'a key of {section}', ID_RE)
                check(key, record, path)
        for section in ('appearance', 'styleBinding', 'exportDefaults', 'bindings'):
            if section in doc:
                self.object(doc[section], '/' + section, section)
        if isinstance(doc.get('appearance'), dict):
            for key, entry in doc['appearance'].items():
                if isinstance(entry, dict) and 'locked' in entry and not isinstance(entry['locked'], bool):
                    self.add('/appearance' + _pointer(key) + '/locked', 'locked must be a boolean')
                if isinstance(entry, dict) and 'role' in entry and not isinstance(entry['role'], str):
                    self.add('/appearance' + _pointer(key) + '/role', 'role must be a string')
                if isinstance(entry, dict) and 'drag' in entry:
                    self.drag(entry['drag'], '/appearance' + _pointer(key) + '/drag')
                if isinstance(entry, dict) and 'control' in entry:
                    from .controls import control_problem
                    if problem := control_problem(doc, key, entry['control']):
                        self.add('/appearance' + _pointer(key) + '/control', problem)
                if isinstance(entry, dict) and 'showIf' in entry:
                    from .visibility import rule_problem
                    elements = doc.get('elements')
                    path = '/appearance' + _pointer(key) + '/showIf'
                    if not isinstance(elements, dict) or not isinstance(elements.get(key), dict):
                        self.add(path, 'showIf needs an existing target element')
                    elif problem := rule_problem(entry['showIf'], elements):
                        self.add(path, problem)
                if isinstance(entry, dict) and 'polygonSide' in entry:
                    target = doc['elements'].get(key) if isinstance(doc.get('elements'), dict) else None
                    if entry['polygonSide'] is not True or not isinstance(target, dict) or target.get('type') != 'segment':
                        self.add('/appearance' + _pointer(key) + '/polygonSide',
                                 'polygonSide must be true on an existing segment')
                label = entry.get('label') if isinstance(entry, dict) else None
                if isinstance(label, dict) and 'ggbPlacement' in label:
                    self.ggb_placement(label['ggbPlacement'], '/appearance' + _pointer(key) + '/label/ggbPlacement')
                self.mark_appearance(doc, key, entry)
        from .png import DocumentImageError, document_images
        try:
            document_images(doc)
        except DocumentImageError as error:
            self.add('/appearance' + _pointer(error.key) + '/png', str(error))
        if 'steps' in doc:
            self.steps(doc['steps'], '/steps')
        if 'conditions' in doc:
            self.conditions(doc['conditions'], '/conditions')
        if 'suppressedMarks' in doc:
            self.suppressed_marks(doc['suppressedMarks'], '/suppressedMarks')
        if 'workIntent' in doc and doc['workIntent'] is not None:
            self.work_intent(doc['workIntent'], '/workIntent')
        if 'timeline' in doc and doc['timeline'] is not None:
            self.object(doc['timeline'], '/timeline', 'timeline')
        view = doc.get('viewDefaults')
        if isinstance(view, dict) and 'autoMarks' in view:
            marks = view['autoMarks']
            if self.object(marks, '/viewDefaults/autoMarks', 'autoMarks'):
                self.keys(marks, '/viewDefaults/autoMarks', 'autoMarks', (), ('rightAngles', 'equalities'))
                for key in ('rightAngles', 'equalities'):
                    if key in marks and not isinstance(marks[key], bool):
                        self.add('/viewDefaults/autoMarks/' + key, f'{key} must be a boolean')
        if isinstance(view, dict):
            self.view_axes_grid(view)
            if 'sourceBackground' in view:
                background = view['sourceBackground']
                if not isinstance(background, str) or re.fullmatch(r'#[0-9a-f]{6}', background) is None:
                    self.add('/viewDefaults/sourceBackground', 'sourceBackground must be a lowercase #rrggbb color')
        if 'viewDefaults' in doc and self.object(view, '/viewDefaults', 'viewDefaults') and 'bounds' in view:
            bounds = view['bounds']
            if self.numbers(bounds, '/viewDefaults/bounds', 'bounds', 4):
                xmin, ymin, xmax, ymax = bounds
                if all(math.isfinite(v) for v in bounds) and not (xmin < xmax and ymin < ymax):
                    self.add('/viewDefaults/bounds', 'bounds must satisfy xmin < xmax and ymin < ymax')


def structure_issues(data) -> list:
    """Structural issues of a parsed document, including text.block validation."""
    if not isinstance(data, dict):
        return [Issue('schema', '', 'the document must be a JSON object')]
    issues: list = []
    _json_issues(data, '', issues)
    checker = _Structure()
    checker.document(data)
    return issues + checker.issues


def structure_issues_of(data, *, operations=(), elements=(), inputs=()) -> list:
    """Structural issues of the named records only: an edit of a document
    already known to be well formed (``redefine`` inside ``apply_condition``)."""
    issues: list = []
    checker = _Structure()
    for section, keys, check in (('operations', operations, checker.operation),
                                 ('elements', elements, checker.element),
                                 ('inputs', inputs, checker.input_value)):
        records = data.get(section) or {}
        for key in keys:
            if key in records:
                path = '/' + section + _pointer(key)
                _json_issues(records[key], path, issues)
                checker.string(key, path, f'a key of {section}', ID_RE)
                check(key, records[key], path)
    return issues + checker.issues


# ── public API ───────────────────────────────────────────────────────────


def load(source, *, strict: bool = True) -> NativeDocument:
    """Read a document from a dict, a JSON string, bytes or a path.

    The structure is checked; with ``strict`` any structural issue raises
    :class:`LoadError`, otherwise the issues are kept in
    ``doc.schema_issues`` and reported by :func:`validate`. The document is
    copied, so later changes to ``source`` do not reach it.
    """
    try:
        data = _read_source(source)
        if not isinstance(data, dict):
            raise LoadError([Issue('schema', '', 'the document must be a JSON object')])
        issues = structure_issues(data)
        if strict and issues:
            raise LoadError(issues)
        return NativeDocument(copy.deepcopy(data), issues)
    except RecursionError:
        raise LoadError([Issue('schema', '', 'document nesting is too deep')]) from None


def as_document(source) -> NativeDocument:
    """``source`` as a structurally valid document (loads it when needed)."""
    if isinstance(source, NativeDocument):
        if source.schema_issues:
            raise LoadError(source.schema_issues)
        return source
    return load(source, strict=True)


def dump(doc) -> dict:
    """The document as a new JSON object (no defaults added, unknown keys kept)."""
    doc = doc if isinstance(doc, NativeDocument) else load(doc, strict=False)
    return copy.deepcopy(doc.data)


def dumps(doc) -> str:
    """Canonical JSON text of the document (``canonical.py``)."""
    doc = doc if isinstance(doc, NativeDocument) else load(doc, strict=False)
    _check_canonical_paint_order(doc.data)
    return canonical_json(doc.data)


def _check_canonical_paint_order(data):
    """Do not let the generic ECMAScript number encoder round document ranks."""
    elements = data.get('elements') if data.get('format') == DOCUMENT_FORMAT else None
    if isinstance(elements, dict):
        issues = [Issue('schema', _pointer('elements', eid, 'paintOrder'), PAINT_ORDER_REQUIREMENT,
                        elementId=eid)
                  for eid, el in elements.items() if isinstance(el, dict)
                  and 'paintOrder' in el and not valid_paint_order(el['paintOrder'])]
        if issues:
            raise LoadError(issues)


def content_hash(doc) -> str:
    """``"sha256:" + hex(sha256(utf8(dumps(doc))))``; a plain dict is hashed as is."""
    if not isinstance(doc, dict):
        doc = (doc if isinstance(doc, NativeDocument) else load(doc, strict=False)).data
    _check_canonical_paint_order(doc)
    return sha256_of(doc)


def iter_refs(arg):
    """Element IDs referenced by an argument, in order (list items in order)."""
    if not isinstance(arg, dict):
        return
    kind = arg.get('kind')
    if kind == 'ref':
        yield arg.get('elementId')
    elif kind == 'list':
        for item in arg.get('items') or ():
            yield from iter_refs(item)


def _op_refs(op) -> list:
    refs = []
    for arg in (op.get('args') or {}).values():
        refs.extend(iter_refs(arg))
    return refs


def bound_producer(doc: NativeDocument, element_id: str):
    """The producing operation ID of a consistently bound element, else ``None``.

    Consistent means: ``producer.operationId`` exists and lists
    ``{slot: producer.slot, elementId: element_id}`` in its ``outputs``.
    """
    el = doc.elements.get(element_id)
    if not isinstance(el, dict):
        return None
    prod = el.get('producer') or {}
    op = doc.operations.get(prod.get('operationId'))
    if not isinstance(op, dict):
        return None
    for out in op.get('outputs') or ():
        if out.get('elementId') == element_id and out.get('slot') == prod.get('slot'):
            return prod.get('operationId')
    return None


def op_dependencies(doc: NativeDocument) -> dict:
    """``{operationId: set of operationIds it depends on}`` through bound elements."""
    deps = {}
    for op_id, op in doc.operations.items():
        found = set()
        for ref in _op_refs(op):
            producer = bound_producer(doc, ref)
            if producer is not None:
                found.add(producer)
        deps[op_id] = found
    return deps


def cyclic_operations(deps: dict) -> set:
    """Operations that lie on a dependency cycle (strongly connected components
    of two or more operations, or an operation that depends on itself)."""
    index = {}
    low = {}
    on_stack = set()
    stack = []
    result = set()
    counter = 0
    for root in sorted(deps):
        if root in index:
            continue
        work = [(root, iter(sorted(deps[root])))]
        index[root] = low[root] = counter
        counter += 1
        stack.append(root)
        on_stack.add(root)
        while work:
            node, children = work[-1]
            advanced = False
            for child in children:
                if child not in deps:
                    continue
                if child not in index:
                    index[child] = low[child] = counter
                    counter += 1
                    stack.append(child)
                    on_stack.add(child)
                    work.append((child, iter(sorted(deps[child]))))
                    advanced = True
                    break
                if child in on_stack:
                    low[node] = min(low[node], index[child])
            if advanced:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
            if low[node] == index[node]:
                component = []
                while True:
                    member = stack.pop()
                    on_stack.discard(member)
                    component.append(member)
                    if member == node:
                        break
                if len(component) > 1 or node in deps[node]:
                    result.update(component)
    return result


def _version_tuple(text):
    try:
        major, minor = text.split('.')
        return int(major), int(minor)
    except (AttributeError, ValueError):
        return None


def _text_block_registry(args) -> str:
    """The minimum registry for a text.block operation with these arguments."""
    argument = args.get('content') if isinstance(args, dict) else None
    content = argument.get('value') if isinstance(argument, dict) and argument.get('kind') == 'text-block' else None
    version = content.get('version') if isinstance(content, dict) else None
    return _TEXT_BLOCK_REGISTRIES.get(version, '1.14') if isinstance(version, str) else '1.14'


def _needs(reg, record, args, elements):
    """``[(version, slot, elementId | None)]`` newer than ``1.0`` that one
    operation needs: its ``since`` or its text.block content's minimum version
    (``elementId`` ``None``), then each reference whose type fits its family
    slot only since a later registry (``familySince``), in the order of the record's inputs."""
    out = []
    since = record.get('since')
    content_since = _text_block_registry(args) if record['op'] == 'text.block' else since
    if content_since != since:
        out.append((content_since, 'content', None))
    elif _version_tuple(since) is not None and _version_tuple(since) > (1, 0):
        out.append((since, None, None))
    for item in record.get('inputs', []):
        for el_id in iter_refs((args or {}).get(item['slot'])):
            target = elements.get(el_id)
            if not isinstance(target, dict):
                continue
            member = reg.member_since(item['type'], target.get('type'))
            if member is not None:
                out.append((member, item['slot'], el_id))
    return out


def _ggb_path_origins(data):
    """Condition receivers temporarily implemented by an intersection."""
    conditions = data.get('conditions')
    if isinstance(conditions, list):
        for i, condition in enumerate(conditions):
            origin = condition.get('receiverOrigin') if isinstance(condition, dict) else None
            if isinstance(origin, dict) and origin.get('op') in ('point.on_ggb_line', 'point.on_ggb_conic', 'point.on_ggb_locus'):
                yield i, origin['op']


def min_registry_version(doc) -> str:
    """The oldest operation registry a document fits (registry 1.8): the newest
    ``since`` of its operations, of the family members its arguments use
    (``_types.json → familySince``), and of its text.block content versions.
    Returns ``"1.0"`` for a document without them.
    Operations this registry does not know are left out. Library writers
    (``convert``, ``parse_commands``, the edits) declare this version, an
    edit only ever raising it (docs/native/kernel.md §2)."""
    from .registry import registry
    data = doc.data if isinstance(doc, NativeDocument) else doc
    reg = registry()
    elements = data.get('elements') or {}
    best = (1, 0)
    text = '1.0'
    for op in (data.get('operations') or {}).values():
        record = reg.get(op.get('op')) if isinstance(op, dict) else None
        if record is None:
            continue
        for version, _slot, _el in _needs(reg, record, op.get('args'), elements):
            if _version_tuple(version) > best:
                best = _version_tuple(version)
                text = version
    # a suppressed mark of kind ``parallel`` names the registry-1.8 operation ``mark.parallel``
    marks = data.get('suppressedMarks')
    if isinstance(marks, list) and any(isinstance(m, dict) and m.get('kind') == 'parallel' for m in marks):
        since = reg.get('mark.parallel')
        version = '1.8'
        if isinstance(since, dict) and isinstance(since.get('since'), str):
            version = since['since']
        if _version_tuple(version) > best:
            best, text = _version_tuple(version), version
    appearance = data.get('appearance')
    if best < (1, 17) and next(_ggb_path_origins(data), None) is not None:
        return '1.17'
    if best < (1, 17) and isinstance(appearance, dict) and any(
            isinstance(entry, dict) and any(key in entry for key in _GGB_APPEARANCE_FIELDS)
            for entry in appearance.values()):
        return '1.17'
    return text


def raise_registry_version(data: dict) -> None:
    """Raise ``operationRegistryVersion`` of the document data ``data`` (in
    place) to :func:`min_registry_version` when that is newer; never lower it
    (an edit, registry 1.8, kernel.md §2)."""
    declared = _version_tuple(data.get('operationRegistryVersion'))
    need = min_registry_version(data)
    if declared is not None and _version_tuple(need) > declared:
        data['operationRegistryVersion'] = need


def is_newer_registry(version) -> bool:
    """True when a document's ``operationRegistryVersion`` is newer than ours."""
    theirs = _version_tuple(version)
    ours = _version_tuple(REGISTRY_VERSION)
    return theirs is not None and theirs > ours


def _operand_types(elements, refs_arg, reg):
    """The element types of the items of ``refs`` for the type pass of a
    typed slot (registry 1.10), or ``None`` when an item is not a reference,
    dangles or does not fit ``operand`` (its own issue; no cascade)."""
    if not isinstance(refs_arg, dict) or refs_arg.get('kind') != 'list':
        return None
    out = []
    for ref in refs_arg.get('items') or []:
        target = elements.get(ref.get('elementId')) if isinstance(ref, dict) and ref.get('kind') == 'ref' else None
        if target is None or not reg.accepts('operand', target['type']):
            return None
        out.append(target['type'])
    return out


def validate(doc) -> list:
    """All issues of a document: structure first, then the graph rules.

    Graph rules run only on a structurally valid document. Codes:
    ``schema``, ``id_mismatch``, ``duplicate_output``, ``producer_mismatch``,
    ``unknown_slot``, ``missing_slot``, ``dangling_ref``, ``type_mismatch``,
    ``cycle``, ``input_not_free``, ``missing_input``, ``step_unknown_operation``,
    ``step_duplicate_operation``, ``step_duplicate_id``, ``step_empty``,
    ``step_cycle``, ``drag_via_not_free``, ``drag_via_not_upstream``,
    ``needs_newer_registry``, ``region_chain`` (errors) and ``unknown_op``, ``newer_registry``,
    ``seq_duplicate``, ``role_unknown``, ``drag_singular`` (warnings). The
    ``drag`` hints of ``appearance`` (1.12.0) also give ``dangling_ref`` and
    ``type_mismatch`` (``docs/native/kernel.md`` §8.1). A structured text block can
    also report ``invalid_text_block`` or ``invalid_formula``.
    """
    if not isinstance(doc, NativeDocument):
        doc = load(doc, strict=False)
    if doc.schema_issues:
        return list(doc.schema_issues)
    reg = registry()
    issues: list = []
    ops = doc.operations
    elements = doc.elements
    inputs = doc.inputs

    if is_newer_registry(doc.registry_version):
        issues.append(Issue('newer_registry', '/operationRegistryVersion',
                            f'the document needs registry {doc.registry_version}, '
                            f'this library has {REGISTRY_VERSION}', severity='warning'))

    for section, records, id_key in (('operations', ops, 'operationId'), ('elements', elements, 'elementId')):
        for key in sorted(records):
            if records[key]['id'] != key:
                issues.append(Issue('id_mismatch', f'/{section}{_pointer(key)}/id',
                                    f'key {key!r} differs from id {records[key]["id"]!r}', **{id_key: key}))

    declared_version = None if is_newer_registry(doc.registry_version) else _version_tuple(doc.registry_version)
    if declared_version is not None and declared_version < (1, 17):
        for i, name in _ggb_path_origins(doc.data):
            issues.append(Issue('needs_newer_registry', f'/conditions/{i}/receiverOrigin/op',
                                f'{name} needs registry 1.17, the document declares {doc.registry_version}'))
    bound_by: dict = {}
    for op_id in sorted(ops):
        op = ops[op_id]
        path = '/operations' + _pointer(op_id)
        record = reg.get(op['op'])
        if record is None:
            code = 'newer_registry' if is_newer_registry(doc.registry_version) else 'unknown_op'
            issues.append(Issue(code, path + '/op', f"operation {op['op']!r} is not in registry {REGISTRY_VERSION}",
                                operationId=op_id, severity='warning'))
        args = op['args']
        if record is not None and declared_version is not None:
            for version, slot, el_id in _needs(reg, record, args, elements):
                if _version_tuple(version) <= declared_version:
                    continue
                if el_id is None:
                    issue_path = path + ('/args/content/value/version' if slot == 'content' else '/op')
                    subject = args['content']['value']['version'] if slot == 'content' else op['op']
                    issues.append(Issue('needs_newer_registry', issue_path,
                                        f"{subject} needs registry {version}, the document declares "
                                        f"{doc.registry_version}", operationId=op_id))
                else:
                    issues.append(Issue('needs_newer_registry', path + '/args' + _pointer(slot),
                                        f"{elements[el_id]['type']} {el_id!r} fits slot {slot!r} of {op['op']} "
                                        f"since registry {version}, the document declares {doc.registry_version}",
                                        operationId=op_id, elementId=el_id))
        if record is not None:
            if not input_set_matches(record, args):
                issues.append(Issue('missing_slot', path + '/args',
                                    f"{op['op']} needs exactly one of {record['inputSets']}", operationId=op_id))
            declared = {item['slot'] for item in record['inputs']} | {item['slot'] for item in record['params']}
            for slot in sorted(args):
                if slot not in declared:
                    issues.append(Issue('unknown_slot', path + '/args' + _pointer(slot),
                                        f"{op['op']} has no argument slot {slot!r}", operationId=op_id))
            for item in record['inputs']:
                slot = item['slot']
                spath = path + '/args' + _pointer(slot)
                arg = args.get(slot)
                if arg is None:
                    if 'inputSets' in record:
                        continue
                    issues.append(Issue('missing_slot', spath, f"{op['op']} needs argument {slot!r}",
                                        operationId=op_id))
                    continue
                if item['type'] == 'text-block':
                    if arg['kind'] != 'text-block':
                        issues.append(Issue('type_mismatch', spath, 'content: text-block argument required', operationId=op_id))
                    continue
                if item['type'] in ('expr', 'template'):
                    if arg['kind'] != item['type']:
                        issues.append(Issue('type_mismatch', spath, f"argument {slot!r} must be "
                                            f"{'an expression' if item['type'] == 'expr' else 'a template'}",
                                            operationId=op_id))
                        continue
                    refs_arg = args.get('refs')
                    count = len(refs_arg['items']) if isinstance(refs_arg, dict) and refs_arg['kind'] == 'list' \
                        else None
                    if item['type'] == 'expr':
                        result = item.get('result')
                        operands = _operand_types(elements, refs_arg, reg) if result else None
                        for pointer, message in expr_problems(arg['ast'], count, item.get('vars') or (),
                                                              operands, result):
                            issues.append(Issue('formula', spath + '/ast' + pointer, message, operationId=op_id))
                    else:
                        for message in template_problems(arg['value'], count):
                            issues.append(Issue('formula', spath + '/value', message, operationId=op_id))
                    continue
                if item.get('list'):
                    if arg['kind'] != 'list':
                        issues.append(Issue('type_mismatch', spath, f'argument {slot!r} must be a list',
                                            operationId=op_id))
                        continue
                    refs = arg['items']
                    if len(refs) < (item.get('min') or 0):
                        issues.append(Issue('type_mismatch', spath,
                                            f"argument {slot!r} needs at least {item['min']} items",
                                            operationId=op_id))
                    pairs = [(f'{spath}/items/{i}', r) for i, r in enumerate(refs)]
                else:
                    if reg.takes_number_literal(item['type'], doc.registry_version) and arg['kind'] == 'number':
                        continue                       # a number literal (a number slot; a limit since 1.9)
                    pairs = [(spath, arg)]
                for rpath, ref in pairs:
                    if ref['kind'] != 'ref':
                        issues.append(Issue('type_mismatch', rpath,
                                            f'argument {slot!r} must reference an element', operationId=op_id))
                        continue
                    target = elements.get(ref['elementId'])
                    if target is None:
                        issues.append(Issue('dangling_ref', rpath + '/elementId',
                                            f"element {ref['elementId']!r} does not exist", operationId=op_id))
                    elif not reg.accepts(item['type'], target['type']):
                        issues.append(Issue('type_mismatch', rpath + '/elementId',
                                            f"{target['type']} {ref['elementId']!r} does not fit slot "
                                            f"{slot!r} ({item['type']})", operationId=op_id,
                                            elementId=ref['elementId']))
            for item in record['params']:
                slot = item['slot']
                spath = path + '/args' + _pointer(slot)
                arg = args.get(slot)
                if arg is None:
                    if not item.get('optional', False):
                        issues.append(Issue('missing_slot', spath, f"{op['op']} needs parameter {slot!r}",
                                            operationId=op_id))
                elif arg['kind'] != item['type']:
                    issues.append(Issue('type_mismatch', spath, f"parameter {slot!r} must be a {item['type']}",
                                        operationId=op_id))
            if op['op'] == 'text.block':
                from .text_block import block_parameters
                try:
                    block_parameters(*(args.get(key, {}).get('value', default)
                                       for key, default in [('widthEm', 30), ('size', 1), ('align', 'left')]))
                except ValueError as exc:
                    issues.append(Issue('invalid_parameter', path + '/args', str(exc), operationId=op_id))
            if op['op'] == 'region.by_boundary':        # registry 1.9: the chain is told by IDs
                from .kernel.region import chain_problem
                types = {el_id: el['type'] for el_id, el in elements.items()}
                problem = chain_problem(args, types)
                if problem is not None:
                    issues.append(Issue('region_chain', path + '/args', problem, operationId=op_id))
        else:
            for slot in sorted(args):
                for ref in iter_refs(args[slot]):
                    if ref not in elements:
                        issues.append(Issue('dangling_ref', path + '/args' + _pointer(slot),
                                            f'element {ref!r} does not exist', operationId=op_id))
        seen_slots = set()
        for i, out in enumerate(op['outputs']):
            opath = f'{path}/outputs/{i}'
            slot, el_id = out['slot'], out['elementId']
            if slot in seen_slots:
                issues.append(Issue('duplicate_output', opath + '/slot', f'slot {slot!r} is bound twice',
                                    operationId=op_id))
            seen_slots.add(slot)
            if el_id in bound_by:
                issues.append(Issue('duplicate_output', opath + '/elementId',
                                    f'element {el_id!r} is bound twice', operationId=op_id, elementId=el_id))
            bound_by.setdefault(el_id, op_id)
            if record is not None and reg.output_type(record, slot, args, doc) is None:
                issues.append(Issue('unknown_slot', opath + '/slot', f"{op['op']} has no output slot {slot!r}",
                                    operationId=op_id))
            el = elements.get(el_id)
            if el is None:
                issues.append(Issue('producer_mismatch', opath + '/elementId',
                                    f'output element {el_id!r} does not exist', operationId=op_id))
            elif el['producer'] != {'operationId': op_id, 'slot': slot}:
                issues.append(Issue('producer_mismatch', opath,
                                    f'element {el_id!r} names another producer', operationId=op_id,
                                    elementId=el_id))

    for el_id in sorted(elements):
        el = elements[el_id]
        path = '/elements' + _pointer(el_id)
        prod = el['producer']
        op = ops.get(prod['operationId'])
        if op is None:
            issues.append(Issue('producer_mismatch', path + '/producer/operationId',
                                f"operation {prod['operationId']!r} does not exist", elementId=el_id))
            continue
        if bound_producer(doc, el_id) is None:
            issues.append(Issue('producer_mismatch', path + '/producer',
                                f"operation {prod['operationId']!r} does not bind {el_id!r} to slot "
                                f"{prod['slot']!r}", elementId=el_id, operationId=prod['operationId']))
            continue
        record = reg.get(op['op'])
        if record is None:
            continue
        out_type = reg.output_type(record, prod['slot'], op['args'], doc)
        if out_type is not None and out_type != el['type']:
            issues.append(Issue('type_mismatch', path + '/type',
                                f"slot {prod['slot']!r} of {op['op']} produces {out_type}, not {el['type']}",
                                elementId=el_id, operationId=prod['operationId']))
        if record.get('free') is not None and el_id not in inputs and prod['slot'] == free_slot(record) \
                and record['free']['kind'] not in FREE_INPUT_DEFAULTS:
            issues.append(Issue('missing_input', '/inputs' + _pointer(el_id),
                                f'free element {el_id!r} has no input value', elementId=el_id))

    for el_id in sorted(inputs):
        path = '/inputs' + _pointer(el_id)
        if el_id not in elements:
            issues.append(Issue('dangling_ref', path, f'element {el_id!r} does not exist', elementId=el_id))
            continue
        producer = bound_producer(doc, el_id)
        record = reg.get(ops[producer]['op']) if producer is not None else None
        free = record.get('free') if record is not None else None
        if free is not None and elements[el_id]['producer']['slot'] != free_slot(record):
            free = None             # only the element of the first output slot holds the input
        if free is None:
            issues.append(Issue('input_not_free', path, f'element {el_id!r} is not a free input',
                                elementId=el_id))
        elif inputs[el_id]['kind'] != free['kind']:
            issues.append(Issue('type_mismatch', path + '/kind',
                                f"element {el_id!r} takes a {free['kind']} input", elementId=el_id))

    cyclic = cyclic_operations(op_dependencies(doc))
    for op_id in sorted(cyclic):
        issues.append(Issue('cycle', '/operations' + _pointer(op_id),
                            f'operation {op_id!r} depends on itself', operationId=op_id))

    seqs: dict = {}
    for op_id in sorted(ops):
        if 'seq' in ops[op_id]:
            seqs.setdefault(ops[op_id]['seq'], []).append(op_id)
    for seq in sorted(seqs):
        for op_id in seqs[seq][1:]:
            issues.append(Issue('seq_duplicate', '/operations' + _pointer(op_id) + '/seq',
                                f'seq {seq} is also the seq of {seqs[seq][0]!r}', operationId=op_id,
                                severity='warning'))
    appearance = doc.data.get('appearance')
    if isinstance(appearance, dict):
        for el_id in sorted(appearance):
            entry = appearance[el_id]
            if isinstance(entry, dict) and declared_version is not None and declared_version < (1, 17):
                for key in _GGB_APPEARANCE_FIELDS:
                    if key in entry:
                        issues.append(Issue('needs_newer_registry', '/appearance' + _pointer(el_id, key),
                                            f'{key} needs registry 1.17, the document declares {doc.registry_version}',
                                            elementId=el_id))
            if isinstance(entry, dict) and 'role' in entry and entry['role'] not in ROLES:
                issues.append(Issue('role_unknown', '/appearance' + _pointer(el_id) + '/role',
                                    f"role {entry['role']!r} is not one of {', '.join(ROLES)}",
                                    elementId=el_id if el_id in elements else None, severity='warning'))
        if any(isinstance(entry, dict) and 'drag' in entry for entry in appearance.values()):
            from .drag import drag_issues
            issues.extend(drag_issues(doc))
    if 'steps' in doc.data:
        from .steps import step_issues
        issues.extend(step_issues(doc, check_cycle=not cyclic))
    if any(k in doc.data for k in ('conditions', 'suppressedMarks')) or \
            any(isinstance(el, dict) and isinstance(el.get('origin'), dict) and el['origin'].get('kind') == 'auto'
                for el in elements.values()):
        from .conditions.validate import condition_issues
        issues.extend(condition_issues(doc))
    return issues
