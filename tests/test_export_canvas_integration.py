import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

import animageo.animageo as animageo_module
from animageo.animageo import AnimaGeoScene
from animageo.constants import STROKE_WIDTH_SCALE
from animageo.export_layout import static_export_dict
from animageo.geo.lib_elements import Angle as GeoAngle
from animageo.geo.lib_elements import Element
from animageo.geo.lib_elements import Point
from animageo.style.config import StyleConfig


def _source_scene():
    scene = AnimaGeoScene()
    scene.style.export.update({
        'ptUnit': 50,
        'ptWidth': 300,
        'ptHeight': 150,
        'ptXZero': 150,
        'ptYZero': 75,
        'ptUnit_ggb': 50,
    })
    return scene


def test_export_size_keeps_separate_style_scale():
    scene = _source_scene()
    scene.applyStyle(export={'size': [1200, 600]})

    assert scene.style.export['ptUnit'] == pytest.approx(200)
    assert scene.style.export['ptUnit_style'] == pytest.approx(50)
    assert scene.style.export['contentScale'] == pytest.approx(4)


def test_visual_px_values_resolve_against_reference_scale():
    scene = _source_scene()
    scene.applyStyle(export={'size': [1200, 600]})
    scene.putCode("A = Point(0, 0)\n")
    elem = scene.element('A')
    elem.style['stroke_width_px'] = 2
    elem.style['font_size_px'] = 20
    elem.style['size_px'] = 10

    ctx = scene._build_render_ctx(elem, z_auto=True)

    assert ctx.ptUnit == pytest.approx(200)
    assert ctx.ptUnit_style == pytest.approx(50)
    assert ctx.lw == pytest.approx(2 * STROKE_WIDTH_SCALE / 50)
    assert ctx.font_size == pytest.approx(20 * 100 / 50)


def test_default_export_uses_source_view_as_reference():
    scene = _source_scene()
    scene.applyStyle()

    assert scene.style.export['referenceWidth'] == pytest.approx(300)
    assert scene.style.export['referenceHeight'] == pytest.approx(150)
    assert scene.style.export['ptUnit_style'] == pytest.approx(50)
    assert scene.style.export['ptUnit'] == pytest.approx(50)


def test_style_reference_is_used_when_runtime_reference_omitted(tmp_path):
    style_path = tmp_path / 'style.json'
    style_path.write_text(json.dumps({
        'reference': {
            'size': {'width': 300, 'height': 150},
            'source': 'manual',
        },
    }))

    scene = _source_scene()
    scene.style.export['ptWidth'] = 600
    scene.style.export['ptHeight'] = 300
    scene.applyStyle(style=str(style_path), export={'size': [1200, 600]})

    assert scene.style.export['referenceWidth'] == pytest.approx(300)
    assert scene.style.export['referenceHeight'] == pytest.approx(150)
    assert scene.style.export['contentScale'] == pytest.approx(4)

    cfg = StyleConfig.load(str(style_path))
    assert cfg.reference['size']['width'] == 300


