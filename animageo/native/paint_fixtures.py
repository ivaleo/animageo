"""Fixtures of the paint of the renderer (1.11.0rc3): ``animageo-paint-parity/v1``
in ``animageo/native/parity/v1/paint``.

One file per theme: ``{format, id, registry, generatedBy, cases: [{name,
document, style, t, timeline, expect}]}`` — ``expect`` is
:func:`~animageo.native.paint.resolve_paint` of the document under
``style`` (a style JSON, ``null`` — no style) at ``t`` of ``timeline``
(both ``null`` — the document as it is). Numbers compare with ``1e-9``
(absolute); everything else exactly. The documents are built here;
expectations are what this library gives. The scenes: ticks 1/2/3 and the
wave, the automatic radius of an angle, point shapes and arrows, caps and
dashes with their fit, label anchors by type, the format of values, the
layers, ``text.free``, the base without a style and under the built-in one,
roles, hatching, a style track of a timeline; registry 1.6: graphs and
conics (``paint_curves``); the angle marker fitted to its sides
(``paint_angle_fit``, 1.13.0); registry 1.9: regions (``paint_regions``).
"""
from __future__ import annotations

import copy
import json
import math
from pathlib import Path

from ._fixture_registry import BASELINE_VERSION as FIXTURE_REGISTRY_VERSION

__all__ = ['PAINT_PARITY_FORMAT', 'DEFAULT_DIR', 'build_fixtures', 'write_fixtures', 'check_fixtures',
           'verify_fixture', 'verify_fixtures']

PAINT_PARITY_FORMAT = 'animageo-paint-parity/v1'
DEFAULT_DIR = Path(__file__).resolve().parent / 'parity' / 'v1' / 'paint'
TOLERANCE = 1e-9


def _ref(el_id):
    return {'kind': 'ref', 'elementId': el_id}


def _refs(*el_ids):
    return {'kind': 'list', 'items': [_ref(e) for e in el_ids]}


def _num(v):
    return {'kind': 'number', 'value': v}


class _Doc:
    def __init__(self, doc_id, bounds=(-1, -1, 7, 5)):
        self.doc = {'format': 'animageo-construction/v1', 'documentId': doc_id,
                    'operationRegistryVersion': FIXTURE_REGISTRY_VERSION, 'operations': {}, 'elements': {},
                    'inputs': {}, 'viewDefaults': {'bounds': list(bounds)}, 'appearance': {}}

    def op(self, name, args, outputs, op_id=None):
        op_id = op_id or 'op_' + outputs[0][1]
        self.doc['operations'][op_id] = {'id': op_id, 'op': name, 'args': args,
                                         'outputs': [{'slot': s, 'elementId': e} for s, e, _t in outputs]}
        for slot, el_id, type_ in outputs:
            self.doc['elements'][el_id] = {'id': el_id, 'type': type_, 'displayName': el_id,
                                           'producer': {'operationId': op_id, 'slot': slot}}
        return self

    def free(self, el_id, x, y):
        self.op('point.free', {}, [('point', el_id, 'point')])
        self.doc['inputs'][el_id] = {'kind': 'point', 'value': [x, y]}
        return self

    def two(self, name, el_id, a, b, type_, slots=('a', 'b')):
        return self.op(name, {slots[0]: _ref(a), slots[1]: _ref(b)}, [(type_, el_id, type_)])

    def segment(self, el_id, a, b):
        return self.two('segment.by_points', el_id, a, b, 'segment')

    def line(self, el_id, a, b):
        return self.two('line.by_points', el_id, a, b, 'line')

    def ray(self, el_id, a, b):
        return self.two('ray.by_points', el_id, a, b, 'ray', slots=('origin', 'through'))

    def vector(self, el_id, a, b):
        return self.two('vector.by_points', el_id, a, b, 'vector')

    def circle(self, el_id, center, through):
        return self.two('circle.center_point', el_id, center, through, 'circle', slots=('center', 'through'))

    def polygon(self, el_id, *vertices):
        return self.op('polygon.by_points', {'vertices': _refs(*vertices)}, [('polygon', el_id, 'polygon')])

    def arc(self, el_id, center, a, b):
        return self.op('arc.center_two_points', {'center': _ref(center), 'a': _ref(a), 'b': _ref(b)},
                       [('arc', el_id, 'arc')])

    def sector(self, el_id, center, a, b):
        return self.op('sector.center_two_points', {'center': _ref(center), 'a': _ref(a), 'b': _ref(b)},
                       [('sector', el_id, 'sector')])

    def polyline(self, el_id, *points):
        return self.op('polyline.by_points', {'points': _refs(*points)}, [('polyline', el_id, 'polyline')])

    def angle(self, el_id, a, vertex, b):
        return self.op('angle.by_points', {'a': _ref(a), 'vertex': _ref(vertex), 'b': _ref(b)},
                       [('angle', el_id, 'angle')])

    def right_mark(self, el_id, a, vertex, b):
        return self.op('mark.right_angle', {'a': _ref(a), 'vertex': _ref(vertex), 'b': _ref(b)},
                       [('mark', el_id, 'mark')])

    def equal_segments(self, el_id, *segments, count=1):
        return self.op('mark.equal_segments', {'segments': _refs(*segments), 'count': _num(count)},
                       [('mark', el_id, 'mark')])

    def equal_angles(self, el_id, *angles, count=1):
        return self.op('mark.equal_angles', {'angles': _refs(*angles), 'count': _num(count)},
                       [('mark', el_id, 'mark')])

    def parallel(self, el_id, *lines, count=1):
        return self.op('mark.parallel', {'lines': _refs(*lines), 'count': _num(count)}, [('mark', el_id, 'mark')])

    def text(self, el_id, template, anchor, *refs):
        return self.op('text.free', {'text': {'kind': 'template', 'value': template}, 'anchor': _ref(anchor),
                                     'refs': _refs(*refs)}, [('text', el_id, 'text')])

    def function(self, el_id, ast, lo=None, hi=None):
        args = {'expr': {'kind': 'expr', 'ast': ast}, 'refs': _refs()}
        if lo is not None:
            args['min'] = _num(lo)
        if hi is not None:
            args['max'] = _num(hi)
        return self.op('function.expr', args, [('function', el_id, 'function')])

    def conic(self, el_id, name, **slots):
        return self.op(name, {k: _ref(v) for k, v in slots.items()}, [('conic', el_id, 'conic')])

    def look(self, el_id, **entry):
        self.doc['appearance'].setdefault(el_id, {}).update(entry)
        return self

    def overrides(self, el_id, **keys):
        self.doc['appearance'].setdefault(el_id, {}).setdefault('overrides', {}).update(keys)
        return self

    def label(self, el_id, mode='name'):
        return self.look(el_id, label={'mode': mode})


def _triangle(doc_id, c=(1.5, 3.5)):
    return _Doc(doc_id).free('A', 0, 0).free('B', 5, 0).free('C', *c)


def _zoo(doc_id):
    """One element of each drawn type and the three marks."""
    d = _Doc(doc_id).free('A', 0, 0).free('B', 4, 0).free('C', 1, 3).free('D', 5, 3)
    d.segment('s', 'A', 'B').segment('u', 'B', 'C').line('l', 'C', 'D').ray('r', 'A', 'D').vector('v', 'C', 'A')
    d.circle('c', 'D', 'B').polygon('T', 'A', 'B', 'C').arc('k', 'D', 'B', 'C').sector('q', 'A', 'B', 'C')
    d.polyline('w', 'A', 'C', 'D').angle('alpha', 'B', 'A', 'C').angle('beta', 'C', 'B', 'A')
    d.right_mark('ra', 'D', 'B', 'A').equal_segments('mk', 's', 'u', count=2)
    d.equal_angles('ma', 'alpha', 'beta', count=2)
    d.op('number.free', {}, [('number', 'n', 'number')])
    d.doc['inputs']['n'] = {'kind': 'number', 'value': 2.5}
    d.text('t', 'Zoo', 'D')
    # The bridge orders ready operations by ID, so this addition must sort last too.
    d.op('sector.segment', {'arc': _ref('k')}, [('segment', 'sg', 'circlesegment')], op_id='op_z_sg')
    return d


def _builtin_style():
    from ..style.config import BUILTIN_STYLE_PATH
    return json.loads(Path(BUILTIN_STYLE_PATH).read_text(encoding='utf-8'))


