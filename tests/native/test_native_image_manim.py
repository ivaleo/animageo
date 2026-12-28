"""Embedded PNGs read only from the checked document, in static and moving scenes."""
import json
import xml.etree.ElementTree as ET

import pytest

pytest.importorskip('manim')
pytestmark = pytest.mark.manim

from PIL import Image  # noqa: E402

from animageo import native  # noqa: E402
from tests.native.conftest import point_input  # noqa: E402
from tests.native.test_native_image import image_doc  # noqa: E402

ROTATE = {'version': 2, 'keyframes': [
    {'t': 0, 'values': {'A': [-1., -1.], 'B': [1., -1.]}},
    {'t': 1, 'values': {'A': [1., -1.], 'B': [1., 1.]}, 'easing': 'linear'},
]}


def read_colors(file):
    with Image.open(file) as raw:
        image = raw.convert('RGB')
    w, h = image.size
    return [image.getpixel((round(w*x/8), round(h*y/8))) for y in (3, 5) for x in (3, 5)]


def test_svg_contains_only_an_embedded_image_with_geometry_report_and_paint(tmp_path):
    doc = image_doc()
    path = tmp_path / 'colored.svg'
    result = native.render(doc, out=path)
    elements = list(ET.parse(path).iter('{http://www.w3.org/2000/svg}image'))
    assert len(elements) == 1
    assert elements[0].get('{http://www.w3.org/1999/xlink}href').startswith('data:image/png;base64,')
    item = result.report['elements']['I']
    assert item['label'] is None
    assert item['box'] == pytest.approx([200, 200, 600, 600])
    paint = native.resolve_paint(doc)
    layer = paint['elements']['I']
    assert layer['drawn'] and 0 <= layer['z'] < .01
    assert 'stroke' not in layer and 'fill' not in layer
    assert doc['appearance']['I']['png'] not in json.dumps([paint, result.report])


@pytest.mark.parametrize('video', [None, {'quality': 'low'}])
def test_pixels_in_world_orientation_bottom_left_is_a_and_alpha_survives_rotation(tmp_path, video):
    doc = image_doc()
    start, end = tmp_path / 'start.png', tmp_path / 'end.png'
    native.render(doc, fmt='png', out=start, video=video)
    native.render(doc, fmt='png', out=end, video=video, timeline=ROTATE, t=1)
    red, green, blue, background = read_colors(start)
    assert red[0] > 240 and max(red[1:]) < 15
    assert green[1] > 240 and max(green[::2]) < 15
    assert blue[2] > 240 and max(blue[:2]) < 15
    assert min(background) > 225
    for actual, expected in zip(read_colors(end), (green, background, red, blue)):
        assert actual == pytest.approx(expected, abs=5)


def test_disappearance_recovery_and_hidden_image(tmp_path):
    doc = image_doc()
    out = tmp_path / 'frame.svg'
    lost = native.render(doc, out=out, inputs={'B': point_input(-1., -1.)}).report
    assert lost['elements']['I']['box'] is None and '<image' not in out.read_text()
    assert native.render(doc, out=out).report['elements']['I']['box'] is not None
    doc['appearance']['I']['visible'] = False
    assert native.render(doc, out=out).report['elements']['I']['box'] is None
    assert '<image' not in out.read_text()


@pytest.mark.parametrize('fmt,magic', [('pdf', b'%PDF'), ('eps', b'%!PS')])
def test_print_formats_with_inline_image(tmp_path, fmt, magic):
    out = tmp_path / ('print.'+fmt)
    assert native.render(image_doc(), fmt=fmt, out=out).report['elements']['I']['box']
    assert out.read_bytes().startswith(magic)


@pytest.mark.parametrize('fmt', ['tex', 'tikz'])
def test_tex_exports_reject_required_external_files_before_writing(tmp_path, fmt):
    out = tmp_path / 'illustration.tex'
    with pytest.raises(ValueError, match='image.by_corners'):
        native.render(image_doc(), fmt=fmt, out=out)
    assert not out.exists()


def test_recheck_payload_after_loading_before_the_render_backend_sees_it(tmp_path):
    doc = native.load(image_doc())
    doc.data['appearance']['I']['png'] = 'bad'
    with pytest.raises(ValueError, match='PNG'):
        native.render(doc, out=tmp_path / 'invalid.svg')


