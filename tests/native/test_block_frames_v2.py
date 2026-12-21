"""Compare projected block geometry with actual media, including clipped ink."""
import io
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from animageo import native
from animageo.native.text_block import drawing_glyphs, layout_ink

pytest.importorskip('manim')
pytestmark = pytest.mark.manim


def _document(number):
    root = Path(native.__file__).parent / 'parity/v1/text_blocks'
    return json.loads((root / f'text_block_v2_{number:02d}.json').read_text(encoding='utf-8'))['document']


def _ink(image):
    # The standalone editor paths have a transparent background.
    result = Image.new('RGBA', image.size, 'white')
    result.alpha_composite(image.convert('RGBA'))
    return np.asarray(result.convert('L')) < 150


def _bounds(mask):
    y, x = np.where(mask)
    assert len(x) > 100
    return np.array([x.min(), y.min(), x.max() + 1, y.max() + 1])


@pytest.mark.parametrize('number', [5, 18, 19])
def test_editor_paths_reproduce_the_rendered_block(tmp_path, number):
    cairosvg = pytest.importorskip('cairosvg')
    out = tmp_path / 'sample.png'
    doc = _document(number)
    report = native.render(doc, fmt='png', out=out).report
    canvas = report['canvas']
    block = report['elements']['t']['textBlock']
    layout = block['layout']
    assert bool(layout['warnings']) == (number in (18, 19))
    args = doc['operations']['op_t']['args']
    assert layout == native.layout_text_block(
        **{k: v['value'] for k, v in args.items() if k != 'anchor'},
        text_style=doc['appearance']['t']['overrides'])
    unit = canvas['unit']
    em = unit * block['emToWorld']
    x = canvas['origin'][0] + block['origin'][0] * unit
    y = canvas['origin'][1] - block['origin'][1] * unit
    paths = native.text_block_glyph_paths({g['code'] for line in layout['lines'] for g in drawing_glyphs(line)})
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{canvas["width"]}" height="{canvas["height"]}">',
           f'<g transform="translate({x} {y}) scale({em})">']
    for line in layout['lines']:
        for g in drawing_glyphs(line):
            dx, dy = line['x'] + g['x'], line['baseline'] + g['y']
            svg.append(f'<path transform="translate({dx} {dy}) scale({g["scaleX"]} {g["scaleY"]})" '
                       f'd="{paths[str(g["code"])]}"/>')
    svg.append('</g></svg>')
    overlay = cairosvg.svg2png(bytestring=''.join(svg).encode())
    screen = _ink(Image.open(io.BytesIO(overlay)))
    actual = _ink(Image.open(out))
    assert abs(_bounds(screen) - _bounds(actual)).max() <= 1
    assert np.count_nonzero(screen ^ actual) < actual.sum() * .04
    projected = np.array([x, y, x, y]) + em * np.array(layout_ink(layout))
    assert abs(projected - _bounds(actual)).max() <= 1.5


def test_clipping_and_overlap_in_png_and_compiled_tex(tmp_path):
    from tests.native.conftest import DocBuilder

    if not all(shutil.which(tool) for tool in ('pdflatex', 'pdftocairo')):
        pytest.skip('pdflatex and pdftocairo required')
    builder = DocBuilder()
    builder.doc = _document(6)
    doc = builder.free('B', -8.2, 5.8).doc
    doc['inputs']['A']['value'] = [-9.35, 6.1]
    doc['appearance']['t']['overrides'].update(label_color='#FF0000', z_index=0)
    doc['appearance']['B'] = {
        'overrides': {'stroke': '#00FF00', 'fill': '#00FF00', 'size_px': 60, 'fill_opacity': 1, 'z_index': 25},
        'label': {'mode': 'none'}, 'visible': False,
    }
    native.render(doc, fmt='png', out=tmp_path / 'uncovered.png')
    doc['appearance']['B']['visible'] = True
    result = native.render(doc, fmt='png', out=tmp_path / 'frame.png')
    assert max(result.report['elements']['t']['box'][:2]) < 0
    native.render(doc, fmt='tex', out=tmp_path / 'frame.tex')
    for command in (['pdflatex', '-no-shell-escape', '-interaction=nonstopmode', '-halt-on-error', 'frame.tex'],
                    ['pdftocairo', '-png', '-r', '96', '-singlefile', 'frame.pdf', 'compiled']):
        subprocess.run(command, cwd=tmp_path, check=True, timeout=45, capture_output=True)

    def red(name):
        rgb = np.asarray(Image.open(tmp_path / (name + '.png')).convert('RGB'))
        return (rgb[..., 0] > 150) & (rgb[..., 1] < 100) & (rgb[..., 2] < 100)

    png, pdf = red('frame'), red('compiled')
    assert red('uncovered').sum() > png.sum() + 80
    assert abs(_bounds(png) - _bounds(pdf)).max() <= 1
    assert abs(png.sum() - pdf.sum()) < .10 * png.sum()


def test_moving_block_matches_the_actual_video_frames():
    from tests.native.test_native_frame_equals_video import _assert_frames

    timeline = {'version': 2, 'keyframes': [{'t': 0}, {'t': 1, 'values': {'A': [-5.25, 3]}}]}
    _assert_frames(_document(5), timeline, [0, 2, 5, 9])
