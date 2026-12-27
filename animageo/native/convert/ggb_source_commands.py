"""Lower selected XML-only signatures into existing native operations.

The classic dispatch table describes classic commands only. These adapters
retain source argument order and use saved geometry as verification, not
as a replacement for live references.
"""
from __future__ import annotations

import copy
import math
import re
from decimal import Decimal, InvalidOperation
from types import SimpleNamespace

from .ggb_expr import ExprError, MAX_CHARS, REAL_LITERAL, _tokens, parse_number
from .ggb_function_analysis import _arguments
from .mapping import dsl_map
from .values import TOL_IMPORT

_CENTERS = {1: 'incenter', 2: 'centroid', 3: 'circumcenter', 4: 'orthocenter'}
_COMMANDS = frozenset(('TriangleCenter', 'Trilinear', 'AngularBisector', 'Angle', 'Point', 'Segment', 'Intersect'))
_RECOVERABLE = frozenset(('no_registry_op', 'unsupported_signature', 'parse_error'))
_LINEAR = {'line': 'l', 'segment': 's'}


def snapshot_commands(root):
    """Read argument and output attributes before classic parsing."""
    return [copy.deepcopy(n) for n in root.findall('./construction/command') if n.get('name') in _COMMANDS]


def _decimal(text, labels):
    if text in labels or len(text) > 100 or not re.fullmatch(REAL_LITERAL, text):
        return None
    try:
        value = Decimal(text.replace('−', '-'))
    except InvalidOperation:
        return None
    return value if math.isfinite(float(value)) else None


def _center_row(name, args, kinds):
    if len(args) != (4 if name == 'TriangleCenter' else 6) or any(kinds.get(p) != 'point' for p in args[:3]):
        return None
    numbers = [_decimal(s, kinds) for s in args[3:]]
    if name == 'TriangleCenter':
        center = _CENTERS.get(numbers[0])
    else:
        k, l, m = numbers
        center = 'incenter' if k is not None and float(k) != 0 and k == l == m else None
    if center is not None:
        return {'op': 'triangle.' + center, 'args': ['a', 'b', 'c'], 'outputs': ['point']}


def _segment_carrier(info, point_of):
    coords = info.get('coords')
    if coords is not None:
        a, b, c = (coords.get(key) for key in ('x', 'y', 'z'))
        if None not in (a, b, c) and 0 < (length := math.hypot(a, b)) < math.inf:
            return a / length, b / length, c / length
    elif info.get('command') == 'Segment' and len(info.get('inputs', ())) == 2:
        first, second = map(point_of, info['inputs'])
        if first is not None and second is not None:
            dx, dy = second[0] - first[0], second[1] - first[1]
            if 0 < (length := math.hypot(dx, dy)) < math.inf:
                a, b = -dy / length, dx / length
                return a, b, -(a * first[0] + b * first[1])


def _segment_sector(refs, by_label, point_of):
    first, second = (_segment_carrier(by_label[n], point_of) for n in refs)
    if first is None or second is None:
        return None
    a, b, c = first
    d, e, f = second
    det = a * e - b * d
    if det:
        vertex = ((b * f - c * e) / det, (c * d - a * f) / det)
        if all(map(math.isfinite, vertex)):
            return vertex, (math.atan2(-a, b), math.atan2(-d, e))


def _constant_parameter(text, kinds):
    from ..expr import ExprError as EvaluationError, evaluate

    try:
        ast, refs = parse_number(text, kinds)
        if not refs:
            return min(1., max(0., evaluate(ast)))
    except (ExprError, EvaluationError):
        pass


def _scaled_point(text, kinds):
    """Read only Point * Polygon[Point, Point, Point], not arbitrary commands."""
    if len(text) > MAX_CHARS:
        return None
    try:
        tokens = _tokens(text)
    except ExprError:
        return None
    if tokens[:1] == [('op', '(')] and tokens[-1:] == [('op', ')')]:
        tokens = tokens[1:-1]
    if len(tokens) != 10 or tokens[1:3] != [('op', '*'), ('name', 'Polygon')] or 'Polygon' in kinds:
        return None
    brackets = tokens[3], tokens[9]
    if brackets not in ((('op', '['), ('op', ']')), (('op', '('), ('op', ')'))) or \
            tokens[5] != ('op', ',') or tokens[7] != ('op', ','):
        return None
    refs = [tokens[i][1] for i in (0, 4, 6, 8)
            if tokens[i][0] == 'name' and kinds.get(tokens[i][1]) == 'point']
    return refs if len(refs) == 4 else None