def test_rendered_bounds_source_rect_uses_final_mobject_bounds(monkeypatch):
    scene = _source_scene()
    scene.geo.add(Element('A', Point(np.array([0, 0]))))
    scene.geo.add(Element('B', Point(np.array([2, 1]))))

    class FakeBoundsMobject:
        def __init__(self, left, bottom, right, top):
            self._left = left
            self._bottom = bottom
            self._right = right
            self._top = top

        def get_left(self):
            return np.array([self._left, 0, 0])

        def get_bottom(self):
            return np.array([0, self._bottom, 0])

        def get_right(self):
            return np.array([self._right, 0, 0])

        def get_top(self):
            return np.array([0, self._top, 0])

    def fake_create_mobject(elem, z_auto=False, debug=False):
        return {
            'A': FakeBoundsMobject(0, -1, 1, 0),
            'B': FakeBoundsMobject(1, 0, 2, 1),
        }[elem.name]

    monkeypatch.setattr(scene, 'CreateMObject', fake_create_mobject)

    scene.applyStyle(
        content={'source': 'rendered_bounds', 'padding': 10},
        export={'size': [240, 240]},
    )

    export = scene.style.export
    # rendered_bounds now crops TIGHT to the mobject bounds (100×100 px); the
    # content.padding=10 is no longer a source-crop expansion but a uniform
    # canvas-edge margin applied at the reference→export stage. So the reference
    # stays 100×100 and the content is fit into (240 − 2·10) and inset by 10px.
    assert export['source_rect'] == 'rendered_bounds'
    assert export['referenceWidth'] == pytest.approx(100)
    assert export['referenceHeight'] == pytest.approx(100)
    assert export['contentScale'] == pytest.approx(2.2)
    assert export['ptUnit_style'] == pytest.approx(50)
    assert export['ptUnit'] == pytest.approx(110)
    assert export['ptXZero'] == pytest.approx(10)
    assert export['ptYZero'] == pytest.approx(120)
    # source rect shifts in by the 10px canvas margin too (was 140/15 when
    # padding expanded the crop; now +10 for the uniform edge margin).
    assert export['sourceLeftPx'] == pytest.approx(150)
    assert export['sourceTopPx'] == pytest.approx(25)


def test_rendered_bounds_anchor_places_measured_rect(monkeypatch):
    class FakeBoundsMobject:
        def get_left(self):
            return np.array([0, 0, 0])

        def get_bottom(self):
            return np.array([0, -1, 0])

        def get_right(self):
            return np.array([2, 0, 0])

        def get_top(self):
            return np.array([0, 1, 0])

    def make_scene():
        scene = _source_scene()
        scene.geo.add(Element('A', Point(np.array([0, 0]))))
        monkeypatch.setattr(scene, 'CreateMObject', lambda *args, **kwargs: FakeBoundsMobject())
        return scene

    scene = make_scene()
    scene.applyStyle(
        content={'source': 'rendered_bounds'},
        export={'size': [300, 300], 'anchor': 'right'},
    )

    export = scene.style.export
    assert export['referenceWidth'] == pytest.approx(100)
    assert export['referenceHeight'] == pytest.approx(100)
    assert export['contentScale'] == pytest.approx(3)
    assert export['contentOffsetX'] == pytest.approx(0)

    scene = make_scene()
    scene.applyStyle(
        content={'source': 'rendered_bounds'},
        export={'size': [360, 300], 'anchor': 'right'},
    )

    export = scene.style.export
    assert export['contentScale'] == pytest.approx(3)
    assert export['referenceOffsetX'] == pytest.approx(60)
    assert export['ptXZero'] == pytest.approx(60)


def test_rendered_bounds_accepts_explicit_source_bounds(monkeypatch):
    scene = _source_scene()
    scene.geo.add(Element('A', Point(np.array([0, 0]))))

    def fail_create_mobject(*args, **kwargs):
        raise AssertionError("explicit bounds should not measure mobjects")

    monkeypatch.setattr(scene, 'CreateMObject', fail_create_mobject)

    scene.applyStyle(
        content={
            'source': 'rendered_bounds',
            'bounds': {'left': 100, 'top': 10, 'right': 260, 'bottom': 110},
        },
        export={'size': [320, 200]},
    )

    export = scene.style.export
    assert export['source_rect'] == 'rendered_bounds'
    assert export['boundsSource'] == 'explicit'
    assert export['sourceLeftPx'] == pytest.approx(100)
    assert export['sourceTopPx'] == pytest.approx(10)
    assert export['sourceRightPx'] == pytest.approx(260)
    assert export['sourceBottomPx'] == pytest.approx(110)
    assert export['referenceWidth'] == pytest.approx(160)
    assert export['referenceHeight'] == pytest.approx(100)


