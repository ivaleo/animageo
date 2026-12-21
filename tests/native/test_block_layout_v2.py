"""Mixed lines, source ranges and ink in the text-block/v2 artifact."""
import copy
import json
import subprocess

import pytest

from animageo import native
from animageo.native.canonical import sha256_of
from animageo.native.labels.block_fonts import RULE, glyph_slot
from animageo.native.text_block import drawing_glyphs, layout_ink
from tests.native.test_block_content_v2 import block


def text(source, **params):
    return {'kind': 'text', 'text': source, **params}


def math(latex, display=False, **params):
    return {'kind': 'display_math' if display else 'inline_math', 'latex': latex, **params}


def test_editor_fragments_and_style_metrics(monkeypatch):
    def no_external(*args, **kwargs):
        pytest.fail('layout must not launch a renderer')

    monkeypatch.setattr(subprocess, 'run', no_external)
    content = block(text('Ш'), text('Ш', bold=True), text('Ш', italic=True),
                    text('Ш', italic=True, bold=True, size=2), math(r'\frac12+\sqrt9'))
    old = copy.deepcopy(content)
    layout = native.layout_text_block(content, 30, align='center')
    assert layout['format'] == 'animageo-text-block-layout/v2'
    assert layout['hash'] == sha256_of({k: v for k, v in layout.items() if k != 'hash'})
    assert layout['contentHash'] == sha256_of(content)
    assert layout['metricsVersion'].startswith('sha256:')
    assert json.loads(json.dumps(layout)) == layout
    assert content == old
    line, = layout['lines']
    assert [glyph_slot(g['code'])[0] for g in line['glyphs'][:4]] == [
        'larm1000', 'labx1000', 'lati1000', 'labi1000']
    assert [g['scaleX'] for g in line['glyphs'][:4]] == [1, 1, 1, 2]
    assert [f['runIndex'] for f in line['fragments']] == list(range(5))
    assert [f['paragraphIndex'] for f in line['fragments']] == [0] * 5
    assert all(f['baseline'] == line['baseline'] for f in line['fragments'])
    assert sum(g['code'] == RULE for g in line['glyphs']) >= 2
    assert all(g['scaleY'] > 0 and g['scaleX'] > 0 for g in line['glyphs'])
    assert line['x'] > 0
    for frag in line['fragments']:
        a, b, c, d = frag['bounds']
        x, y, u, v = frag['ink']
        assert a <= x < u <= c and b <= y < v <= d
        assert b <= line['baseline'] <= d
    assert min(f['ink'][0] for f in line['fragments']) == pytest.approx(layout_ink(layout)[0])
    assert max(f['ink'][2] for f in line['fragments']) == pytest.approx(layout_ink(layout)[2])


def test_boundaries_empty_paragraphs_and_display_flow():
    content = block({'kind': 'break'}, text('Дано'), {'kind': 'break'}, math('a', True),
                    {'kind': 'break'}, math('b', True), math('c', True), text('Ответ'), {'kind': 'break'})
    content['paragraphs'] += [{'runs': []}, {'runs': [text('и ещё')]}]
    layout = native.layout_text_block(content)
    assert [line['text'] for line in layout['lines']] == ['', 'Дано', 'a', 'b', 'c', 'Ответ', '', '', 'и ещё']
    assert [line['paragraphIndex'] for line in layout['lines']] == [0] * 7 + [1, 2]
    seen = [f for line in layout['lines'] for f in line['fragments'] if f['paragraphIndex'] == 0]
    assert [f['runIndex'] for f in seen] == list(range(9))
    for frag in seen:
        if frag['kind'] == 'break':
            assert frag['ink'] is None and frag['end'] - frag['start'] == 1
    assert not layout['warnings']


def test_wrap_and_selection_are_in_source_coordinates():
    source = 'е\u0301' * 140
    content = block(text('Текст '), text(source, size=1.4), math('x+1'), text(' ответ'))
    layout = native.layout_text_block(content, widthEm=5)
    assert len(layout['lines']) > 5
    fragments = [f for line in layout['lines'] for f in line['fragments']]
    chunks = [f for f in fragments if f['runIndex'] == 1]
    assert ''.join(source[f['start']:f['end']] for f in chunks) == source
    assert all(f['start'] % 2 == f['end'] % 2 == 0 for f in chunks)
    assert sum(f['kind'] == 'inline_math' for f in fragments) == 1
    assert all(line['width'] <= 5 + 1e-8 for line in layout['lines'])
    assert ''.join(line['text'] for line in layout['lines']) == native.text_block_plain_text(content)


