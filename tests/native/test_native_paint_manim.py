"""The renderer draws the paint ``native.resolve_paint`` reports (1.11.0rc3):
for every scene of the fixtures ``animageo-paint-parity/v1`` the render
context of each drawn element (``_build_render_ctx``) and what it draws —
the colour, opacity, width and cap of the stroke layer, the font size of the
label text, the layers of the fill and the label, the size and the shape of a point, the
hatch, the lines or the wave of the ticks, the radii of the arcs of an angle
and the corners of a right-angle square, the dash patterns; the kinds of
marks (1.13.0): the waves and fitted dashes of arcs, the ticks and heads on
them, the hole of a hollow point, the heads of a segment, the chevrons. A scene with a
timeline is the frame ``render(t)`` draws (1.11.0): the document loaded as
the video loads it and the timeline seeked to ``t`` — its style tracks, the
elements in the frame."""
import math

import numpy as np
import pytest

pytest.importorskip('manim')
pytestmark = pytest.mark.manim

from animageo.native import paint, paint_fixtures  # noqa: E402

# ── the renderer draws what resolve_paint says ──────────────────────────


def _scenes(timeline=False):
    for fixture in paint_fixtures.build_fixtures().values():
        for case in fixture['cases']:
            if (case['timeline'] is not None) == timeline:
                yield case


@pytest.fixture
def drawn(monkeypatch):
    """What the renderer passes to the builders of a point and of a wave,
    by element name: ``{'point': {name: (shape, radius)}, 'wave': {name:
    (corners, radius)}}``."""
    import animageo.animageo as scene_module
    seen = {'point': {}, 'wave': {}}
    current = {'name': None}
    build_ctx = scene_module.AnimaGeoScene._build_render_ctx
    make_point = scene_module.AnimaGeoScene._make_point_mobject
    round_corners = scene_module.round_corners_vmobject

    def build_ctx_spy(self, elem, z_auto):
        current['name'] = elem.name
        return build_ctx(self, elem, z_auto)

    def make_point_spy(shape, pos, radius, *args, **kwargs):
        seen['point'][current['name']] = (shape, radius)
        return make_point(shape, pos, radius, *args, **kwargs)

    def round_corners_spy(points, radius, **kwargs):
        seen['wave'][current['name']] = ([list(p[:2]) for p in points], radius)
        return round_corners(points, radius=radius, **kwargs)

    monkeypatch.setattr(scene_module.AnimaGeoScene, '_build_render_ctx', build_ctx_spy)
    monkeypatch.setattr(scene_module.AnimaGeoScene, '_make_point_mobject', staticmethod(make_point_spy))
    monkeypatch.setattr(scene_module, 'round_corners_vmobject', round_corners_spy)
    return seen


def _load(case):
    from animageo.animageo import AnimaGeoScene
    from animageo.native import rendering
    from animageo.native.document import as_document
    if case['timeline'] is None:
        scene = AnimaGeoScene()
        scene.loadDocument(case['document'], style=case['style'], inputs=case.get('inputs'),
                           **(case.get('export_layout') or {}))
        return scene
    return rendering._still_scene(as_document(case['document']), case['style'], case.get('inputs'), case.get('export_layout') or {},
                                  case['timeline'], case['t'])