# ── scenes: (name, document, style, timeline, t) ─────────────────────────

def _ticks():
    out = []
    for count in (1, 2, 3):
        d = _triangle(f'ticks_{count}').segment('a', 'B', 'C').segment('b', 'C', 'A')
        d.equal_segments('m', 'a', 'b', count=count)
        out.append((f'ticks_{count}', d, None))
    d = _triangle('ticks_wave').segment('a', 'B', 'C').segment('b', 'C', 'A')
    d.equal_segments('m', 'a', 'b', count=3).overrides('m', tick_style='wave')
    out.append(('ticks_wave', d, None))
    d = _triangle('ticks_wave_radius').segment('a', 'B', 'C').segment('b', 'C', 'A')
    d.equal_segments('m', 'a', 'b', count=2).overrides('m', tick_style='wave', tick_radius_px=1.5)
    out.append(('ticks_wave_radius', d, None))
    d = _triangle('ticks_mark_sizes').segment('a', 'B', 'C').segment('b', 'C', 'A')
    d.equal_segments('m', 'a', 'b', count=2).overrides('m', tick_length_px=14, tick_width_px=2.5, tick_shift_px=4)
    d.overrides('b', tick_length_px=6)
    out.append(('ticks_mark_sizes', d, None))
    d = _triangle('ticks_override').segment('a', 'B', 'C').vector('v', 'A', 'B')
    d.overrides('a', tick_count=2).overrides('v', tick_count=1)
    out.append(('ticks_override', d, None))
    for count in (0, 2, 3):
        d = _triangle(f'ticks_mark_paint_{count}').segment('a', 'B', 'C').segment('b', 'C', 'A')
        d.equal_segments('m', 'a', 'b').overrides('m', stroke='#9933cc', tick_count=count, tick_length_px=14)
        d.overrides('a', stroke='#112233', tick_length_px=6)
        out.append((f'ticks_mark_paint_{count}', d, None))
    return out


def _angles():
    out = []
    for count in (2, 3):
        d = _triangle(f'arcs_{count}').angle('alpha', 'B', 'A', 'C').angle('beta', 'C', 'B', 'A')
        d.equal_angles('m', 'alpha', 'beta', count=count)
        out.append((f'arcs_{count}', d, None))
    # 1.11.0rc8: the radius of the arcs of a mark reaches its angles; an angle's own wins
    d = _triangle('arcs_mark_sizes').angle('alpha', 'B', 'A', 'C').angle('beta', 'C', 'B', 'A')
    d.equal_angles('m', 'alpha', 'beta', count=2).overrides('m', arc_size_px=24, arc_shift_px=3)
    d.overrides('beta', arc_size_px=12)
    out.append(('arcs_mark_sizes', d, None))
    for count in (0, 2, 3):
        d = _triangle(f'arcs_mark_paint_{count}').angle('alpha', 'B', 'A', 'C').angle('beta', 'C', 'B', 'A')
        d.equal_angles('m', 'alpha', 'beta').overrides('m', stroke='#9933cc', tick_count=count, arc_size_px=24)
        d.overrides('alpha', stroke='#112233', fill='#ffcc00', fill_opacity=0.4, arc_size_px=12)
        out.append((f'arcs_mark_paint_{count}', d, None))
    auto = {'overlay': {'angle_radius': {'enabled': True}}}
    d = _triangle('auto_radius').angle('alpha', 'B', 'A', 'C').angle('beta', 'C', 'B', 'A')
    out.append(('auto_radius', d, auto))
    d = _triangle('auto_radius_narrow', c=(5.5, 0.6)).angle('alpha', 'B', 'A', 'C').angle('gamma', 'A', 'C', 'B')
    d.overrides('gamma', auto_radius=False)
    out.append(('auto_radius_narrow', d, auto))
    d = _triangle('right_angle', c=(0, 3)).right_mark('ra', 'B', 'A', 'C').angle('beta', 'C', 'B', 'A')
    out.append(('right_angle', d, None))
    d = _triangle('right_angle_auto', c=(0, 3)).right_mark('ra', 'B', 'A', 'C')
    out.append(('right_angle_auto', d, {'overlay': {'angle_radius': {'enabled': True, 'apply_to_right': True}}}))
    d = _triangle('right_angle_by_size', c=(0, 3)).angle('alpha', 'B', 'A', 'C')
    d.overrides('alpha', right_angle_joint='miter', right_angle_size_px=12)
    out.append(('right_angle_by_size', d, None))
    d = _triangle('right_angle_arcs', c=(0, 3)).right_mark('ra', 'B', 'A', 'C')
    d.overrides('ra', right_angle_marker=False, tick_count=2, arc_shift_px=3)
    out.append(('right_angle_arcs', d, None))
    d = _triangle('reflex').angle('alpha', 'B', 'A', 'C').angle('beta', 'C', 'B', 'A')
    d.overrides('alpha', angle_range='reflex', arc_size_px=10)
    out.append(('reflex', d, None))
    d = _triangle('wedge').polygon('T', 'A', 'B', 'C').angle('alpha', 'B', 'A', 'C').angle('beta', 'C', 'B', 'A')
    d.overrides('T', fill='#4a90d9', fill_opacity=0.35).overrides('beta', fill='#d05456', fill_opacity=0.5)
    out.append(('wedge', d, None))
    return out


