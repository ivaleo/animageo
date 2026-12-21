"""The SVG, TikZ and editor paths consume the same structured block glyphs."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from animageo import native
from animageo.native.labels.block_fonts import RULE
from animageo.native.text_block import drawing_glyphs
from tests.native.test_block_content_v2 import block
from tests.native.test_block_layout_v2 import text, math
from tests.native.test_native_text_block import block_doc


def rich_doc(**params):
    doc = block_doc(widthEm=19, **params)
    doc['operationRegistryVersion'] = '1.16'
    doc['appearance'] = {'A': {'visible': False}}
    doc['operations']['op_t']['args']['content']['value'] = block(
        text('Дано − '), math(r'\frac12+\sqrt9'), text(' см', italic=True),
        {'kind': 'break'}, text('Ёжик', bold=True), text(' Ответ ', bold=True, italic=True, size=1.25),
        math(r'\left(\frac{1+\sqrt{x}}{1-\frac{1}{y}}\right)^2', True, size=1.5))
    return doc


def test_glyph_code_filter_needs_no_renderer(monkeypatch):
    def fail(*args, **kwargs):
        pytest.fail('the public atlas code filter launched a process')

    monkeypatch.setattr(subprocess, 'run', fail)
    codes = native.text_block_glyph_codes()
    assert isinstance(codes, frozenset) and RULE in codes and 0 in codes and 276 in codes
    assert 23 not in codes and -1 not in codes and 277 not in codes
    assert native.text_block_glyph_paths([]) == {}
    for code in [True, 1.0, -1, '1', 10**6, 23, []]:
        with pytest.raises(ValueError, match='glyph'):
            native.text_block_glyph_paths([0, code])


def test_atlas_paths_match_layout_ink():
    pytest.importorskip('manim')
    doc = rich_doc()
    layout = native.layout_text_block(doc['operations']['op_t']['args']['content']['value'], 19)
    glyphs = [g for line in layout['lines'] for g in drawing_glyphs(line)]
    codes = {g['code'] for g in glyphs} | {276}
    paths = native.text_block_glyph_paths(codes)
    assert paths.keys() == set(map(str, codes))
    assert all(len(d) <= 40000 and re.fullmatch('[MC0-9. -]+', d) for d in paths.values())
    for g in glyphs:
        coords = [float(v) for v in re.findall(r'-?[0-9.]+', paths[str(g['code'])])]
        xs = [g['x'] + v * g['scaleX'] for v in coords[::2]]
        ys = [g['y'] + v * g['scaleY'] for v in coords[1::2]]
        assert [min(xs), min(ys), max(xs), max(ys)] == pytest.approx(g['ink'], abs=2e-5)


def test_tikz_and_graphics_share_structured_projection(tmp_path):
    pytest.importorskip('manim')
    doc = rich_doc(align='right')
    projections = []
    for fmt in ('svg', 'png', 'pdf', 'tex', 'tikz', 'eps'):
        result = native.render(doc, fmt=fmt, out=tmp_path / ('mixed.' + fmt))
        projections.append(result.report['elements']['t']['textBlock'])
        assert Path(result.path).stat().st_size > 120
    assert all(p == projections[0] for p in projections)
    assert projections[0]['layout']['format'] == 'animageo-text-block-layout/v2'
    source = (tmp_path / 'mixed.tex').read_text()
    assert 'labi1000' in source and 'cmex10' in source
    assert r'\frac12' not in source and 'Ёжик' not in source
    if shutil.which('pdflatex'):
        result = subprocess.run(['pdflatex', '-no-shell-escape', '-interaction=nonstopmode',
                                 '-halt-on-error', '-jobname=compiled', 'mixed.tex'],
                                cwd=tmp_path, capture_output=True, timeout=45)
        assert result.returncode == 0, result.stdout[-2000:].decode(errors='replace')
        assert b'Missing character' not in (tmp_path / 'compiled.log').read_bytes()


def test_literal_input_is_never_emitted_as_source_even_in_a_comment(tmp_path):
    pytest.importorskip('manim')
    doc = rich_doc()
    doc['operations']['op_t']['args']['content']['value'] = block(text(r'^^M\input{file} $ {0} %'))
    native.render(doc, fmt='tex', out=tmp_path / 'literal.tex')
    source = (tmp_path / 'literal.tex').read_text()
    assert '^^M' not in source and 'input{file}' not in source


def test_layout_cache_detects_in_place_edits():
    from types import SimpleNamespace
    from animageo.text_block_render import _layout

    scene = SimpleNamespace(_native_block_layouts={})
    source = dict(content=block(text('Дано')), widthEm=14, size=1, align='left')
    elem = SimpleNamespace(name='t', data=SimpleNamespace(_native_text_block=source))
    first = _layout(scene, elem, 16)
    assert _layout(scene, elem, 16) is first
    source['content']['paragraphs'][0]['runs'][0]['bold'] = True
    changed = _layout(scene, elem, 16)
    assert changed['hash'] != first['hash']
    assert _layout(scene, elem, 32)['hash'] != changed['hash']


def test_structured_blocks_do_not_enter_the_free_text_tex_queue():
    from animageo.geo.lib_elements import resolve_text_string, text_to_display_latex
    from animageo.native.kernel.bridge import build_construction

    for doc, structured in ((rich_doc(), True), (block_doc('plain'), False)):
        construction, names = build_construction(native.load(doc))
        construction.rebuild(full=True)
        obj = construction.element(names.by_id['t']).data
        source = resolve_text_string(construction, obj, 2)
        assert source == native.evaluate(doc).elements['t']['value']['text']
        # Batch TeX callers inspect every Text in the bridge. V2 has a
        # complete visual representation in the glyph atlas.
        assert text_to_display_latex(construction, obj, 2) == ('' if structured else 'plain')


@pytest.mark.parametrize('individual', [False, True])
def test_maximum_scaled_block_uses_bounded_tex_memory(tmp_path, individual):
    """A transform box per character exhausted default pdfTeX memory."""
    pytest.importorskip('manim')
    doc = rich_doc()
    args = doc['operations']['op_t']['args']
    args['widthEm']['value'] = 120
    if individual:
        runs = [text('x', size=0.5 + i / 20000) for i in range(20000)]
    else:
        runs = [text('x' * 20000, bold=True, size=0.6)]
    args['content']['value'] = block(*runs)
    doc['appearance']['t'] = {'overrides': {'font_size_px': 0.5}}
    native.render(doc, fmt='tex', out=tmp_path / 'full.tex', report=False)
    body = (tmp_path / 'full.tex').read_text()
    assert body.count(r'\char120') == 20000
    if not individual:
        assert body.count(r'\agtbscale{') <= body.count(r'\node[')
    assert max(map(len, body.splitlines())) < 1000
    if shutil.which('pdflatex'):
        result = subprocess.run(['pdflatex', '-no-shell-escape', '-interaction=nonstopmode',
                                 '-halt-on-error', 'full.tex'],
                                cwd=tmp_path, capture_output=True, timeout=45)
        assert result.returncode == 0, result.stdout[-2000:].decode(errors='replace')