@pytest.mark.parametrize('case', list(_scenes()) + list(_scenes(timeline=True)), ids=lambda c: c['name'])
def test_the_renderer_draws_the_paint(case, drawn):
    from manim import ManimColor

    from animageo.animageo import _Z_AUTO_BY_TYPE
    from animageo.constants import GGB_FONT_SCALE
    from animageo.native.kernel.bridge import build_construction

    assert {cls.__name__: z for cls, z in _Z_AUTO_BY_TYPE.items()} == paint._Z_AUTO_BY_CLASS
    scene = _load(case)
    _, names = build_construction(case['document'])
    expect = case['expect']
    unit = expect['ptUnitStyle']
    assert unit == pytest.approx(paint._num(scene.style.export['ptUnit_style']))
    for el_id, entry in expect['elements'].items():
        name = names.by_id[el_id]
        if not entry['drawn']:
            if case['timeline'] is not None:      # not in the frame
                assert scene.mobject(name) is None or scene.mobject(name) not in scene.mobjects, el_id
            continue
        elem = scene.geo.objectByName(name)
        group = scene.mobject(name)
        where = f"{case['name']}.{el_id}"
        assert group is not None, where
        ctx = scene._build_render_ctx(elem, True)
        assert entry['z'] == pytest.approx(ctx.zz, abs=1e-9), where
        stroke = entry.get('stroke')
        fill = entry.get('fill')
        # A closed kernel conic always has two paths. In construction order
        # they can share the body layer, so z alone does not identify a stroke.
        conic_fill = group.submobjects[0] if entry['type'] == 'conic' and fill is not None else None
        # a marker hidden by rendering.angle_marker_fit draws no stroke and no fill, only its label
        marker_hidden = ((entry.get('angle') or {}).get('fit') or {}).get('hidden', False)
        if stroke is not None:
            if stroke['color'] is not None:
                assert ManimColor(stroke['color']).to_hex() == ctx.col_s.to_hex(), where
            assert stroke['opacity'] == pytest.approx(ctx.op_s), where
            assert stroke['widthPx'] == pytest.approx(ctx.lw * unit / 100), where
            if stroke['cap'] is not None:
                assert stroke['cap'] == ctx.cap, where
            hidden = (entry.get('point') or {}).get('display') == 'only_labels'
            angle = entry.get('angle')
            actual_stroke = dict(stroke)
            if angle is not None and entry.get('decoration') is not None:
                actual_stroke['color'] = entry['decoration']['color']
            if angle is None or ((angle['right'] or angle.get('arcRadiiPx')) and not marker_hidden):
                _assert_drawn_stroke(actual_stroke, group, unit, where, hidden=hidden,
                                     alpha=_fade_alpha(entry), fill_path=conic_fill)
            if stroke.get('dash') is not None:
                assert [stroke['dash']['onPx'], stroke['dash']['offPx']] == pytest.approx(list(ctx.dash_px)), where
            else:
                assert ctx.dash_px is None or 'dash' not in stroke, where
        if fill is not None and fill['color'] is not None:
            assert ManimColor(fill['color']).to_hex() == ctx.col_f.to_hex(), where
            assert fill['opacity'] == pytest.approx(ctx.op_f), where
            if conic_fill is not None:
                assert ManimColor(fill['color']).to_hex() == conic_fill.get_fill_color().to_hex(), where
                assert fill['opacity'] * _fade_alpha(entry) == pytest.approx(conic_fill.get_fill_opacity()), where
        if fill is not None and 'z' in fill and not marker_hidden:
            assert fill['z'] == pytest.approx(group.submobjects[0].z_index, abs=1e-9), where
        if fill is not None and fill.get('hatch') is not None and el_id in expect['fillOrder']:
            _assert_hatch(fill['hatch'], group.submobjects[0], unit, where)
        point = entry.get('point')
        if point is not None:
            shape, radius = drawn['point'][name]
            assert (point['shape'], point['sizePx']) == (shape, pytest.approx(2 * radius * unit)), where
            _assert_hole(point, group, radius, where)
        if entry.get('type') == 'segment' and 'arrow' in entry:
            _assert_segment_heads(entry['arrow'], group, where)
        if 'parallel' in entry:
            _assert_chevrons(entry['parallel'], group, where)
        ticks = entry.get('ticks')
        if ticks is not None:
            assert (ticks['count'], ticks['style']) == (ctx.tick_count, ctx.tick_style), where
            assert ticks['lengthPx'] == pytest.approx(ctx.strich_len * unit), where
            assert ticks['widthPx'] == pytest.approx(ctx.strich_width * unit / 100), where
            assert ticks['shiftPx'] == pytest.approx(ctx.strich_rshift * unit), where
            _assert_ticks(ticks, group, drawn['wave'].get(name), where)
            if ticks['count'] > 0 and entry.get('decoration') is not None:
                color = ManimColor(entry['decoration']['color']).to_hex()
                assert all(m.get_stroke_color().to_hex() == color for m in group.submobjects[1:1 + ticks['count']]), where
        if 'arrow' in entry:
            assert entry['arrow']['lengthPx'] == pytest.approx(ctx.arrow_height * unit), where
            assert entry['arrow']['widthPx'] == pytest.approx(ctx.arrow_width * unit), where
        if 'angle' in entry:
            angle = entry['angle']
            assert (angle['range'], angle['arcs'], angle['arcShiftPx'], angle['joint']) == \
                (ctx.angle_range, ctx.tick_count, ctx.arc_shift_px, ctx.ra_joint), where
            _assert_angle(angle, elem, group, unit, where)
        label = entry.get('label')
        if label is not None:
            halo = ctx.label_halo
            assert (label['halo']['widthPx'], label['halo']['color'], label['halo']['opacity']) == \
                (pytest.approx(halo['widthPx']), halo['color'], pytest.approx(halo['opacity'])), where
            assert label['fontSizePx'] * GGB_FONT_SCALE / unit == pytest.approx(ctx.font_size), where
        if label is not None and label.get('shown'):
            assert ctx.has_label, where
            assert label['anchor'] == (ctx.label_anchor or 'BL'), where
            assert label['text'] == ctx.label_text, where
            assert ManimColor(label['color']).to_hex() == ctx.col_label.to_hex(), where
            assert label['z'] == pytest.approx(ctx.zz_label, abs=1e-9), where
            drawn_label = [m for m in group.get_family() if getattr(m, '_animageo_is_label', False)]
            assert drawn_label and drawn_label[0].z_index == pytest.approx(label['z'], abs=1e-9), where
            sizes = _drawn_font_sizes(drawn_label[0])
            assert sizes, where
            for size in sizes:
                assert label['fontSizePx'] * GGB_FONT_SCALE / unit == pytest.approx(size, rel=1e-6), where