def _saved_segment(info, start):
    """Recover the ordered endpoints from GeoGebra's unnormalized carrier."""
    if start is None or not all(map(math.isfinite, start)):
        return None
    a, b, c = ((info.get('coords') or {}).get(k) for k in ('x', 'y', 'z'))
    if None in (a, b, c):
        return None
    length = math.hypot(a, b)
    if length == 0:
        return {'kind': 'segment', 'value': [start, start]} if c == 0 else None
    nx, ny = a / length, b / length
    offset = nx * start[0] + ny * start[1] + c / length
    x, y = start[0] - offset * nx, start[1] - offset * ny
    end = [x + b, y - a]
    if all(map(math.isfinite, (length, x, y, *end))):
        return {'kind': 'segment', 'value': [[x, y], end]}


def _indexed_arc_ray_refusal(index, paths, by_label):
    if index is None:
        return 'вычисляемый индекс пересечения не переносится'
    if index not in (1, 2):
        return 'индекс пересечения должен быть 1 или 2'
    if any(by_label[n].get('outlying_intersections') for n in paths):
        return 'пересечение с продолжением пути (outlyingIntersections) не переносится'
    return None


def _regular_evidence(group, by_label, norm, ctx, point_of):
    """Recover XML witnesses for sides whose carrier vanished at collapse.

    GeoGebra stores the raw cross product of the endpoints. When a side
    is at machine precision, normalizing that product amplifies the
    cancellation in its constant term. Use the two stored points instead.
    """
    a, b, raw = group[0]['inputs']
    n = _decimal(raw, by_label)
    if n is None or not 3 <= n <= 100 or n != int(n):
        return
    n = int(n)
    vertices = [point_of(a), point_of(b)] + [None] * (n - 2)
    positions = [ctx.output_positions.get(norm[i['label']]) for i in group]
    if None in positions or len(set(positions)) != len(group):
        return
    for info, k in zip(group, positions):
        if n < k <= 2*n-2 and info['type'] == 'point':
            vertices[k - n + 1] = point_of(info['label'])
    for info, k in zip(group, positions):
        name = norm[info['label']]
        if k == 0 and info['type'] == 'polygon' and None not in vertices:
            ctx.expected[name] = {'kind': 'polygon', 'value': vertices}
        if info['type'] != 'segment' or not 1 <= k <= n:
            continue
        ends = [vertices[k-1], vertices[k % n]]
        if None in ends:
            continue
        saved = {'kind': 'segment', 'value': ends}
        if ctx.expected.get(name) is None:
            ctx.expected[name] = saved
            continue
        xyz = [(info.get('coords') or {}).get(key) for key in ('x', 'y', 'z')]
        if None in xyz:
            continue
        scale = max(1., *(abs(c) for p in ends for c in p))
        error = 8 * math.ulp(scale)
        if max(abs(xyz[0]), abs(xyz[1]), abs(xyz[2]) / scale) <= error:
            ctx.zero_segment_ends[name] = saved


def read_polygon_sides(infos, norm, ctx, point_of):
    """Split named sides when an independent vertex could be undefined.

    The XML slot, including gaps in the output list, identifies the endpoints.
    Keep the single operation for ordinary polygons of free points with a full
    set of outputs. There is no unrelated upstream failure in that case.
    """
    from .ggb import ggb_value

    by_label = {i['label']: i for i in infos}
    groups = {}
    for info in infos:
        if info.get('command') == 'Polygon' and not info.get('invalid_inputs'):
            groups.setdefault(info['paint_position'][0], []).append(info)
    for group in groups.values():
        vertices = group[0]['inputs']
        count = len(vertices)
        if count < 3 or any(by_label.get(v, {}).get('type') != 'point' for v in vertices):
            if count == 3:
                _regular_evidence(group, by_label, norm, ctx, point_of)
            continue
        positions = [ctx.output_positions.get(norm[i['label']]) for i in group]
        if (any(k is None or k > count for k in positions) or len(set(positions)) != len(group)
                or any(info['type'] != ('segment' if k else 'polygon') for info, k in zip(group, positions))):
            continue
        if len(group) == count + 1 and not any(by_label[v].get('command') or norm[v] in ctx.forced
                                               for v in vertices):
            continue
        for info, k in zip(group, positions):
            name = norm[info['label']]
            if name in ctx.forced and ctx.forced[name][0] in _RECOVERABLE:
                del ctx.forced[name]
            if k:
                ctx.appearance.setdefault(name, {})['polygonSide'] = True
                info['inputs'] = [vertices[k-1], vertices[k % count]]
                saved = ggb_value(info, point_of)
                if saved and saved['kind'] == 'segment':
                    if ctx.expected.get(name) is None:
                        ctx.expected[name] = saved
                    elif all((info.get('coords') or {}).get(key) == 0 for key in ('x', 'y', 'z')):
                        ctx.zero_segment_ends[name] = saved
            ctx.source_commands.append(SimpleNamespace(
                name='Polygon', inputs=[norm[v] for v in info['inputs']], outputs=[name],
                source_signature='segment_pp' if k else 'polygon'))