def _points():
    from ..style.enums import POINT_SHAPES
    d = _Doc('point_shapes')
    for i, shape in enumerate(POINT_SHAPES):
        d.free(f'P{i}', i % 3 * 2, i // 3 * 1.5).overrides(f'P{i}', point_shape=shape, size_px=8 + i)
    d.overrides('P1', stroke='#d05456', stroke_width_px=2, fill_opacity=0)
    out = [('point_shapes', d, None)]
    d = _triangle('points_only_labels')
    out.append(('points_only_labels', d, {'rendering': {'points_display': 'only_labels'}}))
    d = _triangle('arrows').vector('v', 'A', 'B').vector('w', 'C', 'A')
    d.overrides('w', arrow_length_px=16, arrow_width_px=10, stroke_width_px=2.5)
    out.append(('arrows', d, None))
    return out


def _dashes():
    out = []
    d = _triangle('caps').segment('a', 'A', 'B').segment('b', 'B', 'C').segment('c', 'C', 'A')
    d.overrides('a', stroke_linecap='round', stroke_width_px=4).overrides('b', stroke_linecap='square',
                                                                           stroke_width_px=4)
    out.append(('caps', d, None))
    d = _triangle('caps_rendering').segment('a', 'A', 'B').ray('r', 'A', 'C')
    out.append(('caps_rendering', d, {'rendering': {'line_cap': 'round'}}))
    d = _triangle('dash_fit').segment('a', 'A', 'B').circle('c', 'A', 'C').arc('k', 'A', 'B', 'C')
    d.line('l', 'B', 'C').ray('r', 'C', 'A').vector('v', 'B', 'C')
    for el_id in ('a', 'c', 'k', 'l', 'r', 'v'):
        d.overrides(el_id, stroke_dash_ratio=0.6)
    d.overrides('k', stroke_dash_period_px=7)
    out.append(('dash_fit', d, None))
    d = _triangle('dash_round_caps').segment('a', 'A', 'B').line('l', 'B', 'C')
    d.overrides('a', stroke_dash_ratio=0.5, stroke_linecap='round', stroke_width_px=3)
    d.overrides('l', stroke_dash_ratio=0.5, stroke_linecap='square', stroke_width_px=2)
    out.append(('dash_round_caps', d, None))
    d = _triangle('dash_period_rendering').segment('a', 'A', 'B').polyline('w', 'A', 'C', 'B', 'A')
    d.overrides('a', stroke_dash_ratio=0.5).overrides('w', stroke_dash_ratio=0.3)
    out.append(('dash_period_rendering', d, {'rendering': {'dash_period_px': 16}}))
    return out


def _labels():
    out = []
    d = _zoo('label_anchors')
    for el_id in ('s', 'l', 'r', 'v', 'c', 'T', 'k', 'q', 'alpha', 'ra'):
        d.label(el_id)
    out.append(('label_anchors', d, None))
    out.append(('label_anchors_bc', copy.deepcopy(d).look('A'), {'rendering': {'label_anchor': 'BC'}}))
    d = _triangle('label_anchor_overrides').segment('a', 'A', 'B').angle('alpha', 'B', 'A', 'C')
    d.label('a').label('alpha').overrides('a', label_anchor='TR', label_color='#d05456', font_size_px=18)
    d.overrides('alpha', label_anchor='MC', label_radial_offset_px=6).overrides('C', label_anchor='ML')
    out.append(('label_anchor_overrides', d, None))
    d = _triangle('label_offsets').look('A', label={'mode': 'name', 'offsetWorld': [0.3, -0.2]})
    out.append(('label_offsets', d, None))
    # the underscore: one character, a group, nothing to index
    d = _triangle('label_names').segment('a', 'A', 'B').segment('b', 'B', 'C').angle('alpha', 'B', 'A', 'C')
    for el_id, name in (('A', 'A_1'), ('B', 'B_{12}'), ('C', 'angle_C'), ('a', 'a_'), ('b', 'b__2'),
                        ('alpha', '\\alpha_1')):
        d.doc['elements'][el_id]['displayName'] = name
    d.label('a').label('b', 'name_value').label('alpha', 'name_value')
    out.append(('label_names', d, None))
    # the halo: of the style, of an element, on a dark background
    d = _triangle('label_halo').segment('a', 'A', 'B').angle('alpha', 'B', 'A', 'C').text('t', 'x', 'C')
    d.label('a').label('alpha', 'value')
    d.overrides('a', label_halo_px=4, label_halo_color='#ffee00', label_halo_opacity=0.5)
    out.append(('label_halo', d, {'rendering': {'label_halo_px': 3}}))
    out.append(('label_halo_dark', copy.deepcopy(d),
                {'presets': {'color': {'background': '#1e1e1e', 'strong': '#f0f0f0'}},
                 'rendering': {'label_halo_px': 2, 'label_halo_opacity': 0.8}}))
    return out


def _values():
    out = []
    d = _triangle('value_format').segment('a', 'A', 'B').segment('b', 'B', 'C').angle('alpha', 'B', 'A', 'C')
    d.label('a', 'value').label('b', 'name_value').label('alpha', 'value')
    d.overrides('b', label_value_precision=3, label_value_strip_zeros=False, label_value_separator=': ')
    d.overrides('alpha', label_value_precision=0)
    out.append(('value_format', d, None))
    d = _triangle('value_radian').angle('alpha', 'B', 'A', 'C').angle('beta', 'C', 'B', 'A')
    d.label('alpha', 'value').label('beta', 'name_value').overrides('alpha', label_angle_unit='radian',
                                                                    label_value_precision=2)
    out.append(('value_radian', d, None))
    d = _triangle('value_measures').polygon('T', 'A', 'B', 'C').circle('c', 'A', 'B')
    d.label('T', 'name_value').label('c', 'value')
    out.append(('value_measures', d, {'rendering': {'label_value_precision': 2}}))
    return out


def _layers():
    out = [('z_order', _zoo('z_order'), None)]
    d = _triangle('z_overrides').polygon('T', 'A', 'B', 'C').segment('a', 'A', 'B').circle('c', 'C', 'A')
    d.overrides('T', z_index=6, fill='#4a90d9', fill_opacity=0.5).overrides('c', z_index_fill=7)
    out.append(('z_overrides', d, None))
    return out


def _texts():
    d = _triangle('text_free').text('t', 'Треугольник ABC', 'C').text('u', 'x', 'A')
    d.overrides('u', label_color='#d05456', font_size_px=20)
    return [('text_free', d, None)]


def _base():
    out = [('zoo_no_style', _zoo('zoo_no_style'), None),
           ('zoo_builtin', _zoo('zoo_builtin'), _builtin_style())]
    d = _zoo('zoo_book').label('s').label('alpha', 'value')
    out.append(('zoo_book', d, json.loads((Path(__file__).resolve().parents[1] / 'style' / 'presets'
                                           / 'book_blue.json').read_text(encoding='utf-8'))))
    d = _triangle('roles').segment('a', 'A', 'B').segment('b', 'B', 'C').circle('c', 'A', 'B')
    d.look('a', role='given').look('b', role='aux').look('c', role='sought').look('C', role='aux')
    out.append(('roles', d, None))
    d = _triangle('hatch').polygon('T', 'A', 'B', 'C').circle('c', 'C', 'A').sector('q', 'A', 'B', 'C')
    d.overrides('T', fill_pattern='hatch', hatch_angle_deg=30).overrides('c', fill_pattern='crosshatch',
                                                                         hatch_color='#d05456')
    d.overrides('q', fill_pattern='dots', hatch_spacing_px=4, fill='#eeeeee')
    out.append(('hatch', d, None))
    d = _triangle('dark').polygon('T', 'A', 'B', 'C').angle('alpha', 'B', 'A', 'C')
    out.append(('dark', d, {'presets': {'color': {'background': '#1e1e1e', 'strong': '#f0f0f0'}}}))
    return out


def _timeline():
    d = _triangle('style_track').segment('a', 'A', 'B').circle('c', 'A', 'B')
    timeline = {'version': 2, 'keyframes': [
        {'t': 0, 'styles': {'a': {'stroke': '#000000', 'stroke_width_px': 1}}},
        {'t': 1, 'styles': {'a': {'stroke': '#ff0000', 'stroke_width_px': 3}}, 'easing': 'linear'},
        {'t': 2, 'values': {'C': [2, 4]}, 'easing': 'linear'},
    ]}
    out = [(f'style_track_{t}', d, None, timeline, t) for t in (0, 0.5, 1, 1.5)]
    # effects: T enters in [0.2, 0.8] (its fill a track), a leaves in [1, 1.4] (its cap a discrete track)
    d = _triangle('effects').segment('a', 'A', 'B').polygon('T', 'A', 'B', 'C')
    d.overrides('a', stroke_width_px=4).overrides('T', fill='#4a90d9', fill_opacity=0.35)
    timeline = {'version': 2, 'keyframes': [
        {'t': 0, 'visible': {'T': False}, 'styles': {'a': {'stroke_linecap': 'butt'}}},
        {'t': 1, 'visible': {'T': True}, 'enter': {'T': {'effect': 'fade', 'duration': 0.6, 'at': 0.2}},
         'styles': {'T': {'fill': '#d05456'}, 'a': {'stroke_linecap': 'round'}}},
        {'t': 2, 'visible': {'a': False}, 'exit': {'a': 'fade'}},
    ]}
    out += [(f'effects_{t}', d, None, timeline, t) for t in (0.1, 0.5, 1.2, 2)]
    d = _triangle('mark_paint_time').segment('a', 'A', 'B').segment('b', 'B', 'C')
    d.angle('alpha', 'B', 'A', 'C').angle('beta', 'C', 'B', 'A')
    d.equal_segments('m', 'a', 'b').equal_angles('n', 'alpha', 'beta')
    d.overrides('m', stroke='#9933cc', tick_count=2).overrides('n', stroke='#9933cc', tick_count=3)
    timeline = {'version': 2, 'keyframes': [
        {'t': 0, 'visible': {'m': False, 'n': False}},
        {'t': 1, 'visible': {'m': True, 'n': True}},
        {'t': 2, 'visible': {'m': False, 'n': False}},
        {'t': 3, 'visible': {'m': True, 'n': True}},
    ]}
    out += [(f'mark_paint_time_{t}', d, None, timeline, t) for t in (0, 1, 2, 3)]
    return out


_X = {'var': 'x'}


def _curves():
    """Registry 1.6: graphs (open runs, no label) and conics (an ellipse
    filled below its stroke, branches open, labels on the curve)."""
    out = []
    sine = {'fn': 'sin', 'args': [_X]}
    hyper = {'op': '/', 'args': [{'num': 1}, _X]}
    d = _Doc('curves_functions', bounds=(-4, -3, 4, 3)).function('f', sine).function('g', hyper, lo=-3, hi=3)
    d.overrides('g', stroke='#1f77b4', stroke_dash_ratio=0.5, stroke_width_px=2).label('f')
    out.append(('functions', d, None))
    d = _Doc('curves_conics', bounds=(-8, -6, 8, 8)).free('F1', -4, 0).free('F2', 4, 0).free('P', 0, 3)
    d.conic('e', 'conic.ellipse_foci_point', f1='F1', f2='F2', through='P')
    d.free('G1', -2, 5).free('G2', 2, 5).free('Q', 1, 5)
    d.conic('h', 'conic.hyperbola_foci_point', f1='G1', f2='G2', through='Q')
    d.free('F', 0, -3).free('C', -1, -5).free('D', 1, -5).line('dl', 'C', 'D')
    d.conic('p', 'conic.parabola_focus_directrix', focus='F', directrix='dl')
    for el_id in ('e', 'h', 'p'):
        d.label(el_id)
    d.overrides('e', fill='#ffcc00', fill_opacity=0.4, stroke_dash_ratio=0.6)
    d.overrides('h', stroke_dash_ratio=0.5, stroke='#d62728').overrides('p', z_index=7, stroke_width_px=3)
    out.append(('conics', d, None))
    d = _Doc('curves_circle', bounds=(-4, -4, 4, 4)).free('O', 0, 0).free('A', 2, 0).free('B', 0, 2)
    d.conic('k', 'conic.ellipse_foci_point', f1='O', f2='O', through='A').circle('c', 'O', 'B')
    d.label('k').overrides('k', z_index_fill=0.5, fill='#2ca02c', fill_opacity=0.3)
    out.append(('circle_and_conic_circle', d, None))
    return out


def _angle_fit():
    """1.13.0: ``rendering.angle_marker_fit`` — the marker of an angle at most
    ``k`` (0.6) of what each side has (graph support; a segment or a polygon
    side on the vertex counts with how far it reaches along the side, also
    past the defining point), hidden below ``hide_below_px``;
    the label stays at the fitted radius. ``ptUnit`` 100 at bounds ``(-1, -1, 7, 5)``,
    200 at ``(-0.5, -0.5, 3.5, 2.5)``."""
    fit = {'rendering': {'angle_marker_fit': True}}

    def near(doc_id, c=(0.15, 0.15), bounds=(-1, -1, 7, 5)):
        return _Doc(doc_id, bounds=bounds).free('A', 0, 0).free('B', 3, 0).free('C', *c)

    out = []
    d = near('fit_clamped').angle('alpha', 'B', 'A', 'C').label('alpha')
    out.append(('fit_clamped', d, fit))
    d = near('fit_disabled').angle('alpha', 'B', 'A', 'C').label('alpha')
    out.append(('fit_disabled', d, {'rendering': {'angle_marker_fit': False}}))
    d = near('fit_arcs', c=(0.25, 0.25)).angle('alpha', 'B', 'A', 'C').label('alpha')
    d.overrides('alpha', tick_count=3, arc_shift_px=4)
    out.append(('fit_arcs', d, fit))
    d = near('fit_hidden', c=(0.03, 0.03)).angle('alpha', 'B', 'A', 'C').label('alpha')
    out.append(('fit_hidden', d, fit))
    for scale, bounds in ((1, (-1, -1, 7, 5)), (2, (-0.5, -0.5, 3.5, 2.5))):
        d = near(f'fit_scale_{scale}', bounds=bounds).angle('alpha', 'B', 'A', 'C').label('alpha')
        out.append((f'fit_scale_{scale}', d, fit))
    d = near('fit_square', c=(0, 0.15)).right_mark('ra', 'B', 'A', 'C')
    out.append(('fit_square', d, fit))
    d = near('fit_square_hidden', c=(0, 0.04)).right_mark('ra', 'B', 'A', 'C')
    out.append(('fit_square_hidden', d, fit))
    d = near('fit_line').line('l', 'A', 'C').angle('alpha', 'B', 'A', 'C').label('alpha')
    out.append(('fit_line', d, fit))
    d = near('fit_ray').ray('r', 'A', 'C').angle('alpha', 'B', 'A', 'C').label('alpha')
    out.append(('fit_ray', d, fit))
    d = near('fit_segment').segment('s', 'A', 'C').segment('t', 'A', 'B')
    d.angle('alpha', 'B', 'A', 'C').label('alpha')
    out.append(('fit_segment', d, fit))
    # a segment (a polygon side) from the vertex past the defining point: its length
    d = near('fit_segment_past', c=(0.1, 0.1)).free('D', 0.18, 0.18).segment('s', 'A', 'D')
    d.angle('alpha', 'B', 'A', 'C').label('alpha')
    out.append(('fit_segment_past', d, fit))
    d = near('fit_polygon_side_past', c=(0.1, 0.1)).free('D', 0.18, 0.18).polygon('T', 'A', 'B', 'D')
    d.angle('alpha', 'B', 'A', 'C').label('alpha')
    out.append(('fit_polygon_side_past', d, fit))
    # the vertex put on a segment: the end of the segment along the side
    d = _Doc('fit_segment_through_vertex').free('X', -0.085, -0.085).free('D', 0.17, 0.17).segment('s', 'X', 'D')
    d.op('point.on_path', {'path': _ref('s')}, [('point', 'A', 'point')])
    d.doc['inputs']['A'] = {'kind': 'pathParameter', 'value': 1 / 3}
    d.free('B', 3, 0).free('C', 0.1, 0.1).angle('alpha', 'B', 'A', 'C').label('alpha')
    out.append(('fit_segment_through_vertex', d, fit))
    d = near('fit_between_lines').line('l', 'A', 'B').line('m', 'A', 'C')
    d.op('angle.between_lines', {'first': _ref('l'), 'second': _ref('m')}, [('angle', 'alpha', 'angle')])
    out.append(('fit_between_lines', d.label('alpha'), fit))
    d = near('fit_unclamped', c=(1.5, 2.5)).angle('alpha', 'B', 'A', 'C').label('alpha')
    out.append(('fit_unclamped', d, fit))
    d = near('fit_fraction', c=(0.15, 0.15)).angle('alpha', 'B', 'A', 'C').label('alpha')
    out.append(('fit_fraction', d, {'rendering': {'angle_marker_fit': {'enabled': True, 'side_fraction': 0.65}}}))
    d = near('fit_hide_below', c=(0.05, 0.05)).angle('alpha', 'B', 'A', 'C').label('alpha')
    out.append(('fit_hide_below', d, {'rendering': {'angle_marker_fit': {'enabled': True, 'hide_below_px': 5}}}))
    return out


def _marks():
    """1.13.0: kinds of marks (``animageo/mark_shapes.py``) — the arcs of an
    angle as waves (``A`` 1 px, ``λ`` 6 px, ``16`` samples a period, two waves
    and more ``arc_shift_px + 2A`` apart) or fitted 2/2 px dashes, ticks
    across them, heads on the outer arc (a decorated right angle is arcs
    unless ``right_angle_marker`` is ``true``), the overhang of the
    decoration in ``angle_marker_fit``; hatched angles; hollow points; heads
    of a segment; chevrons of parallel lines."""
    def tri(doc_id, c=(1.5, 3.5)):
        return _triangle(doc_id, c).angle('alpha', 'B', 'A', 'C').angle('beta', 'C', 'B', 'A')

    out = []
    d = tri('arc_wave_1').overrides('alpha', arc_style='wave')
    out.append(('arc_wave_1', d, None))
    d = tri('arc_wave_3arcs').overrides('alpha', arc_style='wave', tick_count=3, arc_size_px=24)
    out.append(('arc_wave_3arcs', d.label('alpha'), None))
    d = tri('arc_dashed_1').overrides('alpha', arc_style='dashed')
    out.append(('arc_dashed_1', d, None))
    d = tri('arc_dashed_2arcs').overrides('alpha', arc_style='dashed', tick_count=2, arc_size_px=24)
    out.append(('arc_dashed_2arcs', d, None))
    d = tri('arc_dashed_pattern').overrides('alpha', arc_style='dashed', stroke_dash_pattern_px=[3, 1.5])
    out.append(('arc_dashed_pattern', d, None))
    d = tri('arc_dashed_aux_role').look('alpha', role='aux')     # the dash of a role is no arc style
    out.append(('arc_dashed_aux_role', d, None))
    for k in (1, 2, 3):
        d = tri(f'arc_ticks_{k}').overrides('alpha', arc_tick_count=k)
        out.append((f'arc_ticks_{k}', d, None))
    d = tri('arc_ticks_2arcs').overrides('alpha', tick_count=2, arc_tick_count=2, tick_length_px=6)
    out.append(('arc_ticks_2arcs', d.label('alpha'), None))
    d = _triangle('arc_ticks_narrow', c=(5.5, 0.6)).angle('alpha', 'B', 'A', 'C')
    d.overrides('alpha', arc_tick_count=3, arc_size_px=30, tick_shift_px=4)
    out.append(('arc_ticks_narrow', d, None))
    for head in ('end', 'start'):
        d = tri(f'arc_arrow_{head}').overrides('alpha', arrow_head=head, arc_size_px=24)
        out.append((f'arc_arrow_{head}', d, None))
    d = tri('arc_arrow_reflex').overrides('alpha', arrow_head='end', angle_range='reflex', arc_size_px=12)
    out.append(('arc_arrow_reflex', d, None))
    d = tri('arc_arrow_short').overrides('beta', arrow_head='both', arc_size_px=12)
    out.append(('arc_arrow_short', d, None))
    d = tri('arc_arrow_wave').overrides('alpha', arrow_head='end', arc_style='wave', tick_count=2,
                                         arc_size_px=24)
    out.append(('arc_arrow_wave', d, None))
    d = _triangle('arc_auto_90_to_arcs', c=(0, 3)).angle('alpha', 'B', 'A', 'C').overrides('alpha', arc_tick_count=1)
    out.append(('arc_auto_90_to_arcs', d, None))
    d = _triangle('arc_square_true', c=(0, 3)).angle('alpha', 'B', 'A', 'C')
    d.overrides('alpha', arc_tick_count=1, arc_style='wave', right_angle_marker=True)
    out.append(('arc_square_true', d, None))
    d = tri('angle_hatch_sector').overrides('alpha', fill_pattern='hatch', arc_size_px=30)
    out.append(('angle_hatch_sector', d, None))
    d = _triangle('angle_hatch_square', c=(0, 3)).right_mark('ra', 'B', 'A', 'C')
    d.overrides('ra', fill_pattern='crosshatch', right_angle_size_px=30, hatch_spacing_px=4)
    out.append(('angle_hatch_square', d, None))
    d = tri('angle_hatch_bg_fill').overrides('alpha', fill='#ffffff', fill_pattern='dots', hatch_color='#d05456',
                                             arc_size_px=30)
    out.append(('angle_hatch_bg_fill', d, None))
    d = tri('equal_angles_wave_ticks').equal_angles('m', 'alpha', 'beta', count=2)
    d.overrides('m', arc_style='wave', arc_tick_count=1, tick_length_px=7)
    out.append(('equal_angles_wave_ticks', d, None))
    d = tri('equal_angles_own_wins').equal_angles('m', 'alpha', 'beta', count=2)
    d.overrides('m', arc_style='wave', arc_tick_count=2).overrides('alpha', arc_style='dashed', arc_tick_count=1)
    out.append(('equal_angles_own_wins', d, None))
    d = tri('equal_angles_stroke').equal_angles('m', 'alpha', 'beta')
    d.overrides('m', stroke='#9933cc', arc_tick_count=2).overrides('alpha', arrow_head='end', stroke='#112233')
    out.append(('equal_angles_stroke', d, None))
    d = _triangle('right_mark_arcs_wave', c=(0, 3)).right_mark('ra', 'B', 'A', 'C')
    d.overrides('ra', right_angle_marker=False, arc_style='wave', tick_count=2)
    out.append(('right_mark_arcs_wave', d, None))
    fit = {'rendering': {'angle_marker_fit': True}}
    d = _Doc('fit_overhang').free('A', 0, 0).free('B', 3, 0).free('C', 0.2, 0.2).angle('alpha', 'B', 'A', 'C')
    d.overrides('alpha', arc_style='wave', arc_tick_count=1, tick_count=2).label('alpha')
    out.append(('fit_overhang', d, fit))
    from ..style.enums import POINT_SHAPES
    d = _Doc('point_hollow_shapes')
    for i, shape in enumerate(POINT_SHAPES[:7]):
        d.free(f'P{i}', i % 3 * 2, i // 3 * 1.5).overrides(f'P{i}', point_shape=shape, size_px=8 + 2 * i,
                                                          point_fill='hollow')
    d.free('Q', 5, 0).free('R', 5, 3).line('l', 'Q', 'R').free('S', 5, 1.5).overrides('S', point_fill='hollow')
    out.append(('point_hollow_shapes', d, None))
    d = _triangle('point_hollow_role_sought').look('C', role='sought').overrides('C', point_fill='hollow')
    out.append(('point_hollow_role_sought', d, None))
    d = _triangle('point_hollow_cross').overrides('A', point_shape='cross', point_fill='hollow', stroke_width_px=1.5)
    d.overrides('B', point_shape='plus', point_fill='hollow', stroke_width_px=1.5)
    out.append(('point_hollow_cross', d, None))
    for head in ('end', 'start', 'both'):
        d = _triangle(f'segment_arrow_{head}').segment('s', 'A', 'B').segment('t', 'B', 'C')
        d.overrides('s', arrow_head=head).overrides('t', arrow_head=head, arrow_length_px=16, arrow_width_px=9)
        out.append((f'segment_arrow_{head}', d, None))
    d = _triangle('segment_arrow_dashed').segment('s', 'A', 'B').overrides('s', arrow_head='end',
                                                                          stroke_dash_ratio=0.5)
    out.append(('segment_arrow_dashed', d, None))
    d = _triangle('parallel_segment_1').segment('s', 'A', 'B').overrides('s', parallel_count=1)
    out.append(('parallel_segment_1', d, None))
    d = _triangle('parallel_line_2').line('l', 'A', 'C').overrides('l', parallel_count=2)
    out.append(('parallel_line_2', d, None))
    d = _triangle('parallel_ray').ray('r', 'C', 'B').vector('v', 'A', 'C')
    d.overrides('r', parallel_count=3).overrides('v', parallel_count=1, parallel_size_px=12)
    out.append(('parallel_ray', d, None))
    d = _triangle('parallel_backward').segment('s', 'A', 'B').overrides('s', parallel_count=2,
                                                                       parallel_direction='backward')
    out.append(('parallel_backward', d, None))
    d = _triangle('parallel_with_ticks').segment('s', 'A', 'B').segment('t', 'B', 'C')
    d.equal_segments('m', 's', 't', count=2).overrides('s', parallel_count=2).overrides('t', parallel_count=1)
    out.append(('parallel_with_ticks', d, None))
    d = _triangle('degenerate').free('D', 0, 0).free('E', 2, 0).segment('z', 'A', 'D')
    d.overrides('z', parallel_count=2, arrow_head='both').angle('flat', 'B', 'A', 'E')
    d.overrides('flat', arc_style='wave', arc_tick_count=2, arrow_head='end')
    d.angle('alpha', 'B', 'A', 'C').overrides('alpha', tick_count=0, arc_style='wave', arc_tick_count=2)
    out.append(('degenerate', d, None))
    # registry 1.8: mark.parallel — chevrons on its targets, the second of them
    # (DC runs against AB) turned backward; a second decoration channel
    def trapezoid(doc_id):
        d = _Doc(doc_id).free('A', 0, 0).free('B', 4, 0).free('C', 3, 2.5).free('D', 1, 2.5)
        return d.segment('s', 'A', 'B').segment('t', 'D', 'C').segment('u', 'C', 'D')
    d = trapezoid('mark_parallel_pair').parallel('p', 's', 'u', count=2)
    out.append(('mark_parallel_pair', d, None))
    d = trapezoid('mark_parallel_turned').parallel('p', 's', 'u', 't')
    d.overrides('p', stroke='#2e7d32', parallel_direction='backward', parallel_size_px=10, parallel_shift_px=4)
    out.append(('mark_parallel_turned', d, None))
    d = trapezoid('mark_parallel_own_wins').parallel('p', 's', 'u', count=2)
    d.overrides('p', parallel_count=3).overrides('u', parallel_count=1, parallel_direction='forward')
    out.append(('mark_parallel_own_wins', d, None))
    d = trapezoid('mark_parallel_lines').line('l', 'A', 'D').vector('v', 'B', 'C').ray('r', 'C', 'D')
    d.parallel('p', 's', 'r', count=3).parallel('q', 'l', 'v').overrides('q', parallel_count=0)
    out.append(('mark_parallel_lines', d, None))
    d = trapezoid('mark_parallel_hidden').parallel('p', 's', 'u').look('p', visible=False)
    out.append(('mark_parallel_hidden', d, None))
    d = trapezoid('mark_parallel_side').op('polygon.by_points', {'vertices': _refs('A', 'B', 'C', 'D')},
                                           [('polygon', 'T', 'polygon'), ('side.1', 'T1', 'segment'),
                                            ('side.3', 'T3', 'segment')])
    d.parallel('p', 'T1', 'T3', count=2)
    out.append(('mark_parallel_side', d, None))
    d = trapezoid('mark_double_channel').equal_segments('m', 's', 'u', count=2).parallel('p', 's', 'u')
    d.overrides('m', stroke='#9933cc').overrides('p', stroke='#2e7d32', parallel_count=2)
    out.append(('mark_double_channel', d, None))
    d = trapezoid('mark_double_channel_two_parallel').equal_segments('m', 's', 't').parallel('p', 's', 't')
    d.parallel('q', 't', 'u').overrides('q', stroke='#d05456', parallel_count=3)
    out.append(('mark_double_channel_two_parallel', d, None))
    # in time: C runs past D, so u turns; the mark is hidden in [0, 1)
    d = trapezoid('mark_parallel_time').parallel('p', 's', 'u').overrides('p', stroke='#2e7d32')
    timeline = {'version': 2, 'keyframes': [
        {'t': 0, 'visible': {'p': False}},
        {'t': 1, 'visible': {'p': True}},
        {'t': 2, 'values': {'C': [-1, 2.5]}, 'easing': 'linear'},
    ]}
    out += [(f'mark_parallel_time_{t}', d, None, timeline, t) for t in (0, 1, 2)]
    # the floors of legibility (legibility of narrow marks): three waves of a narrow
    # angle grow to three periods of 4 px on the inner arc, 4 px apart (the
    # fit wins over the growth); a dashed arc with a tick or a head fitted to
    # three dashes; a plain one as it was; hollow points large enough for a hole
    d = _triangle('floor_wave_narrow', c=(4, 1.5)).angle('alpha', 'B', 'A', 'C')
    d.overrides('alpha', arc_style='wave', tick_count=3).label('alpha')
    out.append(('floor_wave_narrow', d, None))
    d = _Doc('floor_wave_fit').free('A', 0, 0).free('B', 0.5, 0).free('C', 0.4, 0.15)
    d.segment('s', 'A', 'B').segment('t', 'A', 'C').angle('alpha', 'B', 'A', 'C')
    d.overrides('alpha', arc_style='wave', tick_count=3)
    out.append(('floor_wave_fit', d, fit))
    d = _triangle('floor_dashed_tick', c=(4, 1.5)).angle('alpha', 'B', 'A', 'C')
    d.overrides('alpha', arc_style='dashed', arc_tick_count=1, arc_size_px=12)
    out.append(('floor_dashed_tick', d, None))
    d = tri('floor_dashed_arrow').overrides('alpha', arc_style='dashed', arrow_head='end', arc_size_px=8)
    d.overrides('beta', arc_style='dashed', arrow_head='both', arc_size_px=8)
    out.append(('floor_dashed_arrow', d, None))
    d = _triangle('floor_dashed_plain', c=(4, 1.5)).angle('alpha', 'B', 'A', 'C')
    d.overrides('alpha', arc_style='dashed', arc_size_px=12)
    out.append(('floor_dashed_plain', d, None))
    d = _Doc('floor_hollow_8')
    for i, shape in enumerate(('triangle_up', 'diamond', 'square', 'circle', 'triangle_down')):
        d.free(f'P{i}', i, 0).overrides(f'P{i}', point_shape=shape, size_px=8, point_fill='hollow')
    d.free('Q', 0, 1).overrides('Q', point_shape='triangle_up', size_px=8)            # solid: as given
    out.append(('floor_hollow_8', d, None))
    # the ceiling: the growth for the floors stops at 2 x the original inner
    # radius (17 px), the floors yield (a wave: the period down to 3 px, then
    # the periods down to 2; dashes: the period, then the dashes down to 2)
    for deg in (5, 3):
        c = (5, round(5 * math.tan(math.radians(deg)), 6))
        d = _triangle(f'floor_wave_capped_{deg}', c=c).angle('alpha', 'B', 'A', 'C')
        d.overrides('alpha', arc_style='wave', tick_count=3)
        out.append((f'floor_wave_capped_{deg}', d, None))
        d = _triangle(f'floor_dashed_capped_{deg}', c=c).angle('alpha', 'B', 'A', 'C')
        d.overrides('alpha', arc_style='dashed', arc_tick_count=1)
        out.append((f'floor_dashed_capped_{deg}', d, None))
    return out


def _regions():
    """Registry 1.9: regions of ``function.area_between``. The default paint
    (the accent fill at the opacity of a polygon, no stroke) next to a
    polygon; the appearance of the fill tool on both; hatch, crosshatch and
    dots over the rings; a dashed stroke fitted to each of three rings; the
    value label at the label anchor of a region of two lobes; an annulus of
    ``region.by_boundary`` with the fill tool and hatched
    (the classic ``Region`` of the bridge keeps its hole)."""
    parabola = {'op': '-', 'args': [{'num': 1}, {'op': '^', 'args': [_X, {'num': 2}]}]}
    upward = {'op': '-', 'args': [{'op': '^', 'args': [_X, {'num': 2}]}, {'num': 1}]}

    def area(d, el_id, first, a=None, b=None):
        args = {'first': _ref(first)}
        if a is not None:
            args.update(a=_num(a), b=_num(b))
        return d.op('function.area_between', args, [('region', el_id, 'region')])

    def base(doc_id, ast=parabola, a=None, b=None):
        d = _Doc(doc_id, bounds=(-3, -3, 3, 3)).function('f', ast)
        return area(d, 'S', 'f', a, b)

    fill_tool = {'visible': True, 'label': {'mode': 'none'},
                 'overrides': {'fill': '#1f77b4', 'stroke_opacity': 0, 'stroke_width_px': 0}}
    out = []
    d = base('regions_default').free('A', -2.5, -2.5).free('B', -1.5, -2.5).free('C', -2, -1.5)
    d.polygon('T', 'A', 'B', 'C')
    out.append(('region_default_and_polygon', d, None))
    d = base('regions_fill_tool').free('A', -2.5, -2.5).free('B', -1.5, -2.5).free('C', -2, -1.5)
    d.polygon('T', 'A', 'B', 'C').look('S', **copy.deepcopy(fill_tool)).look('T', **copy.deepcopy(fill_tool))
    out.append(('region_fill_tool', d, None))
    for pattern, keys in (('hatch', {'hatch_angle_deg': 30, 'hatch_spacing_px': 8}),
                          ('crosshatch', {'hatch_color': '#d62728', 'hatch_width_px': 1.5}),
                          ('dots', {'hatch_spacing_px': 10, 'hatch_opacity': 0.6})):
        d = base(f'regions_{pattern}', a=-2, b=2).overrides('S', fill_pattern=pattern, **keys)
        out.append((f'region_{pattern}', d, None))
    d = base('regions_dashed', a=-2, b=2)
    d.overrides('S', stroke='#2ca02c', stroke_opacity=1, stroke_width_px=2, stroke_dash_ratio=0.6,
                stroke_dash_period_px=12)
    out.append(('region_dashed_rings', d, None))
    d = base('regions_label', ast=upward, a=-1, b=2).label('S', 'value').overrides('S', z_index_fill=0.5)
    out.append(('region_value_label', d, None))

    def annulus(doc_id):
        """Registry 1.9: ``region.by_boundary`` — a disc with a round hole."""
        d = _Doc(doc_id, bounds=(-3, -3, 3, 3)).free('O', 0, 0).free('T', 2.5, 0).free('U', 1, 0)
        d.circle('big', 'O', 'T').circle('small', 'O', 'U').look('big', visible=False).look('small', visible=False)
        empty = {'kind': 'list', 'items': []}
        return d.op('region.by_boundary', {'curves': empty, 'from': empty, 'to': empty,
                                           'inside': _refs('big'), 'outside': _refs('small')},
                    [('region', 'S', 'region')])

    out.append(('region_annulus_fill_tool', annulus('regions_annulus_fill_tool').look('S', **copy.deepcopy(fill_tool)),
                None))
    out.append(('region_annulus_hatch', annulus('regions_annulus_hatch').overrides('S', fill_pattern='hatch'), None))
    return out


def _fill_order_scenes():
    """Portable domains, explicit layers and stateless frame ordering."""
    def nested():
        d = _Doc('nested_circle_and_polygon', bounds=(-4, -4, 4, 4))
        d.free('A', -.5, -.5).free('B', .5, -.5).free('C', 0, .5).free('O', 0, 0).free('R', 3, 0)
        d.polygon('inner', 'A', 'B', 'C')
        d.op('circle.center_point', {'center': _ref('O'), 'through': _ref('R')},
             [('circle', 'outer', 'circle')], op_id='zz_outer')
        d.overrides('inner', fill='#ff0000', fill_opacity=1).overrides('outer', fill='#0000ff', fill_opacity=1)
        return d

    rows = []
    def add(name, d, style=None, timeline=None, t=None, inputs=None, export_layout=None):
        rows.append((name, d, style, timeline, t, inputs, export_layout))
        legacy = copy.deepcopy(style) if style is not None else {}
        legacy.setdefault('rendering', {})['fill_order'] = 'construction'
        rows.append((name + '_construction', copy.deepcopy(d), legacy, timeline, t, inputs, export_layout))

    add('nested_circle_and_polygon', nested())
    d = nested()
    d.doc['viewDefaults'].update(axes={'show': True}, grid={'kind': 'major_minor'})
    add('fills_with_axes_and_grid', d)
    add('stroke_z_keeps_fill_automatic', nested().overrides('outer', z_index=100))
    add('label_z_keeps_fill_automatic', nested().overrides('outer', z_index_label=-1))
    for z in (0, -1, .01, .0100000001, 7, 100):
        tag = str(z).replace('-', 'negative_').replace('.', '_')
        add('explicit_polygon_fill_layer_' + tag, nested().overrides('inner', z_index_fill=z))
    add('legacy_polygon_layer', nested().overrides('inner', z_index=7))
    d = _Doc('polygon_boundary_top').free('A', 0, 0).free('B', 2, 0).free('C', 0, 2)
    d.op('polygon.by_points', {'vertices': _refs('A', 'B', 'C')},
         [('polygon', 'body', 'polygon')] + [(f'side.{i}', f's{i}', 'segment') for i in range(1, 4)])
    d.segment('separate', 'A', 'C').overrides('s3', z_index=7)
    add('polygon_boundary_top', d, {
        'rendering': {'polygon_boundary_layer': 'top'},
        'overlay': {'per_type': {'segment': {'z_index': 6}},
                    'per_name': {'e_s1': {'z_index': 8}, 'e_separate': {'z_index': 9}}},
    })
    d = _Doc('regular_polygon_boundary_top').free('A', 0, 0).free('B', 2, 0)
    d.op('polygon.regular', {'a': _ref('A'), 'b': _ref('B'), 'n': _num(4)},
         [('polygon', 'body', 'polygon'), ('vertex.3', 'C', 'point')]
         + [(f'side.{i}', f's{i}', 'segment') for i in range(1, 5)])
    d.op('point.on_path', {'path': _ref('s1')}, [('point', 'M', 'point')])
    d.doc['inputs']['M'] = {'kind': 'pathParameter', 'value': 0.5}
    d.segment('separate', 'A', 'B')
    add('regular_polygon_boundary_and_reused_side', d, {
        'rendering': {'polygon_boundary_layer': 'top'},
        'overlay': {'per_type': {'segment': {'z_index': 6}}},
    })
    add('null_fill_preserves_polygon_layer', nested().overrides('inner', z_index=7, z_index_fill=None),
        {'defaults': {'polygon': {'z_index_fill': -1}}})
    add('user_default_fill_layer', nested(), {'defaults': {'circle': {'z_index_fill': 7}}})
    add('overlay_fill_layer', nested(), {'overlay': {'per_type': {'polygon': {'z_index_fill': 7}}}})
    d = nested().look('outer', role='sought')
    add('role_fill_layer', d, {'roles': {'sought': {'z_index_fill': 7}}})
    from .convert.style import layer_overrides
    for layer in (0, 2):
        d = nested()
        d.overrides('outer', **layer_overrides({'layer': layer}, 'circle'))
        add(f'imported_circle_layer_{layer}', d)
    for key, val, title in (('fill_opacity', 0, 'transparent'), ('fill_pattern', 'none', 'no_pattern'),
                            ('fill_pattern', 'hatch', 'hatch'), ('fill', '#ffffff', 'background_fill')):
        add(title, nested().overrides('outer', **{key: val}))
    add('hidden_fill', nested().look('outer', visible=False))
    d = nested().overrides('outer', fill_opacity=0, fill_pattern='crosshatch')
    add('pattern_without_solid_opacity', d)
    d = nested()
    d.doc['inputs']['C']['value'] = [0, -.5]
    add('zero_polygon_area', d)
    add('drag_small_circle', nested(), inputs={'R': {'kind': 'point', 'value': [.2, 0]}})
    add('output_size', nested(), export_layout={'export': {'size': {'width': 240, 'height': 240}}})
    timeline = {'version': 2, 'keyframes': [{'t': 0, 'values': {'R': [3, 0]}},
                {'t': 1, 'values': {'R': [.2, 0]}, 'easing': 'linear'}]}
    for t in (0, .5, 1):
        add('timeline_area_' + str(t).replace('.', '_'), nested(), timeline=timeline, t=t)
    for k in (.01, 1, 100):
        d = nested()
        d.doc['viewDefaults']['bounds'] = [-4*k, -4*k, 4*k, 4*k]
        for raw in d.doc['inputs'].values():
            raw['value'] = [v*k for v in raw['value']]
        add('scaled_geometry_' + str(k).replace('.', '_'), d)
    shapes = {
        'concave_polygon': [(0, 0), (2, 0), (2, 1), (1, 1), (1, 2), (0, 2)],
        'bow_tie': [(0, 0), (2, 2), (0, 2), (2, 0)],
        'pentagram': [(math.cos(i*4*math.pi/5), math.sin(i*4*math.pi/5)) for i in range(5)],
        'double_square': [(0, 0), (2, 0), (2, 2), (0, 2)] * 2,
        'reverse_square': [(0, 0), (2, 0), (2, 2), (0, 2), (0, 0), (0, 2), (2, 2), (2, 0)],
    }
    for title, points in shapes.items():
        for pattern in ('solid', 'hatch'):
            d = _Doc(title)
            for i, (x, y) in enumerate(points):
                d.free('P' + str(i), x, y)
            d.polygon('shape', *('P' + str(i) for i in range(len(points))))
            d.overrides('shape', fill='#ff0000', fill_pattern=pattern)
            add(title + '_' + pattern, d)
    for delta, title in ((0, 'equal'), (.75e-9, 'near'), (1.5e-9, 'distinct')):
        d = _Doc('equal_circle_areas').free('O', 0, 0).free('A', 1, 0).free('B', math.sqrt(1+delta), 0)
        d.circle('z_first', 'O', 'A').circle('a_second', 'O', 'B')
        add(title + '_circle_areas', d)
    d = _Doc('epsilon_chain').free('O', 0, 0)
    for name, area in (('small', 1-1.5e-9), ('near', 1-.75e-9), ('large', 1)):
        d.free('P_' + name, math.sqrt(area), 0).circle(name, 'O', 'P_' + name)
    add('epsilon_group_chain', d)
    for degrees in (0, 37, 90):
        d = _Doc('rotated_ellipse', bounds=(-5, -5, 5, 5))
        a = math.radians(degrees)
        for name, x, y in (('F1', -2, 0), ('F2', 2, 0), ('P', 0, 1), ('O', 0, 0), ('R', 1, 0)):
            d.free(name, x*math.cos(a)-y*math.sin(a)+.2, x*math.sin(a)+y*math.cos(a)-.1)
        d.conic('ellipse', 'conic.ellipse_foci_point', f1='F1', f2='F2', through='P').circle('circle', 'O', 'R')
        d.overrides('ellipse', z_index=7)
        add(f'rotated_ellipse_{degrees}', d)
        if degrees == 0:
            explicit = copy.deepcopy(d).overrides('ellipse', z_index_fill=-2)
            add('explicit_conic_fill_layer', explicit)
    for theta in (math.pi/2, math.pi, 3*math.pi/2):
        d = _Doc('sector_and_circle_segment').free('O', 0, 0).free('A', 2, 0)
        d.free('B', 2*math.cos(theta), 2*math.sin(theta)).arc('arc', 'O', 'A', 'B').sector('sector', 'O', 'A', 'B')
        d.op('sector.segment', {'arc': _ref('arc')}, [('segment', 'segment', 'circlesegment')])
        for name in ('arc', 'sector', 'segment'):
            d.overrides(name, z_index=7)
        add('sector_and_circle_segment_' + str(round(theta*180/math.pi)), d)
    d = _Doc('marker_fill').free('O', 0, 0).free('A', 2, 0).free('B', 0, 2)
    d.circle('circle', 'O', 'A').angle('marker', 'A', 'O', 'B')
    d.overrides('marker', fill='#00ff00')
    add('right_angle_square', copy.deepcopy(d))
    add('multiple_angle_arcs', copy.deepcopy(d).overrides('marker', right_angle_marker=False, tick_count=3))
    add('reflex_marker', copy.deepcopy(d).overrides('marker', right_angle_marker=False, angle_range='reflex'))
    add('explicit_angle_fill_layer', copy.deepcopy(d).overrides('marker', z_index_fill=7))
    add('marker_fit', copy.deepcopy(d), {'rendering': {'angle_marker_fit': True}})
    for name, d, style in _regions():
        add('fill_order_' + name, copy.deepcopy(d), style)
    return rows


def _ggb_stroke_order():
    from uuid import UUID
    from . import from_ggb
    from .style_import_cases import coincident_strokes_ggb

    def imported(namespace, **kwargs):
        doc, report = from_ggb(coincident_strokes_ggb(**kwargs), id_namespace=UUID(int=namespace))
        ids = {}
        for item in report['elements']:
            eid, = item['native_ids']
            ids[item['ggb_name']] = eid
            if item.get('ggb_style'):
                doc['appearance'].setdefault(eid, {}).setdefault('overrides', {}).update(item['ggb_style'])
        return doc, ids

    for accent_last in (False, True):
        name = 'accent-last' if accent_last else 'side-last'
        for namespace in (1, 2):
            doc, _ = imported(namespace, accent_last=accent_last)
            yield f'{name}-{namespace}', doc, None
    doc, _ = imported(1, accent_last=True)
    yield 'side-layer-top', doc, {'rendering': {'polygon_boundary_layer': 'top'}}
    doc, ids = imported(2, accent_last=True, hide_accent=True)
    timeline = {'version': 2, 'keyframes': [{'t': 0}, {'t': 1, 'show': [ids['accent']]}]}
    yield 'hidden-accent-shown-by-timeline', doc, None, timeline, 1

    d = _Doc('mixed-stroke-order').free('A', -2, 0).free('B', 1, 0).free('C', -1, 0).free('D', 2, 0)
    d.segment('a', 'A', 'B').segment('b', 'C', 'D').segment('c', 'A', 'D')
    d.overrides('a', stroke='#663399').overrides('b', stroke='#008055').overrides('c', stroke='#cc5544')
    d.doc['elements']['b']['paintOrder'] = 3
    d.doc['elements']['c']['paintOrder'] = 2
    for eid in 'ABCD':
        d.look(eid, visible=False)
    yield 'partial-overlap-with-unranked-segment', d, None


THEMES = (('paint_ticks', _ticks), ('paint_angles', _angles), ('paint_points', _points),
          ('paint_dashes', _dashes), ('paint_labels', _labels), ('paint_values', _values),
          ('paint_layers', _layers), ('paint_text', _texts), ('paint_base', _base),
          ('paint_timeline', _timeline), ('paint_curves', _curves), ('paint_angle_fit', _angle_fit),
          ('paint_marks', _marks), ('paint_regions', _regions), ('paint_fill_order', _fill_order_scenes),
          ('paint_ggb_stroke_order', _ggb_stroke_order))


def _expect(document, style, timeline, t, inputs=None, export_layout=None) -> dict:
    from .paint import resolve_paint
    return resolve_paint(document, style, t, timeline=timeline, inputs=inputs, export_layout=export_layout)


def _rows(scenes) -> list:
    rows = []
    for scene in scenes:
        name, d, style = scene[:3]
        timeline, t = (scene[3], scene[4]) if len(scene) > 3 else (None, None)
        document = d.doc if isinstance(d, _Doc) else d
        inputs = scene[5] if len(scene) > 5 else None
        export_layout = scene[6] if len(scene) > 6 else None
        rows.append({'name': name, 'document': document, 'style': style, 't': t, 'timeline': timeline,
                     'expect': json.loads(json.dumps(_expect(document, style, timeline, t, inputs, export_layout)))})
        if inputs is not None:
            rows[-1]['inputs'] = inputs
        if export_layout is not None:
            rows[-1]['export_layout'] = export_layout
    return rows


def build_fixtures() -> dict:
    """``{file name: fixture}``."""
    from .. import __version__
    return {name + '.json': {'format': PAINT_PARITY_FORMAT, 'id': name, 'registry': FIXTURE_REGISTRY_VERSION,
                             'generatedBy': f'animageo {__version__}', 'cases': _rows(scenes())}
            for name, scenes in THEMES}


def _dump(fixture) -> str:
    return json.dumps(fixture, ensure_ascii=False, indent=1) + '\n'


def write_fixtures(directory=DEFAULT_DIR) -> list:
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    written = []
    for name, fixture in sorted(build_fixtures().items()):
        path = directory / name
        path.write_text(_dump(fixture), encoding='utf-8')
        written.append(path)
    return written


def check_fixtures(directory=DEFAULT_DIR) -> list:
    """Files that differ from a fresh build (the version label aside)."""
    directory = Path(directory)
    problems = []
    built = build_fixtures()
    for name, fixture in sorted(built.items()):
        path = directory / name
        if not path.exists():
            problems.append(f'{path}: missing')
            continue
        old = json.loads(path.read_text(encoding='utf-8'))
        old.pop('generatedBy', None)
        new = dict(fixture)
        new.pop('generatedBy', None)
        if old != json.loads(json.dumps(new)):
            problems.append(f'{path}: out of date')
    for path in sorted(directory.glob('*.json')):
        if path.name not in built:
            problems.append(f'{path}: not built here')
    return problems


def _compare(expected, actual, where) -> list:
    if isinstance(expected, bool) or isinstance(actual, bool) or expected is None or actual is None:
        return [] if expected == actual else [f'{where}: expected {expected!r}, got {actual!r}']
    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        ok = math.isfinite(expected) and abs(expected - actual) <= TOLERANCE
        return [] if ok else [f'{where}: expected {expected!r}, got {actual!r}']
    if isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            return [f'{where}: expected {len(expected)} items, got {len(actual)}']
        out = []
        for i, (e, a) in enumerate(zip(expected, actual)):
            out += _compare(e, a, f'{where}[{i}]')
        return out
    if isinstance(expected, dict) and isinstance(actual, dict):
        if set(expected) != set(actual):
            return [f'{where}: keys {sorted(expected)} != {sorted(actual)}']
        out = []
        for key in sorted(expected):
            out += _compare(expected[key], actual[key], f'{where}.{key}')
        return out
    return [] if expected == actual else [f'{where}: expected {expected!r}, got {actual!r}']


def verify_fixture(fixture: dict, label: str = '') -> tuple:
    """``(cases, mismatches)`` of one ``animageo-paint-parity/v1`` fixture."""
    label = label or str(fixture.get('id', '?'))
    out = []
    for case in fixture.get('cases') or []:
        where = f"{label} [{case.get('name')}]"
        try:
            actual = json.loads(json.dumps(_expect(case['document'], case.get('style'), case.get('timeline'),
                                                   case.get('t'), case.get('inputs'), case.get('export_layout'))))
        except (KeyError, ValueError) as exc:
            out.append(f'{where}: {exc}')
            continue
        out += _compare(case.get('expect'), actual, where)
    return len(fixture.get('cases') or []), out


def verify_fixtures(directory=DEFAULT_DIR) -> tuple:
    """``(files, cases, mismatches)`` over the fixtures in ``directory``."""
    files = cases = 0
    mismatches = []
    for path in sorted(Path(directory).glob('*.json')):
        fixture = json.loads(path.read_text(encoding='utf-8'))
        n, out = verify_fixture(fixture, path.stem)
        files += 1
        cases += n
        mismatches += out
    return files, cases, mismatches
