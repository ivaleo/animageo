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


@pytest.mark.parametrize('number,large_root', [(5, False), (18, False), (19, False), (5, True)])
def test_editor_paths_reproduce_the_rendered_block(tmp_path, number, large_root):
    cairosvg = pytest.importorskip('cairosvg')
    out = tmp_path / 'sample.png'
    doc = _document(number)
    if large_root:
        args = doc['operations']['op_t']['args']
        args['align']['value'] = 'left'
        args['size']['value'] = 1
        args['content']['value']['paragraphs'] = [
            {'runs': [{'kind': 'inline_math', 'latex': r'\sqrt{\frac{a}{b}}'}]}]
        doc['appearance']['t']['overrides']['font_size_px'] = 145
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
    editor = Image.open(io.BytesIO(overlay))
    rendered = Image.open(out)
    screen, actual = _ink(editor), _ink(rendered)
    if large_root:
        # There must be no white holes inside a solid root-bar joint.
        opaque = np.asarray(editor.convert('RGBA'))[..., 3] > 240
        assert not (opaque & (np.asarray(rendered.convert('L')) > 220)).any()
    assert abs(_bounds(screen) - _bounds(actual)).max() <= 1
    assert np.count_nonzero(screen ^ actual) < actual.sum() * .04
    projected = np.array([x, y, x, y]) + em * np.array(layout_ink(layout))
    assert abs(projected - _bounds(actual)).max() <= 1.5


def _compile_raster(tmp_path, name):
    for command in (['pdflatex', '-no-shell-escape', '-interaction=nonstopmode', '-halt-on-error', name + '.tex'],
                    ['pdftocairo', '-png', '-r', '96', '-singlefile', name + '.pdf', 'compiled']):
        subprocess.run(command, cwd=tmp_path, check=True, timeout=45, capture_output=True)


def _red(tmp_path, name):
    rgb = np.asarray(Image.open(tmp_path / (name + '.png')).convert('RGB'), dtype=np.int16)
    return rgb[..., 0] - rgb[..., 1] > 60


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
    _compile_raster(tmp_path, 'frame')
    png, pdf = _red(tmp_path, 'frame'), _red(tmp_path, 'compiled')
    assert _red(tmp_path, 'uncovered').sum() > png.sum() + 80
    assert abs(_bounds(png) - _bounds(pdf)).max() <= 1
    assert abs(png.sum() - pdf.sum()) < .10 * png.sum()


def test_moving_block_matches_the_actual_video_frames():
    from tests.native.test_native_frame_equals_video import _assert_frames

    timeline = {'version': 2, 'keyframes': [{'t': 0}, {'t': 1, 'values': {'A': [-5.25, 3]}}]}
    _assert_frames(_document(5), timeline, [0, 2, 5, 9])


def test_rule_winding_agrees_with_the_radical_it_touches():
    """A common fill path must preserve ink at the joint of a root and its bar."""
    from animageo.native.labels.block_fonts import RULE
    from animageo.text_block_render import _structured_outline

    doc = _document(5)
    content = doc['operations']['op_t']['args']['content']['value']
    content['paragraphs'] = [{'runs': [{'kind': 'inline_math', 'latex': r'\sqrt{\frac{a}{b}}'}]}]
    line, = native.layout_text_block(content, text_style={'font_size_px': 145})['lines']
    first = line['glyphs'][0]['code']
    assert first != RULE

    def signed_area(code):
        # Positive exterior contours, negative counters (y up).
        points = _structured_outline(code).reshape(-1, 4, 3)
        return sum(float(np.sum(start[:, 0] * end[:, 1] - start[:, 1] * end[:, 0]))
                   for start, end in zip(points.transpose(1, 0, 2), points.transpose(1, 0, 2)[1:]))

    assert signed_area(first) * signed_area(RULE) > 0


@pytest.mark.parametrize('opacity', [1, 0.45])
def test_tikz_paints_the_same_styled_halo_as_the_raster(tmp_path, opacity):
    if not all(shutil.which(tool) for tool in ('pdflatex', 'pdftocairo')):
        pytest.skip('pdflatex and pdftocairo required')
    doc = _document(9)
    doc['appearance']['t']['overrides'].update(label_halo_px=5, label_halo_color='#FF0000', label_halo_opacity=opacity)
    for fmt in ('png', 'tex'):
        native.render(doc, fmt=fmt, out=tmp_path / ('halo.' + fmt))
    _compile_raster(tmp_path, 'halo')
    png, pdf = _red(tmp_path, 'halo'), _red(tmp_path, 'compiled')
    assert png.sum() > 1000
    for name, mask in [('halo', png), ('compiled', pdf)]:
        green = np.asarray(Image.open(tmp_path / (name + '.png')).convert('RGB'))[..., 1]
        assert np.median(green[mask]) == pytest.approx(255 * (1 - opacity), abs=3)
    assert abs(png.sum() - pdf.sum()) <= .05 * png.sum()
    assert abs(_bounds(png) - _bounds(pdf)).max() <= 1
