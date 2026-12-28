"""Safe source definitions of GeoGebra functions, independent of classic parsing."""
from __future__ import annotations

from dataclasses import dataclass, field
import copy
import math
import re

from .ggb_expr import ExprError, MAX_CHARS, _NAME, _Reader, _tokens
from ..expr.validate import MAX_INTEGER_POWER, MAX_NODES


@dataclass
class GraphCall:
    """One direct graph dependency, with its own scalar reference scope."""

    base: str
    ast: dict
    refs: list
    expanded_refs: list


@dataclass
class FunctionSpec:
    """Source AST and ordered scalar bindings (label or (point, axis))."""

    ast: dict
    refs: list
    domain: list = field(default_factory=lambda: [None, None])
    dependencies: list = field(default_factory=list)
    inlined_calls: list = field(default_factory=list)
    call: GraphCall | None = None


def _label(binding):
    return binding[0] if isinstance(binding, tuple) else binding


class _BoundedReader(_Reader):
    """Function-only source guards; the legacy number reader stays unchanged."""

    def __init__(self, tokens, kinds, variables=()):
        super().__init__(tokens, kinds, variables=variables)
        # postfix() converts superscript integers to float before AST validation.
        # Check the integer first, including values too large for a finite float.
        if any(kind == 'sup' and abs(value) > MAX_INTEGER_POWER for kind, value in tokens):
            raise ExprError('formula_unsupported', 'superscript exceeds the integer power limit')

    def unary(self):
        # The base number reader's unary + does not contribute to AST depth.
        # Bound source recursion too, including long runs of redundant +.
        if self.is_op('+'):
            self.take()
            self.deeper()
            node = self.unary()
            self.depth -= 1
            return node
        return super().unary()

    def exponent(self):
        if self.is_op('+'):
            self.take()
            self.deeper()
            node = self.exponent()
            self.depth -= 1
            return node
        return super().exponent()


class _FunctionReader(_BoundedReader):
    def __init__(self, tokens, kinds, formal, coordinate_graphs):
        super().__init__(tokens, kinds, variables=(formal,))
        self.in_condition = False
        self.coordinate_graphs = coordinate_graphs
        self.dependencies = {}
        self.inlined_calls = {}
        self.expanded = 0

    def reference(self, binding):
        self.dependencies[_label(binding)] = None
        return super().reference(binding)

    def _single_name_argument(self):
        opening = self.peek()[1]
        kind, name = self.peek(1)
        if self.is_op('(', '[') and kind == 'name' and self.is_op(')' if opening == '(' else ']', k=2):
            return name

    def _inline(self, node, refs):
        self.expanded += 1
        if self.expanded > MAX_NODES:
            raise ExprError('formula_unsupported', 'expanded function exceeds expression limits')
        if 'ref' in node:
            return super().reference(refs[node['ref']])
        return {key: [self._inline(child, refs) for child in value] if isinstance(value, list) else value
                for key, value in node.items()}

    def primary(self):
        if self.in_condition and self.is_op('('):
            self.take()
            self.deeper()
            node = self.condition_or()
            self.expect(')')
            self.depth -= 1
            return node
        return super().primary()

    def name(self, name):
        if self.coordinate_graphs is not None and self.is_op('(', '['):
            arg = self._single_name_argument()
            if name in ('x', 'y') and arg not in self.variables and self.kinds.get(arg) == 'point':
                self.i += 3
                return self.reference((arg, name))
            if name not in self.variables and arg in self.variables and name in self.coordinate_graphs:
                # The same formal argument and an unbounded callee need no
                # argument evaluation or domain handling in the imported body.
                spec = self.coordinate_graphs[name]
                self.i += 3
                self.dependencies[name] = None
                self.inlined_calls[name] = None
                return self._inline(spec.ast, spec.refs)
        if name in self.variables:
            return {'var': 'x'}
        if name != 'If' or not self.is_op('(', '['):
            return super().name(name)
        close = ')' if self.take()[1] == '(' else ']'
        self.deeper()
        previous = self.in_condition
        self.in_condition = True
        cond = self.condition_or()
        self.in_condition = False
        self.expect(',')
        items = [cond, self.sum()]
        if self.is_op(','):
            self.take()
            items.append(self.sum())
        self.expect(close)
        self.in_condition = previous
        self.depth -= 1
        return {'if': items}

    def condition_or(self):
        node = self.condition_and()
        while self.is_op('||'):
            self.take()
            node = {'or': [node, self.condition_and()]}
        return node

    def condition_and(self):
        node = self.condition_not()
        while self.is_op('&&'):
            self.take()
            node = {'and': [node, self.condition_not()]}
        return node

    def condition_not(self):
        if self.is_op('!'):
            self.take()
            self.deeper()
            node = {'not': [self.condition_not()]}
            self.depth -= 1
            return node
        left = self.sum()
        node = None
        while self.is_op('<', '<=', '>', '>='):
            sign = self.take()[1]
            right = self.sum()
            comparison = {'cmp': sign, 'args': [left, right]}
            node = comparison if node is None else {'and': [node, comparison]}
            left = right
        return left if node is None else node