def test_angle_label_radius_uses_reference_scale_once(monkeypatch):
    scene = _source_scene()
    scene.applyStyle(export={'size': [1200, 600]})

    elem = Element(
        'alpha',
        GeoAngle(
            np.array([0, 0]),
            np.array([10, 0]),
            np.array([0, 10]),
        ),
    )
    elem.style['label_visible'] = True
    elem.style['label_text'] = r'\alpha'
    elem.style['arc_size_px'] = 50
    elem.style['label_radial_offset_px'] = 10
    elem.style['tick_count'] = 1
    elem.style['auto_radius'] = False
    elem.style['right_angle_marker'] = False

    class FakeMobject:
        def set_z_index(self, *args, **kwargs):
            return self

        def rotate(self, *args, **kwargs):
            return self

        def shift(self, *args, **kwargs):
            return self

    class FakeLine(FakeMobject):
        def __init__(self, *args, **kwargs):
            pass

    class FakeAnnularSector(FakeMobject):
        def __init__(self, *args, **kwargs):
            pass

    class FakeAngle(FakeMobject):
        def __init__(self, *args, radius=None, **kwargs):
            self.radius = radius

        def point_from_proportion(self, proportion):
            return [self.radius, proportion, 0]

    class FakeVGroup(FakeMobject):
        def __init__(self, *args, **kwargs):
            self.items = args

    captured = {}

    def fake_make_label(elem, pos, ctx):
        captured['pos'] = pos
        return FakeMobject()

    monkeypatch.setattr(animageo_module, 'Line', FakeLine)
    monkeypatch.setattr(animageo_module, 'AnnularSector', FakeAnnularSector)
    monkeypatch.setattr(animageo_module, 'Angle', FakeAngle)
    monkeypatch.setattr(animageo_module, 'VGroup', FakeVGroup)
    monkeypatch.setattr(scene, '_make_label', fake_make_label)

    ctx = scene._build_render_ctx(elem, z_auto=True)
    scene._render_angle(elem, ctx)

    assert captured['pos'][0] == pytest.approx((50 + 10) / 50)

def test_runtime_reference_size_accepts_list_form():
    """reference={'size': [w, h]} must behave the same as the dict form.

    Regression: _reference_size_from_config used to accept only the dict
    shape and silently ignored the documented [w, h] list form, so
    ptUnit_style fell back to the source view scale.
    """
    scene_list = _source_scene()
    scene_list.applyStyle(reference={'size': [300, 150]},
                          export={'size': [1200, 600]})
    scene_dict = _source_scene()
    scene_dict.applyStyle(reference={'size': {'width': 300, 'height': 150}},
                          export={'size': [1200, 600]})

    for key in ('referenceWidth', 'referenceHeight', 'ptUnit', 'ptUnit_style'):
        assert scene_list.style.export[key] == pytest.approx(
            scene_dict.style.export[key]), key