def _fade_alpha(entry):
    """The factor a fade of the frame puts on the opacity of what is drawn:
    ``progress`` of an entrance, ``1 − progress`` of an exit (``effect`` of
    the entry; the other effects draw part of the element, not less of it)."""
    effect = entry.get('effect')
    if effect is None or effect['effect'] != 'fade':
        return 1.0
    return effect['progress'] if effect['phase'] == 'enter' else 1.0 - effect['progress']


def _assert_drawn_stroke(stroke, group, unit, where, hidden=False, alpha=1.0, fill_path=None):
    """The stroke the renderer draws: the first glyph-free layer of the
    element at the layer of its stroke (the line of a segment, the outline of
    a polygon or a point, the arc of an angle; ticks, labels and halos come
    after it or sit apart) — its colour, opacity (times the fade of the frame,
    ``alpha``), width and cap. A point of ``points_display: only_labels``
    (``point.display``) is drawn transparent."""
    from manim import ManimColor

    from animageo.animageo import _CAP_MAP
    layers = [m for m in group.family_members_with_points()
              if m is not fill_path and not _in_label(m, group) and abs(m.z_index - stroke['z']) < 1e-9]
    assert layers, where
    layer = layers[0]
    if hidden:
        assert (layer.get_stroke_opacity(), layer.get_fill_opacity()) == (0, 0), where
        return
    if stroke['color'] is not None and stroke['opacity'] > 0:     # manim has no colour for a transparent stroke
        assert ManimColor(stroke['color']).to_hex() == layer.get_stroke_color().to_hex(), where
    assert stroke['opacity'] * alpha == pytest.approx(layer.get_stroke_opacity()), where
    assert stroke['widthPx'] == pytest.approx(layer.get_stroke_width() * unit / 100), where
    if stroke['cap'] is not None:
        assert _CAP_MAP[stroke['cap']] == layer.cap_style, where


def _in_label(mob, group):
    """Whether ``mob`` belongs to a label (or its halo) of ``group``."""
    return any(mob in m.get_family() for m in group.get_family()
               if getattr(m, '_animageo_is_label', False))