def test_layers_between_view_fills_and_strokes_and_foreground_override(tmp_path):
    from tests.native.conftest import DocBuilder

    doc = image_doc()
    b = DocBuilder()
    b.doc = doc
    b.free('C', -1., 1.).free('D', 1., 1.).polygon('P', 'A', 'B', 'D', 'C').segment('S', 'C', 'B')
    doc['viewDefaults'].update(axes={'show': True}, grid={'kind': 'major_minor'})
    doc['appearance'].update(C={'visible': False}, D={'visible': False},
                             P={'label': {'mode': 'none'}, 'overrides': {
                                 'fill': '#FF00FF', 'fill_opacity': 1.}},
                             S={'label': {'mode': 'none'}, 'overrides': {
                                 'stroke': '#000000', 'stroke_width_px': 8.}})
    parts = native.resolve_paint(doc)['partOrder']
    assert [p['id'] for p in parts][:6] == ['@view.minor', '@view.major', '@view.axes', '@view.labels', 'I', 'P']
    assert parts[4]['part'] == 'body' and parts[5]['part'] == 'fill'
    assert parts[-1]['id'] == 'S'
    path = tmp_path / 'layers.png'
    native.render(doc, out=path, fmt='png')
    assert read_colors(path)[:2] == [(0, 0, 0), (255, 0, 255)]
    doc['appearance']['I']['overrides'] = {'z_index': 100}
    assert native.resolve_paint(doc)['partOrder'][-1] == {'id': 'I', 'part': 'body'}
    native.render(doc, out=path, fmt='png')
    assert read_colors(path)[:2] == [(255, 0, 0), (0, 255, 0)]


def test_scene_tikz_has_the_same_format_check_as_native_render(tmp_path):
    from animageo import AnimaGeoScene
    scene = AnimaGeoScene()
    scene.loadDocument(image_doc())
    with pytest.raises(ValueError, match='image.by_corners'):
        scene.exportTikZ(tmp_path / 'image.tex')


@pytest.mark.slow
def test_encoded_mp4_rotates_pixels_including_recovery_after_a_zero_width_frame(tmp_path):
    import shutil
    if not shutil.which('ffmpeg'):
        pytest.skip('ffmpeg is not installed')
    av = pytest.importorskip('av')
    movie = tmp_path / 'anchors.mp4'
    timeline = {'version': 2, 'keyframes': [
        ROTATE['keyframes'][0],
        {'t': .5, 'values': {'A': [0., 0.], 'B': [0., 0.]}, 'easing': 'linear'},
        ROTATE['keyframes'][1], {'t': 1.5, 'values': {}},
    ]}
    native.render(image_doc(), out=movie, fmt='mp4', timeline=timeline, video={'fps': 4, 'quality': 'low'})
    with av.open(str(movie)) as source:
        samples = [f.to_image().convert('RGB').getpixel((3*f.width//8, 3*f.height//8))
                   for f in source.decode(video=0)]
    assert samples[0] == pytest.approx((255, 0, 0), abs=15)
    assert samples[2] == pytest.approx((255, 255, 255), abs=15)
    assert samples[4] == pytest.approx((0, 255, 0), abs=15)


def test_extreme_output_size_is_rejected_before_creating_a_video_frame(tmp_path):
    with pytest.raises(ValueError, match='image.by_corners: scene raster limit'):
        native.render(image_doc(), fmt='png', out=tmp_path / 'oversize.png',
                      export_layout={'export': {'ptWidth': 17000, 'ptHeight': 40}}, video={'quality': 'low'})


@pytest.mark.parametrize('export', [
    {'ptWidth': 2622, 'ptHeight': 100},
    {'ptWidth': 10**330, 'ptHeight': 100},
    {'ptWidth': 100, 'ptHeight': 2622},
    {'size': [1310, 1311]},
    {'size': {'width': 1311, 'height': 1310}},
])
def test_eps_checks_the_full_transparency_fallback_before_scene_creation(tmp_path, monkeypatch, export):
    from animageo.native import rendering

    out = tmp_path / 'oversize.eps'
    monkeypatch.setattr(rendering, '_import_scene', lambda: pytest.fail('oversized EPS reached the renderer'))
    with pytest.raises(ValueError, match='image.by_corners: scene raster limit'):
        native.render(image_doc(), fmt='eps', out=out, export_layout={'export': export})
    assert not out.exists()


def test_direct_eps_export_checks_the_actual_frame_and_its_requested_dpi(tmp_path, monkeypatch):
    from animageo import AnimaGeoScene
    from animageo import animageo as scene_module

    scene = AnimaGeoScene()
    scene.loadDocument(image_doc())
    out = tmp_path / 'direct.eps'

    def reject_surface(*args, **kwargs):
        pytest.fail('oversized EPS reached Cairo')

    monkeypatch.setattr(scene_module, '_get_cairo_context', reject_surface)
    with pytest.raises(ValueError, match='image.by_corners: scene raster limit'):
        scene.exportEPS(out, dpi=24.)
    assert not out.exists()


def test_eps_rounds_to_whole_points_before_rounding_to_fallback_pixels(monkeypatch):
    from animageo.native import rendering

    checked = []
    monkeypatch.setattr(rendering, '_check_scene_bitmap', lambda w, h, op: checked.append((w, h)))
    rendering._check_eps_bitmap(480, 398, 'image.by_corners')
    rendering._check_eps_bitmap(2621, 1310, 'image.by_corners')
    assert checked == [(1500, 1246), (8192, 4096)]