class TestFitView:
    """scene.fitView() — canonical framing for DSL-built scenes."""

    CODE = (
        "A = Point(0, 0)\n"
        "B = Point(6, 0)\n"
        "C = Point(2, 4)\n"
        "tri, AB, BC, CA = Polygon(A, B, C)\n"
    )

    def _dsl_scene(self):
        scene = AnimaGeoScene()
        scene.putCode(self.CODE)
        return scene

    def test_matches_manual_double_pass(self):
        manual = self._dsl_scene()
        kw = dict(reference={'size': {'width': 800, 'height': 600}},
                  content={'source': 'rendered_bounds', 'padding': 30},
                  export={'size': {'width': 800, 'height': 600}})
        manual.applyStyle(**kw); manual.updateAllGeometry()
        manual.applyStyle(**kw); manual.updateAllGeometry()

        fitted = self._dsl_scene()
        fitted.fitView(800, 600, padding=30)

        for key in ('ptUnit', 'ptUnit_style', 'ptXZero', 'ptYZero',
                    'ptWidth', 'ptHeight'):
            assert fitted.style.export[key] == pytest.approx(
                manual.style.export[key]), key

    def test_fit_view_without_optional_world_measure_state(self):
        calls = []
        scene = SimpleNamespace(
            applyStyle=lambda **kwargs: calls.append(kwargs['content']),
            updateAllGeometry=lambda: None,
        )
        AnimaGeoScene.fitView(scene, style={})
        assert calls == [{'source': 'rendered_bounds', 'padding': 40}] * 2

    def test_scale_is_not_degenerate(self):
        scene = self._dsl_scene()
        scene.fitView(800, 600, padding=30)
        export = scene.style.export
        # A 6x4 MU triangle on an 800x600 canvas: tens of px per MU, and the
        # style scale matches the geometry scale up to the padding ratio.
        assert export['ptUnit'] > 30
        assert export['ptUnit'] <= export['ptUnit_style'] <= export['ptUnit'] * 1.3

    def test_preserves_current_style_config(self):
        scene = self._dsl_scene()
        scene.applyStyle(style={'presets': {'color': {'main': '#123456'}}})
        scene.fitView(800, 600)
        assert scene.style_config.presets['color']['main'] == '#123456'

    def test_style_argument_is_forwarded(self):
        scene = self._dsl_scene()
        scene.fitView(800, 600, style={'presets': {'color': {'main': '#654321'}}})
        assert scene.style_config.presets['color']['main'] == '#654321'

    def test_rejects_non_positive_passes(self):
        scene = self._dsl_scene()
        with pytest.raises(ValueError):
            scene.fitView(800, 600, passes=0)


def test_element_prominence_scales_style_scale_not_geometry():
    scene = _source_scene()
    scene.applyStyle(export={'size': [1200, 600]}, content={'prominence': 2.0})

    # geometry px-per-unit unchanged; decoration density halved -> decorations 2x
    assert scene.style.export['ptUnit'] == pytest.approx(200)
    assert scene.style.export['ptUnit_style'] == pytest.approx(25)
    assert scene.style.export['elementProminence'] == pytest.approx(2.0)


def test_element_prominence_one_is_noop():
    scene = _source_scene()
    scene.applyStyle(export={'size': [1200, 600]}, content={'prominence': 1.0})

    assert scene.style.export['ptUnit'] == pytest.approx(200)
    assert scene.style.export['ptUnit_style'] == pytest.approx(50)
    assert 'elementProminence' not in scene.style.export


def test_element_prominence_scales_stroke_width_at_render():
    scene = _source_scene()
    scene.applyStyle(export={'size': [1200, 600]}, content={'prominence': 2.0})
    scene.putCode("A = Point(0, 0)\n")
    elem = scene.element('A')
    elem.style['stroke_width_px'] = 2

    ctx = scene._build_render_ctx(elem, z_auto=True)

    # ptUnit_style halved (50 -> 25) -> stroke width doubled vs nominal
    assert ctx.lw == pytest.approx(2 * STROKE_WIDTH_SCALE / 25)


def _framed_scene():
    """A 6x4 triangle inside a wider 12x9 MU viewport.

    The viewport (source view) is wider than the geometry, so `rendered_bounds`
    (tight crop) and `ggb_view` (whole viewport) frame the drawing at genuinely
    different scales — the setup that exposes frame-dependent decoration sizing.
    """
    scene = AnimaGeoScene()
    scene.putCode(
        "A = Point(0, 0)\n"
        "B = Point(6, 0)\n"
        "C = Point(2, 4)\n"
        "tri, AB, BC, CA = Polygon(A, B, C)\n"
    )
    scene.style.export.update({
        'ptUnit': 40, 'ptWidth': 480, 'ptHeight': 360,
        'ptXZero': 100, 'ptYZero': 300, 'ptUnit_ggb': 40,
    })
    return scene