def _drawn_font_sizes(label):
    """The font size of each text piece of a drawn label: the ``Tex`` itself,
    or the prefix, the number and the suffix of a ``ValueLabel`` — measured
    from what is drawn (the height against the height at creation)."""
    from manim import DecimalNumber, SingleStringMathTex

    from animageo.ui import ValueLabel
    if isinstance(label, ValueLabel):
        parts = [p for p in (label.prefix, label.value, label.suffix) if p is not None]
    else:
        parts = [label]
    sizes = []
    for part in parts:
        assert isinstance(part, (SingleStringMathTex, DecimalNumber)), type(part)
        sizes.append(part.font_size)
    return sizes


def _ends(mob):
    """The two ends of each straight piece of ``mob`` (a path of lines)."""
    pts = np.asarray(mob.points)[:, :2]
    return [(pts[i], pts[i + 3]) for i in range(0, len(pts), 4)]


def _assert_hatch(hatch, layer, unit, where):
    from manim import ManimColor
    if hatch['pattern'] == 'dots':
        assert ManimColor(hatch['color']).to_hex() == layer.get_fill_color().to_hex(), where
        assert hatch['opacity'] == pytest.approx(layer.get_fill_opacity()), where
        pts = np.asarray(layer.points)[:, :2].reshape(-1, 16, 2)
        centers = pts.mean(axis=1)
        radius = (pts[0, :, 0].max() - pts[0, :, 0].min()) / 2
        assert hatch['widthPx'] == pytest.approx(radius * unit), where
        gaps = np.hypot(*(centers[:, None, :] - centers[None, :, :]).transpose(2, 0, 1))
        np.fill_diagonal(gaps, np.inf)      # the nearest two dots of all (a corner dot may have no row neighbour)
        assert hatch['spacingPx'] == pytest.approx(gaps.min() * unit), where
        return
    assert ManimColor(hatch['color']).to_hex() == layer.get_stroke_color().to_hex(), where
    assert hatch['opacity'] == pytest.approx(layer.get_stroke_opacity()), where
    assert hatch['widthPx'] == pytest.approx(layer.get_stroke_width() * unit / 100), where
    base = math.radians(hatch['angleDeg'])
    families = [base] + ([base + math.pi / 2] if hatch['pattern'] == 'crosshatch' else [])
    by_family = {i: [] for i in range(len(families))}
    for a, b in _ends(layer):
        if np.hypot(*(b - a)) < 1e-12:      # a hatch line through a corner of the region: nothing drawn
            continue
        direction = math.atan2(b[1] - a[1], b[0] - a[0])
        match = [i for i, f in enumerate(families) if abs(math.sin(direction - f)) < 1e-9]
        assert len(match) == 1, where
        f = families[match[0]]
        by_family[match[0]].append(-a[0] * math.sin(f) + a[1] * math.cos(f))
    for offsets in by_family.values():
        steps = np.diff(np.unique(np.round(offsets, 9)))
        assert len(steps) and hatch['spacingPx'] == pytest.approx(steps.min() * unit), where


def _assert_ticks(ticks, group, wave, where):
    if ticks['count'] <= 0:
        return
    if ticks['style'] == 'wave':
        corners, radius = wave
        assert np.allclose(ticks['wave'], corners, rtol=0, atol=1e-9), where
        assert ticks['cornerRadius'] == pytest.approx(radius, abs=1e-12), where
        return
    pieces = [end for m in group.get_family() if len(m.points) == 4 for end in [_ends(m)[0]]]
    for x1, y1, x2, y2 in ticks['lines']:
        line = (np.array([x1, y1]), np.array([x2, y2]))
        assert any(np.allclose(a, line[0], atol=1e-9) and np.allclose(b, line[1], atol=1e-9) or
                   np.allclose(a, line[1], atol=1e-9) and np.allclose(b, line[0], atol=1e-9)
                   for a, b in pieces), where


