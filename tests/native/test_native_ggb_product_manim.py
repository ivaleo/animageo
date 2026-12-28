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