_HEADER = re.compile(r'^\s*(.*?)\s*\(([^()]*)\)\s*=(?!=)(.*)$', re.DOTALL)
_Y_HEADER = re.compile(r'^\s*y\s*=(?!=)(.*)$', re.DOTALL)
# GeoGebra saves a graph with its label in front: ``i: y = (-abs(x)) + 4``.
_LABEL_HEADER = re.compile(r'^\s*([^\s:=(),]+)\s*:(?![:=])(.*)$', re.DOTALL)


def parse_function(text, kinds, *, label, coordinate_graphs=None, _template=False) -> FunctionSpec:
    """Read a bare body, matching ``f(x)=``/``f(t)=``, or ``y=`` graph,
    each optionally after the source label ``f:`` (another label is refused).

    If and comparisons are opt-in here; parse_number retains its language.
    Named graph imports pass prior unbounded coordinate graphs and accept
    point coordinates. Anonymous graph arguments retain the scalar grammar.
    Only variable nodes normalize to x. Source object names remain unchanged.
    Parsing never evaluates the function or executes source text.
    """
    from ..expr.validate import problems

    text = str(text)
    if len(text) > MAX_CHARS:
        raise ExprError('formula_unsupported', 'function definition exceeds expression limits')
    named = _LABEL_HEADER.match(text)
    if named:
        if named.group(1) != label:
            raise ExprError('formula_unsupported', 'function header must match its source label and one variable')
        text = named.group(2)
    formal = 'x'
    header = _HEADER.match(text)
    if header:
        name, formal, text = (p.strip() for p in header.groups())
        if name != label or not _NAME.fullmatch(formal):
            raise ExprError('formula_unsupported', 'function header must match its source label and one variable')
    else:
        header = _Y_HEADER.match(text)
        if header:
            text = header.group(1)
    reader = _FunctionReader(_tokens(text, conditions=True), kinds, formal, coordinate_graphs)
    ast = reader.read()
    if problems(ast, len(reader.labels), vars=('x', 'y') if _template else ('x',)):
        raise ExprError('formula_unsupported', 'function exceeds expression limits or condition grammar')
    return FunctionSpec(ast, reader.labels, dependencies=list(reader.dependencies),
                        inlined_calls=list(reader.inlined_calls))


def _link_call(spec, text, label, kinds, norm, graphs):
    """Read the outer expression independently of the fully expanded XML proof.

    Calls use the same formal argument. A bounded graph or a snapshot of
    multiple graphs cannot certify such a live edge.
    """
    if len(spec.inlined_calls) != 1:
        return
    name, = spec.inlined_calls
    parent = graphs[name]
    if parent.inlined_calls and parent.call is None:
        return
    placeholder = FunctionSpec({'var': 'y'}, [])
    template = parse_function(text, kinds, label=label, coordinate_graphs={name: placeholder}, _template=True)
    bindings = parent.call.expanded_refs if parent.call else parent.refs
    if len(bindings) + len(template.refs) <= MAX_NODES:
        spec.call = GraphCall(norm[name], template.ast, template.refs, bindings + template.refs)