def _assert_angle(angle, elem, group, unit, where):
    vertex = np.asarray(elem.data.vertex[:2], float)
    if (angle.get('fit') or {}).get('hidden'):
        # rendering.angle_marker_fit hid the marker: nothing but the label is drawn
        assert 'square' not in angle and not angle.get('arcRadiiPx'), where
        assert all(getattr(m, '_animageo_is_label', False) for m in group.submobjects), where
        return
    if angle['right']:
        stroke = group.submobjects[1]
        anchors = np.asarray(stroke.points)[:, :2]
        corners = [anchors[0]] + [anchors[i + 3] for i in range(0, len(anchors), 4)]
        assert np.allclose(corners, angle['square'], atol=1e-9), where
        return
    arcs = group.submobjects[1:1 + len(angle['arcRadiiPx'])]
    assert len(arcs) == len(angle['arcRadiiPx']), where
    if angle['arcs'] > len(arcs):       # a decorated angle of no size draws no arcs
        assert not angle['arcRadiiPx'] and all(type(m).__name__ != 'Arc' for m in group.submobjects), where
    if angle.get('arcStyle') == 'wave' and arcs:
        for arc, wave in zip(arcs, angle['wave']['arcs']):
            assert np.allclose(_corners(arc), wave['points'], rtol=0, atol=1e-8), where
            assert len(wave['points']) == angle['wave']['samplesPerPeriod'] * wave['periods'] + 1, where
    else:
        for arc, radius_px in zip(arcs, angle['arcRadiiPx']):
            anchors = np.asarray(arc.points)[::4, :2]
            assert np.hypot(*(anchors - vertex).T) * unit == pytest.approx(radius_px, rel=1e-9), where
    for arc, dash in zip(arcs, angle.get('arcDashes', ())):
        from animageo.dash import get_dash
        drawn = get_dash(arc)
        assert [drawn.on * unit, drawn.off * unit, drawn.offset * unit] == \
            pytest.approx([dash['onPx'], dash['offPx'], dash['offsetPx']], abs=1e-6), where
    rest = group.submobjects[1 + len(arcs):]
    if 'arcTicks' in angle:
        lines = [m for m in rest if type(m).__name__ == 'Line']
        assert len(lines) == len(angle['arcTicks']['lines']), where
        for line, (x1, y1, x2, y2) in zip(lines, angle['arcTicks']['lines']):
            assert np.allclose([*line.get_start()[:2], *line.get_end()[:2]], [x1, y1, x2, y2], atol=1e-8), where
            assert line.get_stroke_width() * unit / 100 == pytest.approx(angle['arcTicks']['widthPx']), where
    if 'arrow' in angle:
        heads = [m for m in rest if type(m).__name__ == 'Polygon']
        assert len(heads) == len(angle['arrow']['tips']), where
        for head, tip in zip(heads, angle['arrow']['tips']):
            assert np.allclose(head.get_vertices()[:, :2], np.reshape(tip, (3, 2)), atol=1e-8), where
        outer = arcs[0]
        start, end = angle['arrow']['stemEndAngles']
        for e, phi in zip((_corners(outer)[0], _corners(outer)[-1]), (start, end)):
            assert np.allclose((e - vertex) / np.hypot(*(e - vertex)), [math.cos(phi), math.sin(phi)],
                               atol=1e-8), where


def _corners(mob):
    """The corners of a polyline drawn with ``set_points_as_corners``."""
    pts = np.asarray(mob.points)[:, :2]
    return np.vstack([pts[::4], pts[-1:]])


def _assert_hole(point, group, radius, where):
    from manim import ManimColor
    holes = [m for m in group.submobjects if getattr(m, '_animageo_hole', False)]
    if point.get('fill') != 'hollow':
        assert not holes, where
        return
    (hole,) = holes
    outer = group.submobjects[0]
    assert hole.width == pytest.approx(outer.width / 2), where
    assert np.allclose(hole.get_center(), outer.get_center()), where
    assert ManimColor(point['innerColor']).to_hex() == hole.get_fill_color().to_hex(), where
    assert point['hole']['radiusPx'] == pytest.approx(point['sizePx'] / 4), where


def _assert_segment_heads(arrow, group, where):
    stem = group.submobjects[0]
    assert np.allclose([*stem.get_start()[:2], *stem.get_end()[:2]], arrow['stem'], atol=1e-8), where
    heads = group.submobjects[1:1 + len(arrow['tips'])]
    for head, tip in zip(heads, arrow['tips']):
        assert type(head).__name__ == 'Polygon', where
        assert np.allclose(head.get_vertices()[:, :2], np.reshape(tip, (3, 2)), atol=1e-8), where