def read_commands(nodes, infos, norm, ctx, point_of):
    """Schedule source lowerings alongside classic producers."""
    by_label = {i['label']: i for i in infos}
    kinds = {n: i['type'] for n, i in by_label.items()}
    for node in nodes:
        name = node.attrib['name']
        out = node.find('output')
        if out is None or ('a0' not in out.attrib and name != 'AngularBisector'):
            continue
        try:
            args = [s.strip() for s in _arguments(node.find('input'))]
        except ExprError:
            continue
        sector = adapter = saved_segment = refusal = None
        literals = []
        if name in ('TriangleCenter', 'Trilinear'):
            row = _center_row(name, args, kinds)
            if row is None:
                continue
            refs, types, attrs = args[:3], 'ppp' + 'i' * (len(args) - 3), ('a0',)
            prefix, output_kind = ('triangle_center' if name == 'TriangleCenter' else 'trilinear'), 'point'
        elif name == 'Point':
            if len(args) != 2 or kinds.get(args[0]) not in ('segment', 'arc', 'conicpart', 'conic'):
                continue
            named = kinds.get(args[1]) == 'numeric'
            t = None if named else _constant_parameter(args[1], kinds)
            if not named and t is None:
                continue
            path_type = {'segment': 's', 'conic': 'c'}.get(kinds[args[0]], 'a')
            refs, types, attrs = args if named else args[:1], path_type + ('n' if named else 'i'), ('a0',)
            prefix, output_kind = 'point', 'point'
            # Keep the pre-1.17 lowering for a literal on a segment.
            adapter = ('point_on_segment' if types == 'si' else 'point_at_parameter', t)
            row = None
        elif name == 'Segment':
            if len(args) != 2 or kinds.get(args[0]) != 'point':
                continue
            scale = _scaled_point(args[1], kinds)
            saved_segment = _saved_segment(by_label.get(out.get('a0'), {}), point_of(args[0]))
            if scale is None or saved_segment is None:
                continue
            refs, types, attrs = [args[0], *scale], 'p?', ('a0',)
            prefix, output_kind = 'segment', 'segment'
            row, adapter = None, ('scaled_endpoint', None)
        elif name == 'Intersect':
            pair = {kinds.get(n) for n in args[:2]}
            if len(args) != 3 or pair not in ({'arc', 'ray'}, {'conicpart', 'ray'}):
                continue
            refs = args[:2]
            index = _decimal(args[2], kinds)
            refusal = _indexed_arc_ray_refusal(index, refs, by_label)
            attrs, output_kind = ('a0',), 'point'
            prefix, types = 'intersect', ('rai' if kinds[refs[0]] == 'ray' else 'ari')
            if refusal is None:
                literals = [int(index)]
                row = {'op': 'intersect.ggb_ray_arc', 'index': {'input': 2},
                       'args': ['line' if kinds[n] == 'ray' else 'circle' for n in refs],
                       'outputs': {'byValue': ['first', 'second']}}
        else:
            if len(args) != 2 or any(kinds.get(n) not in _LINEAR for n in args):
                continue
            refs = args
            types = ''.join(_LINEAR[kinds[n]] for n in refs)
            if name == 'AngularBisector' and types in ('ls', 'sl'):
                row = dsl_map().lookup('angular_bisector_ll')
                prefix, output_kind, attrs = 'angular_bisector', 'line', ('a0', 'a1')
            elif name == 'Angle' and types in ('sl', 'ss'):
                row = {'op': 'angle.between_lines', 'args': ['first', 'second'], 'outputs': ['angle']}
                prefix, output_kind, attrs = 'angle', 'angle', ('a0',)
                if types == 'ss':
                    angle = by_label.get(out.get('a0'), {})
                    if angle.get('angle_style') != 1:
                        refusal = 'угол между отрезками переносится только в явно заданном режиме меньшего угла'
                    else:
                        sector = _segment_sector(refs, by_label, point_of)
                        if sector is None:
                            continue
            else:
                continue
        if set(out.attrib).difference(attrs):
            continue
        labels = [out.attrib[a] for a in attrs if out.get(a) in by_label]
        if any(by_label[label].get('command') != name or kinds[label] != output_kind for label in labels):
            continue
        outputs = [norm[label] for label in labels]
        if not outputs or len(set(outputs)) != len(outputs) or any(
                n in ctx.xml_only or (n in ctx.forced and ctx.forced[n][0] not in _RECOVERABLE)
                for n in outputs):
            continue
        if refusal is not None:
            for n in outputs:
                ctx.forced[n] = ('unsupported_signature', refusal)
            continue
        for label, n in zip(labels, outputs):
            ctx.xml_only.add(n)
            ctx.forced.pop(n, None)
            by_label[label]['inputs'] = args
            if saved_segment is not None:
                ctx.expected[n] = by_label[label]['saved_segment'] = saved_segment
            if name == 'Angle':
                # Check the numeric value directly. For a minor segment
                # angle, keep a separate witness of the raw XML sweep.
                if n in ctx.expected:
                    ctx.expected[n].pop('range', None)
                if sector is not None:
                    vertex, headings = sector
                    saved = ctx.expected.get(n, {}).get('value')
                    ctx.segment_angle_sectors[n] = vertex, headings, saved
                    if saved is not None and 0 <= saved <= math.tau:
                        numeric = min(saved, math.tau - saved)
                        ctx.expected[n]['value'] = by_label[label]['shown_angle'] = numeric
        ctx.source_commands.append(SimpleNamespace(name=name, inputs=[norm[n] for n in refs] + literals,
                                                   outputs=outputs, source_signature=f'{prefix}_{types}',
                                                   source_row=row, source_adapter=adapter))


