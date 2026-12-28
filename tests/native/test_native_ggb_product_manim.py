"""Fitting the display path of an unbounded curve in drawings and video."""
import shutil

import pytest

pytest.importorskip('manim')
pytestmark = pytest.mark.manim

from animageo import native  # noqa: E402
from tests.native.test_native_ggb_product import product_doc  # noqa: E402


FIT = {'content': {'source': 'rendered_bounds', 'padding': 5.}}


def drawing(bounds=(-8., -6., 8., 6.)):
    doc = product_doc(bounds=bounds)
    doc['appearance'] = {e: {'visible': e == 'L', 'label': {'mode': 'none'}} for e in doc['elements']}
    return doc


def test_clipped_mesh_fits_the_view_even_when_neither_branch_is_visible(tmp_path):
    path = tmp_path / 'curve.svg'
    report = native.render(drawing(), out=path, export_layout=FIT).report
    assert report['canvas']['unit'] > 20.
    x0, y0, x1, y1 = report['elements']['L']['box']
    assert max(x1-x0, y1-y0) > 400
    assert x0 >= -1. and y0 >= -1.
    assert x1 <= report['canvas']['width']+1 and y1 <= report['canvas']['height']+1
    hidden = native.render(drawing((200., 200., 216., 212.)), out=path).report
    assert hidden['elements']['L']['box'] is None
    assert hidden['elements']['Q']['state'] == 'defined'


def test_auto_fit_video_keeps_the_open_branch_visible_across_a_degeneracy(tmp_path):
    if not shutil.which('ffmpeg'):
        pytest.skip('ffmpeg is not installed')
    av = pytest.importorskip('av')
    from PIL import ImageChops

    movie = tmp_path / 'curve.mp4'
    timeline = {'version': 2, 'keyframes': [
        {'t': 0., 'values': {'D': [0., -5.]}},
        {'t': .5, 'values': {'D': [5., 0.]}, 'easing': 'linear'},
        {'t': 1., 'values': {'D': [0., -5.]}, 'easing': 'linear'},
        {'t': 1.5, 'values': {}},
    ]}
    native.render(drawing(), out=movie, fmt='mp4', timeline=timeline, export_layout=FIT,
                  video={'fps': 4, 'quality': 'low'})
    with av.open(str(movie)) as stream:
        masks = [ImageChops.invert(f.to_image().convert('L')).point(lambda v: 255 if v > 48 else 0)
                 for f in stream.decode(video=0)]
    assert masks[2].getbbox() is None
    for mask in (masks[0], masks[4]):
        x0, y0, x1, y1 = mask.getbbox()
        assert max((x1-x0)/mask.width, (y1-y0)/mask.height) > .65


WIDE = {'export': {'size': {'width': 800, 'height': 400}, 'fit': 'contain',
                   'ptWidth': 800, 'ptHeight': 400}}


def wide_drawing():
    return drawing((-2., -2., 2., 2.))


def test_explicit_wide_canvas_draws_to_the_new_edge_without_changing_the_kernel(tmp_path):
    doc = wide_drawing()
    original = native.evaluate(doc).elements
    path = tmp_path / 'wide.svg'
    report = native.render(doc, out=path, export_layout=WIDE).report
    assert report['canvas'] == {'width': 800, 'height': 400, 'unit': 100., 'origin': [400., 200.]}
    assert report['elements']['L']['box'][2] == pytest.approx(800., abs=.1)
    assert max(xy[0] for xy in original['L']['value']['points'] if xy) <= 2.
    assert native.evaluate(doc).elements == original


def test_fitting_measures_the_source_window_then_draws_the_final_window(tmp_path):
    layout = {**FIT, **WIDE}
    report = native.render(wide_drawing(), out=tmp_path / 'fitted.svg', export_layout=layout).report
    # A four-unit source height in 400px, less 5px on either side. The
    # centre follows the original clipped branch, *before* fitting.
    assert report['canvas']['unit'] == pytest.approx(390 / 4)
    assert report['canvas']['origin'] == pytest.approx([389.476646, 200.])
    assert report['elements']['L']['box'][2] == pytest.approx(800., abs=.1)


def test_tikz_uses_the_final_frame_for_the_drawn_coordinates(tmp_path):
    path = tmp_path / 'wide.tikz'
    native.render(wide_drawing(), out=path, fmt='tikz', export_layout=WIDE)
    text = path.read_text(encoding='utf-8')
    assert r'\clip (-4,-2) rectangle (4,2)' in text
    assert 'plot coordinates {(4,' in text


def _right_edge(image):
    from PIL import ImageChops
    mask = ImageChops.invert(image.convert('L')).point(lambda v: 255 if v > 32 else 0)
    box = mask.getbbox()
    return box[2] / mask.width if box else 0.