def _assert_chevrons(parallel, group, where):
    shapes = [m for m in group.submobjects if type(m).__name__ == 'VMobject' and len(m.points) == 8]
    assert len(shapes) == len(parallel['chevrons']), where
    for shape, chevron in zip(shapes, parallel['chevrons']):
        assert np.allclose(_corners(shape), np.reshape(chevron, (3, 2)), atol=1e-8), where


def test_the_drawn_dash_is_that_of_the_renderer():
    from animageo.animageo import AnimaGeoScene
    from animageo.dash import get_dash
    from animageo.native.kernel.bridge import build_construction

    case = next(c for c in _scenes() if c['name'] == 'dash_fit')
    scene = AnimaGeoScene()
    scene.loadDocument(case['document'])
    _, names = build_construction(case['document'])
    unit = case['expect']['ptUnitStyle']
    for el_id, rel in (('a', 1e-9), ('l', 1e-9), ('k', 1e-3), ('c', 1e-3)):
        drawn = case['expect']['elements'][el_id]['stroke']['dash']['drawn']
        group = scene.mobject(names.by_id[el_id])
        patterns = [get_dash(m) for m in group.get_family() if get_dash(m) is not None]
        assert len(patterns) == 1, el_id
        p = patterns[0]
        assert p.on * unit == pytest.approx(drawn['onPx'], rel=rel), el_id
        assert p.off * unit == pytest.approx(drawn['offPx'], rel=rel), el_id


def test_native_display_and_cairo_follow_fill_order_on_reverse_seek(tmp_path):
    import cairo
    from animageo import AnimaGeoScene, native
    from animageo.parsers.svg_parser import _create_svg_from_vmobject_internal
    from tests.test_fill_order_defaults import nested_document
    doc = nested_document()
    for point in ('A', 'B', 'C', 'O', 'R'):
        doc['appearance'][point] = {'visible': False}
    timeline = {'version': 2, 'keyframes': [
        {'t': 0, 'values': {'R': [3, 0]}},
        {'t': 1, 'values': {'R': [.2, 0]}, 'easing': 'linear'}]}
    scene = AnimaGeoScene()
    scene.loadDocument(doc, export={'size': {'width': 240, 'height': 240}})
    for t in (0, 1, .5, 0):
        from animageo.native.rendering import _bridged_timeline
        from animageo.native.document import as_document
        scene.seek_keyframes(_bridged_timeline(as_document(doc), timeline, None), t)
        expected = native.resolve_paint(doc, t=t, timeline=timeline)
        family = scene._ordered_display_family()
        owners = [scene.native_names.by_name[m._animageo_owner] for m in family
                  if getattr(m, '_animageo_part', None) == 'fill']
        assert owners == expected['fillOrder']
        assert [scene.native_names.by_name[m._animageo_owner] for m in scene.camera.get_mobjects_to_display(scene.mobjects)
                if getattr(m, '_animageo_part', None) == 'fill'] == owners
        out = tmp_path / f'frame-{t}.svg'
        scene.exportSVG(out)
        fresh = AnimaGeoScene()
        fresh.loadDocument(doc, export={'size': {'width': 240, 'height': 240}})
        fresh.seek_keyframes(_bridged_timeline(as_document(doc), timeline, None), t)
        fresh.exportSVG(tmp_path / 'fresh.svg')
        assert out.read_bytes() == (tmp_path / 'fresh.svg').read_bytes()
        # Exercise the real vector drawing loop on a raster Cairo surface.
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 240, 240)
        ctx = cairo.Context(surface)
        export = scene.style.export
        ctx.set_matrix(cairo.Matrix(export['ptUnit'], 0, 0, -export['ptUnit'], export['ptXZero'], export['ptYZero']))
        for mob in family:
            _create_svg_from_vmobject_internal(mob, ctx, style=scene.style)
        surface.flush()
        offset = 120 * surface.get_stride() + 120 * 4
        b, g, r, a = bytes(surface.get_data())[offset:offset+4]
        assert (r, g, b) == ((0, 0, 255) if t == 1 else (255, 0, 0))