@pytest.mark.parametrize('align,factor', [('left', 0), ('center', 0.5), ('right', 1)])
def test_formula_overflow_and_baselines(align, factor):
    formula = r'\frac{a+\sqrt{1+\frac12}}{1-\frac{1}{y}}+x_1+x_2+x_3'
    content = block(text('Условие'), math(formula, True, size=2), text('Ответ'))
    layout = native.layout_text_block(content, widthEm=4, align=align)
    warning, = layout['warnings']
    line, = [row for row in layout['lines'] if row['text'] == formula]
    assert warning == dict(code='formula_too_wide', paragraphIndex=0, runIndex=1,
                           width=line['width'], widthEm=4)
    assert line['x'] == pytest.approx((4 - line['width']) * factor)
    assert layout_ink(layout)[2] - layout_ink(layout)[0] > 4
    for above, below in zip(layout['lines'], layout['lines'][1:]):
        assert above['baseline'] + above['descent'] < below['baseline'] - below['ascent']
    for row in layout['lines']:
        for g in drawing_glyphs(row):
            assert -row['ascent'] - 1e-9 <= g['ink'][1] < g['ink'][3] <= row['descent'] + 1e-9
    assert 0 <= layout_ink(layout)[1] <= layout_ink(layout)[3] <= layout['height'] + 1e-9


def test_cache_identity_and_style_independence():
    original = block(text('Размер '), math('a^2', size=0.9))
    changed = block(text('Размер ', bold=True), math('a^2', size=0.9))
    layouts = [native.layout_text_block(original), native.layout_text_block(original, widthEm=15),
               native.layout_text_block(original, size=2), native.layout_text_block(original, align='right'),
               native.layout_text_block(original, text_style={'font_size_px': 32}),
               native.layout_text_block(changed), native.layout_text_block(block(text('Размер '), math('a^{2}', size=0.9)))]
    assert len({d['hash'] for d in layouts}) == len(layouts)
    assert layouts[0]['lines'] == layouts[2]['lines'] == layouts[4]['lines']
    assert native.layout_text_block(original) == layouts[0]
    layouts[0]['lines'][0]['glyphs'][0]['x'] = -99
    assert native.layout_text_block(original)['lines'][0]['glyphs'][0]['x'] == 0


def test_unsupported_prose_has_run_and_source_offset():
    with pytest.raises(native.TextBlockError) as exc:
        native.layout_text_block(block(math('x'), text('Да 中')))
    detail = exc.value.to_dict()
    assert detail['code'] == 'unsupported_glyph' and detail['index'] == 3
    assert detail['path'] == '/paragraphs/0/runs/1/text'


def test_glyph_deduplication_includes_both_scales():
    from animageo.native.labels.block_fonts import rule
    short, long = rule(0, 0, 1, 0.1), rule(0, 0, 2, 0.1)
    assert list(drawing_glyphs({'glyphs': [short, long, short]})) == [short, long]


def test_inline_overflow_and_hanging_separator():
    content = block(math('x' * 18), text(' '), math('1'), text(' ' * 30))
    layout = native.layout_text_block(content, widthEm=4, align='right')
    first, second = layout['lines']
    assert first['width'] == pytest.approx(layout['warnings'][0]['width'])
    assert first['text'].endswith(' ') and first['x'] < 0
    assert second['width'] == 4 and second['x'] == 0


def test_actual_formula_work_counts_towards_scene_limit_even_when_hidden(monkeypatch):
    from animageo.native import text_block as tb
    from tests.native.test_native_text_block import block_doc

    doc = block_doc()
    doc['operationRegistryVersion'] = '1.16'
    doc['appearance'] = {'t': {'visible': False}}
    doc['operations']['op_t']['args']['content']['value'] = block(math(r'\frac12'))
    loaded = native.load(doc)
    # Two digits and a rule. The spelling of the command has different length.
    monkeypatch.setattr(tb, 'MAX_SCENE_GLYPHS', 3)
    tb.check_render_budget(loaded, {'op_t'})
    monkeypatch.setattr(tb, 'MAX_SCENE_GLYPHS', 2)
    with pytest.raises(ValueError, match='glyphs'):
        tb.check_render_budget(loaded, {'op_t'})
    monkeypatch.setattr(tb, 'MAX_SCENE_GLYPHS', 10)
    monkeypatch.setattr(tb, 'MAX_SCENE_OUTLINE_POINTS', 1)
    with pytest.raises(ValueError, match='outline points'):
        tb.check_render_budget(loaded, {'op_t'})


def test_legacy_budget_still_reports_the_first_limit_crossed(monkeypatch):
    from animageo.native import text_block
    from tests.native.test_native_text_block import block_doc

    monkeypatch.setattr(text_block, 'MAX_SCENE_GLYPHS', 2)
    monkeypatch.setattr(text_block, 'MAX_SCENE_OUTLINE_POINTS', 10)
    with pytest.raises(ValueError, match='outline points'):
        text_block.check_render_budget(native.load(block_doc('abc')), {'op_t'})