def test_decoration_scale_reference_is_frame_independent():
    # With decoration_scale_source='reference', decorations use the full
    # source view fitted to the reference canvas, regardless of framing.
    ref = dict(reference={'size': {'width': 480, 'height': 360}},
               export={'size': {'width': 480, 'height': 360}})
    rb = _framed_scene()
    rb.applyStyle(content={'source': 'rendered_bounds',
                           'decoration_scale_source': 'reference'}, **ref)
    gv = _framed_scene()
    gv.applyStyle(content={'source': 'ggb_view',
                           'decoration_scale_source': 'reference'}, **ref)

    assert rb.style.export['ptUnit_style'] == pytest.approx(
        gv.style.export['ptUnit_style'])
    # geometry (ptUnit) still tracks the frame — that IS the frame's job
    assert rb.style.export['ptUnit'] != pytest.approx(gv.style.export['ptUnit'])


def test_decoration_scale_frame_tracks_the_crop():
    # Default basis ('frame'): the tight rendered_bounds crop resolves decorations
    # at a higher density than the wide viewport — fitView relies on this.
    ref = dict(reference={'size': {'width': 480, 'height': 360}},
               export={'size': {'width': 480, 'height': 360}})
    rb = _framed_scene()
    rb.applyStyle(content={'source': 'rendered_bounds'}, **ref)
    gv = _framed_scene()
    gv.applyStyle(content={'source': 'ggb_view'}, **ref)

    assert rb.style.export['ptUnit_style'] > gv.style.export['ptUnit_style']


@pytest.mark.parametrize('value', [True, False, 0, -0.5, float('nan'), float('inf'),
                                  -float('inf'), '0.5', '', [], {}, 1j])
def test_scene_world_per_style_px_rejects_invalid_values(value):
    with pytest.raises(ValueError, match=r'content\.world_per_style_px.*positive'):
        _source_scene().applyStyle(content={'world_per_style_px': value})


@pytest.mark.parametrize('value', [1e-310, 9.99e-10, 1.001e9, 1e10, 1e306])
def test_scene_world_per_style_px_rejects_out_of_range_values(value):
    with pytest.raises(ValueError, match=r'content\.world_per_style_px.*\[1e-9, 1e9\]'):
        _source_scene().applyStyle(content={'world_per_style_px': value})


@pytest.mark.parametrize('size', [[50, 25], [1200, 600]])
def test_world_per_style_px_keeps_hollow_points_at_measured_size(size):
    scene = _source_scene()
    scene.putCode(
        'A = Point(-1, 0)\nB = Point(1, 0)\n'
        'for p in (A, B):\n'
        '    p.style.size_px = 2\n'
        '    p.style.point_fill = "hollow"\n'
        '    p.style.label_visible = False\n'
    )
    scene.applyStyle(content={'source': 'rendered_bounds', 'world_per_style_px': 0.02},
                     export={'size': size})

    layout = scene.style.export
    drawn = scene.CreateMObject(scene.element('A'))
    assert (layout['sourceBottomPx'] - layout['sourceTopPx']) / 50 == pytest.approx(0.04)
    assert drawn[0].width == pytest.approx(0.04)
    assert drawn[1].width == pytest.approx(0.02)


@pytest.mark.parametrize(('previous', 'next_measure', 'width'), [
    (None, 0.08, 0.8), (0.04, 0.08, 0.8), (0.08, None, 0.2),
], ids=['set', 'change', 'clear'])
@pytest.mark.parametrize('source', ['ggb_view', 'rendered_bounds'])
def test_apply_style_refreshes_live_points_without_auto_labels(tmp_path, previous, next_measure, width, source):
    from tests.native.test_native_export_scale import paths

    scene = _source_scene()
    scene.applyStyle(content={'world_per_style_px': previous})
    scene.putCode('A = Point(0, 0)\nA.style.size_px = 10\nA.style.label_visible = False')
    live = scene.mobject('A')
    scene.applyStyle(content={'world_per_style_px': next_measure, 'source': source, 'padding': 4})
    out = tmp_path / 'live.svg'
    scene.exportSVG(out)
    (dot,) = paths(out.read_text(encoding='utf-8'))
    assert (dot['box'][2] - dot['box'][0]) / scene.style.export['ptUnit'] == pytest.approx(width, abs=1e-4)
    assert scene.mobject('A') is live
    assert live[0].width == pytest.approx(width)