@pytest.mark.parametrize('name', [name + '.json' for name, _ in paint_fixtures.THEMES])
def test_actual_logical_display_parts_match_paint(name):
    for case in paint_fixtures.build_fixtures()[name]['cases']:
        if ((case.get('style') or {}).get('rendering') or {}).get('fill_order') == 'construction':
            continue  # each construction writer retains its own legacy traversal
        scene = _load(case)
        seen = set()
        refs = []
        for mob in scene._ordered_display_family():
            if mob.get_fill_opacity() <= 0 and (mob.get_stroke_opacity() <= 0 or mob.get_stroke_width() <= 0):
                continue
            if not hasattr(mob, '_animageo_owner'):
                continue
            key = (scene.native_names.by_name.get(mob._animageo_owner, mob._animageo_owner), mob._animageo_part)
            if key not in seen:
                refs.append({'id': key[0], 'part': key[1]})
                seen.add(key)
        assert refs == case['expect']['partOrder'], case['name']


@pytest.mark.parametrize('dash_style', [
    {'stroke_dash_ratio': 0.65, 'stroke_dash_period_px': 12},
    {'stroke_dash_pattern_px': [3, 5, 1, 5]},
])
@pytest.mark.parametrize('start', [-14, 0, 14])
def test_ray_dash_phase_matches_the_clipped_rendered_path(dash_style, start):
    from animageo import native
    from animageo.animageo import AnimaGeoScene
    from animageo.dash import get_dash
    from tests.native.conftest import DocBuilder

    b = DocBuilder(bounds=(-8, -4.5, 8, 4.5))
    b.free('a', start, 0).free('b', start + 1, 0).ray('ray', 'a', 'b')
    b.doc['appearance'] = {'a': {'visible': False}, 'b': {'visible': False},
                           'ray': {'overrides': dash_style}}
    layout = {'content': {'source': 'ggb_view', 'world_per_style_px': 1 / 20}}
    scene = AnimaGeoScene()
    scene.loadDocument(b.doc, **layout)
    report = native.resolve_paint(b.doc, export_layout=layout)
    actual = report['elements']['ray']['stroke']['dash']['drawn']
    mob = scene.mobject(scene.native_names.by_id['ray'])
    if start == 14:
        assert mob is None and actual is None
        return
    pattern = get_dash(mob.submobjects[0])
    phase = pattern.offset * report['ptUnitStyle']
    assert (phase > 0) == (start == -14)
    assert actual['offsetPx'] == pytest.approx(phase, abs=1e-8)


@pytest.mark.parametrize(('t', 'phase'), [(0.5, 6), (1.5, 10)])
def test_ray_dash_phase_uses_the_camera_at_the_renderer_path_build(t, phase):
    from animageo import native
    from animageo.dash import get_dash
    from animageo.native.document import as_document
    from animageo.native.rendering import _still_scene
    from tests.native.conftest import DocBuilder

    b = DocBuilder(bounds=(-8, -4.5, 8, 4.5))
    b.free('a', -14, 0).free('b', 0, 0).ray('ray', 'a', 'b')
    b.doc['appearance'] = {'a': {'visible': False}, 'b': {'visible': False},
                           'ray': {'overrides': {'stroke_dash_pattern_px': [3, 5, 1, 5]}}}
    layout = {'content': {'source': 'ggb_view', 'world_per_style_px': 1 / 20}}
    timeline = {'version': 2, 'keyframes': [
        {'t': 0, 'values': {'@camera': {'center': [0, 0], 'width': 16}}},
        {'t': 1, 'values': {'@camera': {'center': [1, 0], 'width': 12}}},
        {'t': 2, 'values': {'@camera': {'center': [3, 0], 'width': 8}}},
    ]}
    scene = _still_scene(as_document(b.doc), None, None, layout, timeline, t)
    report = native.resolve_paint(b.doc, export_layout=layout, timeline=timeline, t=t)
    mob = scene.mobject(scene.native_names.by_id['ray'])
    actual = report['elements']['ray']['stroke']['dash']['drawn']['offsetPx']
    expected = get_dash(mob.submobjects[0]).offset * report['ptUnitStyle']
    assert expected == pytest.approx(phase)
    assert actual == pytest.approx(expected, abs=1e-8)