def build_small_geometry(builder, cmd, inputs, rec):
    from .construction import _num
    from .ggb_inline import argument_helper
    from .keys import operation_id

    def emit(suffix, op, args, slot, type_=None):
        return argument_helper(builder, rec, suffix, op, args, slot, type_=type_)

    def binary(op, a, b):
        return {'op': op, 'args': [a, b]}

    def expression(ast, *refs):
        return {'expr': {'kind': 'expr', 'ast': ast}, 'refs': {'kind': 'list', 'items': list(refs)}}

    adapter, t = cmd.source_adapter
    refs = [builder.arg_for(n, '', ()) for n in inputs]
    first, second = {'ref': 0}, {'ref': 1}
    if adapter == 'point_at_parameter':
        from .construction import _Untranslated
        types = [builder.doc['elements'].get(arg.get('elementId'), {}).get('type') for arg in refs]
        if types[0] not in ('circle', 'segment', 'arc') or t is None and types[1] != 'number':
            raise _Untranslated('unsupported_signature', 'параметр точки на этом пути не поддерживается')
        op, slot = 'point.at_parameter', 'point'
        args = {'path': refs[0], 'parameter': refs[1] if t is None else _num(t)}
    elif adapter == 'point_on_segment':
        ends = [emit(f'end-{i}', 'polygon.vertex', {'of': refs[0], 'k': _num(i)}, 'vertex', 'point')
                for i in (1, 2)]
        ast = binary('+', binary('*', {'num': 1 - t}, first), binary('*', {'num': t}, second))
        op, args, slot = 'point.expression', expression(ast, *ends), 'point'
    else:
        start, factor_point, *vertices = refs
        poly = emit('triangle', 'polygon.by_points', {'vertices': {'kind': 'list', 'items': vertices}},
                    'polygon')
        area = emit('area', 'measure.area', {'of': poly}, 'number')
        end = emit('end', 'point.expression', expression(binary('*', first, second), factor_point, area), 'point')
        op, args, slot = 'segment.by_points', {'a': start, 'b': end}, 'segment'
    oid = operation_id(builder.ns, rec.key)
    eid = builder.add_element(rec.name, rec, oid, slot, slot)
    builder.doc['operations'][oid] = {'id': oid, 'op': op, 'args': args,
                                     'outputs': [{'slot': slot, 'elementId': eid}]}
    rec.op_id = oid


def unmatched_segment_angles(ctx, records, states, scale):
    """Yield segment angles whose raw value or directed sector cannot be kept."""
    for name, (vertex, headings, raw) in ctx.segment_angle_sectors.items():
        rec = records.get(name)
        if rec is None or rec.status != 'translated' or not rec.native_ids:
            continue
        value = states[rec.native_ids[0]].get('value')
        if not value or raw is None or not 0 <= raw <= math.tau:
            yield rec.op_id
            continue
        sweep = (headings[1] - headings[0]) % math.tau
        size = raw
        if sweep > math.pi:
            headings = headings[::-1]
            size = math.tau - raw
        if abs(math.remainder(raw - sweep, math.tau)) > TOL_IMPORT or \
                abs(size - value['size']) > TOL_IMPORT or \
                math.dist(vertex, value['vertex']) > TOL_IMPORT * scale or any(
                    abs(math.remainder(value[key] - h, math.tau)) > TOL_IMPORT
                    for key, h in zip(('a0', 'a1'), headings)):
            yield rec.op_id