def test_world_per_style_px_preserves_custom_mobjects_when_no_labels_are_placed():
    from manim import Circle

    scene = _source_scene()
    scene.putCode('A = Point(0, 0)\nA.style.label_visible = False')
    custom = Circle()

    def updater(mobject):
        mobject.set_x(1)

    custom.add_updater(updater)
    scene.add(custom)
    scene.applyStyle(style={'overlay': {'label_placement': {'enabled': True}}},
                     content={'source': 'rendered_bounds', 'world_per_style_px': 0.08})
    assert custom in scene.mobjects
    scene.update_mobjects(0)
    assert custom.get_x() == pytest.approx(1)


@pytest.mark.parametrize('size', [[300, 150], [1200, 600]])
def test_reset_scene_restores_nominal_point_size_after_world_measure(size):
    scene = _source_scene()
    scene.applyStyle(content={'world_per_style_px': 0.08}, export={'size': size})
    scene.resetScene()
    scene.putCode('A = Point(0, 0)\nA.style.size_px = 10\nA.style.label_visible = False')
    assert scene.mobject('A')[0].width == pytest.approx(0.2)


@pytest.mark.parametrize('first_loader', ['ggb', 'document'])
@pytest.mark.parametrize('next_loader', ['ggb', 'document'])
def test_reloading_scene_without_measure_matches_nominal_layout(first_loader, next_loader):
    from tests.native.conftest import DocBuilder

    def load(scene, loader, **options):
        if loader == 'ggb':
            scene.loadGGB(Path(__file__).with_name('fixtures') / 'label_offset_points.ggb',
                          generate_stubs=False, **options)
            return scene.mobject('А')[0]
        doc = DocBuilder('reload', bounds=(-3, -1.5, 3, 1.5)).free('A', 0, 0).free('B', 1, 0).doc
        scene.loadDocument(doc, **options)
        return scene.mobject(scene.native_names.by_id['A'])[0]

    def reloaded(measure):
        scene = _source_scene()
        load(scene, first_loader, reference={'size': [2320, 1116]}, export={'size': [4640, 2232]},
             content={'world_per_style_px': measure})
        marker = load(scene, next_loader, content={'source': 'rendered_bounds', 'label_bounds': 'exclude'},
                      export={'size': [1200, 600]})
        return marker.width, scene.style.export['sourceLeftPx'], scene.style.export['sourceRightPx']

    assert reloaded(0.08) == pytest.approx(reloaded(None))


@pytest.mark.parametrize('size', [[480, 360], [1400, 900]])
@pytest.mark.parametrize('fit', ['contain', 'cover'])
@pytest.mark.parametrize('scale', [1, 2])
@pytest.mark.parametrize('framing', [
    {'source': 'ggb_view'},
    {'source': 'source_view', 'fit': 'manual', 'scale': 1.1},
    {'source': 'rendered_bounds', 'bounds': [90, 120, 350, 315]},
    {'source': 'rendered_bounds'},
], ids=['ggb', 'manual', 'explicit-bounds', 'measured-bounds'])
def test_world_per_style_px_is_independent_of_framing(size, fit, scale, framing, monkeypatch):
    scene = _framed_scene()
    scene.element('A').style.update(size_px=10, label_visible=False)
    arrow = scene.element('AB')
    arrow.style.update(arrow_head='end', arrow_length_px=12, arrow_width_px=6)
    scene.style.export['elementProminence'] = 3.0
    source = dict(scene.style.export)
    measure = scene._rendered_bounds_source_view
    rendered = None

    def measure_crop(*args, **kwargs):
        nonlocal rendered
        rendered = measure(*args, **kwargs)
        return rendered

    monkeypatch.setattr(scene, '_rendered_bounds_source_view', measure_crop)
    # A distinct reference fit, then a manual reference-to-file scale.
    content = {'world_per_style_px': 0.08, 'prominence': 2,
               'decoration_scale_source': 'output', 'fit': fit, **framing}
    reference = {'size': [520, 390]}
    export = {'size': size, 'fit': 'manual', 'scale': scale}
    scene.applyStyle(content=content, reference=reference, export=export)

    assert scene.CreateMObject(scene.element('A')).width == pytest.approx(10 * 0.08)
    tip = scene.CreateMObject(arrow)[1]
    assert tip.width == pytest.approx(12 * 0.08)
    assert tip.height == pytest.approx(6 * 0.08)
    if 'bounds' in content:
        rendered = scene._source_view_from_bounds_px(source, content['bounds'])
    result = scene.style.export
    assert 'elementProminence' not in result
    for basis in ('frame', 'reference', 'output', 'ggb', 'ignored'):
        other = {**content, 'decoration_scale_source': basis}
        assert static_export_dict(source, style_reference=scene.style_config.reference,
                                  content=other, reference=reference, export=export,
                                  rendered_view=rendered) == result