@pytest.mark.parametrize('video', [None, {'quality': 'low'}])
def test_static_and_video_png_reach_past_the_saved_window(tmp_path, video):
    from PIL import Image

    path = tmp_path / 'wide.png'
    native.render(wide_drawing(), out=path, fmt='png', export_layout=WIDE, video=video)
    with Image.open(path) as image:
        assert _right_edge(image) >= .99


def test_explicit_video_window_redraws_the_curve_when_anchors_move(tmp_path):
    if not shutil.which('ffmpeg'):
        pytest.skip('ffmpeg is not installed')
    av = pytest.importorskip('av')
    movie = tmp_path / 'wide.mp4'
    doc = wide_drawing()
    initial = {name: doc['inputs'][name]['value'] for name in 'ABCD'}
    moved = {name: [x+.125, y] for name, (x, y) in initial.items()}
    timeline = {'version': 2, 'keyframes': [
        {'t': 0., 'values': initial},
        {'t': 1., 'values': moved, 'easing': 'linear'},
        {'t': 1.5, 'values': initial, 'easing': 'linear'},
    ]}
    native.render(doc, out=movie, fmt='mp4', timeline=timeline, export_layout=WIDE,
                  video={'fps': 4, 'quality': 'low'})
    with av.open(str(movie)) as stream:
        edges = [_right_edge(f.to_image()) for f in stream.decode(video=0)]
    assert len(edges) >= 5 and min(edges) >= .99


def test_zooming_out_redraws_an_otherwise_stationary_branch_in_video_and_stills(tmp_path):
    if not shutil.which('ffmpeg'):
        pytest.skip('ffmpeg is not installed')
    av = pytest.importorskip('av')
    from PIL import Image

    doc = wide_drawing()
    movie = tmp_path / 'zoom.mp4'
    frame = tmp_path / 'zoom.png'
    timeline = {'version': 2, 'keyframes': [
        {'t': 0., 'values': {'@camera': {'center': [0., 0.], 'width': 4.}}},
        {'t': 1., 'values': {'@camera': {'center': [0., 0.], 'width': 8.}}, 'easing': 'linear'},
        {'t': 1.5, 'values': {}},
    ]}
    video = {'fps': 4, 'quality': 'low'}
    native.render(doc, out=movie, fmt='mp4', timeline=timeline, video=video)
    with av.open(str(movie)) as stream:
        edges = [_right_edge(f.to_image()) for f in stream.decode(video=0)]
    native.render(doc, out=frame, fmt='png', timeline=timeline, video=video, t=.75)
    with Image.open(frame) as image:
        assert _right_edge(image) >= .99
    assert len(edges) >= 5 and min(edges) >= .99


@pytest.mark.parametrize('video', [None, {'quality': 'low'}])
def test_coarse_segments_of_a_continuous_branch_reach_the_same_pixel_columns(tmp_path, video):
    from PIL import Image, ImageChops

    doc = drawing((-8., -8., 8., 8.))
    path = tmp_path / 'continuous.png'
    native.render(doc, out=path, fmt='png', export_layout=WIDE, video=video)
    with Image.open(path) as image:
        mask = ImageChops.invert(image.convert('L')).point(lambda x: 255 if x > 24 else 0)
        # The right arc spans x=13..15 in the final window [-16, 16].
        # One long chord used to leave a gap between two visible pixels.
        columns, _ = mask.getprojection()
        assert all(columns[round(29*image.width/32):round(31*image.width/32)])


def test_oval_seek_and_video_use_the_short_arc_through_zero(tmp_path):
    import math

    from tests.native.test_native_frame_equals_video import FPS, _psnr, _video_frames
    from tests.native.test_native_ggb_product import phase_track

    doc = product_doc(1, bounds=(-20., -15., 20., 15.))
    doc['appearance'] = {e: {'visible': e == 'Q', 'label': {'mode': 'none'}} for e in doc['elements']}
    track = phase_track(6.2, .1)
    middle = (6.2 + .1 + math.tau) / 2
    hold = phase_track(middle, middle)
    expected = native.render(doc, out=tmp_path / 'fixed.svg', timeline=hold, t=.5).report
    actual = native.render(doc, out=tmp_path / 'seek.svg', timeline=track, t=.5).report
    assert actual['elements']['Q']['box'] == expected['elements']['Q']['box']
    i = FPS // 2
    moving, _, _ = _video_frames(doc, track, {i})
    frozen, _, _ = _video_frames(doc, hold, {i})
    assert frozen[i][:, :, :3].min() < 200
    assert _psnr(moving[i], frozen[i]) >= 60