def source_ref_names(spec, ctx):
    """Translate source labels by identity, never by their current values."""
    normalized = {source: name for name, source in ctx.display.items()}
    return [normalized.get(label, label) for label in map(_label, spec.refs)]


def source_ref_values(spec, ctx):
    """Original XML numbers and point coordinates, independent of the native graph."""
    out = []
    for binding, name in zip(spec.refs, source_ref_names(spec, ctx)):
        expected = ctx.expected.get(name)
        if isinstance(binding, tuple):
            xy = expected.get('value') if expected and expected.get('kind') == 'point' else None
            value = xy['xy'.index(binding[1])] if xy is not None else None
        else:
            value = expected.get('value') if expected and expected.get('kind') in ('number', 'angle') else None
        if not isinstance(value, (float, int)) or isinstance(value, bool) or not math.isfinite(value):
            return None
        out.append(float(value))
    return out


def coordinate_suffix(index):
    return f'coordinate/{index}'


def source_report_value(spec, ctx):
    values = source_ref_values(spec, ctx)
    if values is None:
        return None
    return {'kind': 'function', 'value': {'expr': copy.deepcopy(spec.ast), 'refs': values,
                                         'domain': list(spec.domain)}}


def _parse_domain(text, kinds):
    """The number-expression language with bounded source recursion/conversion."""
    from ..expr.validate import problems

    text = str(text)
    if len(text) > MAX_CHARS:
        raise ExprError('formula_unsupported', 'function domain exceeds expression limits')
    reader = _BoundedReader(_tokens(text), kinds)
    ast = reader.read()
    if problems(ast, len(reader.labels)):
        raise ExprError('formula_unsupported', 'function domain exceeds expression limits')
    return ast, reader.labels


def read_functions(infos, norm, ctx) -> None:
    """Read source definitions even when classic parsing made no object."""
    from ..expr import evaluate
    from ..expr.evaluate import ExprError as EvaluationError

    kinds = {info['label']: info['type'] for info in infos}
    coordinate_graphs = {}
    for info in infos:
        if info['type'] != 'function':
            continue
        name = norm[info['label']]
        forced = ctx.forced.get(name)
        if forced and forced[0] not in ('parse_error', 'unsupported_signature', 'no_registry_op'):
            continue
        command, inputs = info.get('command'), info.get('inputs', [])
        if command not in ('Expression', 'Function'):
            continue
        try:
            if command == 'Expression' and len(inputs) == 1:
                spec = parse_function(inputs[0], kinds, label=info['label'], coordinate_graphs=coordinate_graphs)
            elif command == 'Function' and len(inputs) == 3:
                if inputs[0].strip() in kinds:
                    raise ExprError('formula_unsupported', 'Function of a source object is not an inline definition')
                spec = parse_function(inputs[0], kinds, label=info['label'], coordinate_graphs=coordinate_graphs)
                domain = []
                for text in inputs[1:]:
                    ast, refs = _parse_domain(text, kinds)
                    if refs:
                        raise ExprError('unsupported_signature', 'function domain depends on source objects')
                    domain.append(evaluate(ast))
                spec.domain = domain
            else:
                raise ExprError('unsupported_signature', 'unsupported source function definition')
            _link_call(spec, inputs[0], info['label'], kinds, norm, coordinate_graphs)
        except (ExprError, EvaluationError) as exc:
            reason = exc.reason if isinstance(exc, ExprError) else 'formula_unsupported'
            ctx.forced[name] = (reason, str(exc))
            continue
        ctx.forced.pop(name, None)
        ctx.functions[name] = spec
        if spec.domain == [None, None] and any(isinstance(binding, tuple) for binding in spec.refs):
            coordinate_graphs[info['label']] = spec
        expected = source_report_value(spec, ctx)
        if expected is not None:
            ctx.expected[name] = expected
    from .ggb_dilation import read_dilations
    read_dilations(infos, norm, ctx)
    _read_graph_points(infos, norm, ctx)


