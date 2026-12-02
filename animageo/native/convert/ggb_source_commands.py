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

from .ggb_expr import ExprError, REAL_LITERAL
from .ggb_function_analysis import _arguments
from .mapping import dsl_map
from .values import TOL_IMPORT

_CENTERS = {1: 'incenter', 2: 'centroid', 3: 'circumcenter', 4: 'orthocenter'}
_COMMANDS = frozenset(('TriangleCenter', 'Trilinear', 'AngularBisector', 'Angle'))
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
        sector = None
        if name in ('TriangleCenter', 'Trilinear'):
            row = _center_row(name, args, kinds)
            if row is None:
                continue
            refs, types, attrs = args[:3], 'ppp' + 'i' * (len(args) - 3), ('a0',)
            prefix, output_kind = ('triangle_center' if name == 'TriangleCenter' else 'trilinear'), 'point'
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
                    if angle.get('angle_style') not in (None, 0, 1):
                        continue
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
        for label, n in zip(labels, outputs):
            ctx.xml_only.add(n)
            ctx.forced.pop(n, None)
            by_label[label]['inputs'] = args
            if name == 'Angle':
                # The generic angle check also accepts its shown (folded)
                # value. Here numeric agreement must be with the raw XML.
                if n in ctx.expected:
                    ctx.expected[n].pop('range', None)
                if sector is not None:
                    ctx.segment_angle_sectors[n] = sector
        ctx.source_commands.append(SimpleNamespace(name=name, inputs=[norm[n] for n in refs],
                                                   outputs=outputs, source_signature=f'{prefix}_{types}',
                                                   source_row=row))


def unmatched_segment_angles(ctx, records, states, scale):
    """Yield segment angles whose raw value or directed sector cannot be kept."""
    for name, (vertex, headings) in ctx.segment_angle_sectors.items():
        rec = records.get(name)
        if rec is None or rec.status != 'translated' or not rec.native_ids:
            continue
        value = states[rec.native_ids[0]].get('value')
        raw = (ctx.expected.get(name) or {}).get('value')
        if not value or raw is None or abs(raw - value['size']) > TOL_IMPORT or \
                math.dist(vertex, value['vertex']) > TOL_IMPORT * scale or any(
                    abs(math.remainder(value[key] - h, math.tau)) > TOL_IMPORT
                    for key, h in zip(('a0', 'a1'), headings)):
            yield rec.op_id