def test_fit_view_keeps_world_per_style_px_on_every_measurement(monkeypatch):
    scene = _framed_scene()
    scene.applyStyle(content={'world_per_style_px': 0.08})
    measure = scene._rendered_bounds_source_view
    densities, crops = [], []

    def measure_crop(*args, **kwargs):
        densities.append(scene.style.export['ptUnit_style'])
        crop = measure(*args, **kwargs)
        crops.append([crop[key] for key in ('ptWidth', 'ptHeight', 'ptXZero', 'ptYZero')])
        return crop

    monkeypatch.setattr(scene, '_rendered_bounds_source_view', measure_crop)
    scene.fitView(480, 360, passes=3)

    assert densities == pytest.approx([12.5] * 3)
    for crop in crops[1:]:
        assert crop == pytest.approx(crops[0])
    assert scene.style.export['ptUnit_style'] == pytest.approx(12.5)
    scene.applyStyle(content={'world_per_style_px': None})
    scene.fitView(480, 360)
    assert scene.style.export['ptUnit_style'] != pytest.approx(12.5)


def test_world_per_style_px_source_clip_is_independent_of_camera_aspect():
    from manim import tempconfig

    crops = []
    for width, height in ((1200, 600), (600, 1200)):
        with tempconfig({'pixel_width': width, 'pixel_height': height}):
            scene = _framed_scene()
            scene.putCode("line = Line(A, C)\n")
            scene.applyStyle(content={'source': 'rendered_bounds', 'infinite_policy': 'clip',
                                      'world_per_style_px': 0.06}, export={'size': [width, height]})
            crops.append([scene.style.export[k] for k in (
                'sourceLeftPx', 'sourceTopPx', 'sourceRightPx', 'sourceBottomPx')])
    assert crops[0] == pytest.approx(crops[1])


def test_world_per_style_px_refreshes_existing_mobjects_after_label_placement():
    scene = _framed_scene()
    scene.element('A').style.update(size_px=10, label_visible=True)
    scene.updateAllGeometry()
    style = {'overlay': {'label_placement': {'enabled': True}}}
    scene.applyStyle(style=style, content={'source': 'rendered_bounds', 'world_per_style_px': 0.08})
    point = scene.mobject('A')[0]
    assert point.width == pytest.approx(0.8)


@pytest.mark.parametrize('content', [{}, {'world_per_style_px': None}])
def test_omitting_world_per_style_px_clears_the_previous_measure(content, monkeypatch):
    scene = _framed_scene()
    scene.applyStyle(content={'world_per_style_px': 0.08}, export={'size': [960, 720]})
    nominal = scene.style.export['ptUnit'] / scene.style.export['exportScale']
    measure = scene._rendered_bounds_source_view
    densities = []

    def measure_crop(*args, **kwargs):
        densities.append(scene.style.export['ptUnit_style'])
        return measure(*args, **kwargs)

    monkeypatch.setattr(scene, '_rendered_bounds_source_view', measure_crop)
    scene.applyStyle(content={**content, 'source': 'rendered_bounds'})
    assert densities == pytest.approx([nominal])