def _read_graph_points(infos, norm, ctx):
    """Only XML Point(f): saved x is its free input, saved y is a check.

    A domain clamps x and a piecewise ``If`` has no value in its gaps, in
    GeoGebra as in ``point.on_function`` (map version 6 reads these points;
    the operation and its kernel are unchanged): the saved point checks the
    branch it is on."""
    for info in infos:
        inputs = info.get('inputs', [])
        if info['type'] != 'point' or info.get('command') != 'Point' or len(inputs) != 1:
            continue
        function = norm.get(inputs[0])
        if function not in ctx.functions and function not in ctx.dilations:
            continue
        name = norm[info['label']]
        forced = ctx.forced.get(name)
        if forced and forced[0] not in ('parse_error', 'unsupported_signature', 'no_registry_op'):
            continue
        coords = info.get('coords') or {}
        x, z = coords.get('x'), coords.get('z')
        if x is None or z is None or not math.isfinite(x) or not math.isfinite(z) or z == 0:
            ctx.forced[name] = ('unsupported_signature', 'нет конечной исходной абсциссы свободной точки графика')
            continue
        x = x / z
        if not math.isfinite(x):
            ctx.forced[name] = ('unsupported_signature', 'нет конечной исходной абсциссы свободной точки графика')
            continue
        ctx.forced.pop(name, None)
        ctx.function_points[name] = function, x


def _source_indices(tree, indices):
    """Reindex repeated bindings into the source parser's unique reference list."""
    if 'ref' in tree:
        return {'ref': indices[int(tree['ref'])]}
    return {key: [_source_indices(child, indices) for child in value] if isinstance(value, list)
            else value for key, value in tree.items()}


def verify_function(spec, native_value, actual_ref_ids, expected_ref_ids, expected_ref_values, scale):
    """Verify the definition and bindings against source, not successful evaluation.

    Structure, variable normalization, ordered object IDs and domain must match
    exactly. Ref values use the existing import comparison, with no new tolerance.
    Missing independent source evidence leaves the definition unchecked.
    """
    from .values import compare

    if spec is None or expected_ref_ids is None or expected_ref_values is None:
        return 'not_checked', None
    count = 1 + len(spec.call.refs) if spec.call else len(spec.refs)
    if len(expected_ref_ids) != count or None in expected_ref_ids or len(expected_ref_values) != len(spec.refs) or any(
            value is None or not isinstance(value, (int, float)) or isinstance(value, bool)
            or not math.isfinite(value) for value in expected_ref_values):
        return 'not_checked', None
    if not isinstance(native_value, dict) or actual_ref_ids != expected_ref_ids:
        return 'failed', None
    expression = native_value.get('expr')
    if spec.call:
        from ..expr.validate import problems

        # The base's refs come first, then the caller's. A source point
        # coordinate used in both scopes appears twice in the native value.
        positions = {binding: i for i, binding in enumerate(spec.refs)}
        ordered = spec.call.expanded_refs
        if any(b not in positions for b in ordered) or problems(expression, len(ordered), vars=('x',)):
            return 'failed', None
        indices = [positions[b] for b in ordered]
        expression = _source_indices(expression, indices)
        expected_ref_values = [expected_ref_values[i] for i in indices]
    if expression != spec.ast or native_value.get('domain') != list(spec.domain):
        return 'failed', None
    actual = native_value.get('refs')
    if not isinstance(actual, list) or len(actual) != len(expected_ref_values):
        return 'failed', None
    delta = 0.0
    for expected, value in zip(expected_ref_values, actual):
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
            return 'failed', None
        status, difference = compare({'kind': 'number', 'value': expected},
                                     {'kind': 'number', 'value': value}, scale)
        if status != 'passed':
            return status, difference
        delta = max(delta, difference)
    if spec.inlined_calls and spec.call is None:
        # Matching the expanded expression does not verify the source call edge.
        return 'not_checked', None
    return 'passed', delta
