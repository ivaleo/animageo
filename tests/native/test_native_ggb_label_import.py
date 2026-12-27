"""Saved GeoGebra labels, not the native document author's defaults."""
import pytest

from animageo import native
from tests.native.ggb_synth import command, element, ggb_bytes, ggb_xml, point
from tests.native.test_native_ggb_texts import text

_NS = '42622d6c-73ae-46c8-a0d4-8e05043358fb'


def _mode(xml, mode, extra=''):
    return xml.replace('<labelMode val="0"/>', f'<labelMode val="{mode}"/>{extra}')


def _import(body, decimals=2):
    xml = ggb_xml(body).replace(b'<decimals val="2"/>', f'<decimals val="{decimals}"/>'.encode())
    doc, report = native.from_ggb(ggb_bytes(xml=xml), id_namespace=_NS)
    return doc, {row['ggb_name']: row for row in report['elements']}, report['warnings']


def _label(doc, rows, name, inputs=None):
    eid, = rows[name]['native_ids']
    return doc['appearance'][eid]['label'], native.resolve_paint(doc, inputs=inputs)['elements'][eid].get('label', {})


def _codes(warnings, name):
    return [w['code'] for w in warnings if w.get('ggb_name') == name]


def _segment(mode, extra=''):
    return (point('A', 0., 0.) + point('B', 1., 1.)
            + command('Segment', ['A', 'B'], ['s']) + _mode(element('segment', 's'), mode, extra))


@pytest.mark.parametrize('mode', [1, 2, 5, 6, 7, 8])
def test_point_value_and_other_modes_fall_back_to_name_without_warning(mode):
    doc, rows, warnings = _import(_mode(point('A', 1., 2.), mode))
    label, paint = _label(doc, rows, 'A')
    assert label == {'mode': 'name'}
    assert paint['shown'] and paint['text'] == '$A$'
    assert _codes(warnings, 'A') == []


@pytest.mark.parametrize('mode', [1, 2])
def test_circle_value_uses_the_native_output_type_and_stays_live(mode):
    body = (point('A', 0., 0.) + point('B', 1., 1.)
            + command('Circle', ['A', 'B'], ['c'])
            + _mode(element('conic', 'c', extra='<matrix A0="1" A1="1" A2="-2" A3="0" A4="0" A5="0"/>'), mode))
    doc, rows, warnings = _import(body, decimals=3)
    label, paint = _label(doc, rows, 'c')
    joining = mode == 1
    assert label == {'mode': 'name_value' if joining else 'value'}
    assert paint['text'] == ('$c = 1.414$' if joining else '$1.414$')
    inputs = {rows['B']['native_ids'][0]: {'kind': 'point', 'value': [0., 3.]}}
    assert _label(doc, rows, 'c', inputs)[1]['text'] == ('$c = 3$' if joining else '$3$')
    assert not _codes(warnings, 'c')


def test_missing_show_disables_imported_point_label_but_not_its_geometry():
    doc, rows, warnings = _import(point('A', 1., 2.).replace('<show object="true" label="true"/>', ''))
    label, paint = _label(doc, rows, 'A')
    assert label == {'mode': 'none'} and not paint['shown']
    assert native.resolve_paint(doc)['elements'][rows['A']['native_ids'][0]]['drawn']
    assert not _codes(warnings, 'A')


@pytest.mark.parametrize(('body', 'name', 'mode', 'expected', 'warns'), [
    (_segment(9, '<caption val="side"/>'), 's', 'caption', '$side = 1.414$', ['label_caption_simplified']),
    (_segment(9), 's', 'name_value', '$s = 1.414$', []),
    (_mode(point('A', 1., 2.), 9, '<caption val="vertex"/>'), 'A', 'caption', '$vertex$', []),
    (_mode(point('A', 1., 2.), 9), 'A', 'name', '$A$', []),
    (_segment(9, '<dynamicCaption val="t"/>') + text('t', '"side"', latex=False, show=False),
     's', 'caption', 'side $= 1.414$', ['label_caption_simplified']),
    (_segment(0, '<dynamicCaption val="t"/>') + text('t', '"side"', latex=False, show=False),
     's', 'name', '$s$', []),
    (_segment(3, '<dynamicCaption val="missing"/><caption val="fallback"/>'),
     's', 'caption', '$fallback$', []),
    (_segment(9, '<dynamicCaption val="A"/>'), 's', 'name_value', '$s = 1.414$', []),
    (_segment(3, r'<caption val="\frac{a}{b}"/>'), 's', 'caption', r'$\frac{a}{b}$', []),
    (_segment(3, '<dynamicCaption val="t"/>') + text('t', '"A & B # 50%"', latex=False, show=False),
     's', 'caption', r'A \& B \# 50\%', []),
])
def test_caption_and_value_fallbacks(body, name, mode, expected, warns):
    doc, rows, warnings = _import(body, decimals=3)
    label, paint = _label(doc, rows, name)
    assert label['mode'] == mode
    assert paint['shown'] and paint['text'] == expected
    assert _codes(warnings, name) == warns
    assert (rows[name]['category'], rows[name]['value_check']) == ('editable', 'passed')


@pytest.mark.parametrize(('caption', 'expected', 'warns'), [
    ('Point %n', 'Point A', []),
    ('%n: %v / %x / %y / %z', 'A: (1.234, -2) / 1.234 / -2 / 0', ['label_caption_simplified']),
    (r'$%n_{1}=%x$', r'$A_{1}=1.234$', ['label_caption_simplified']),
])
def test_static_caption_placeholders_use_saved_values(caption, expected, warns):
    body = _mode(point('A', 1.2345, -2.), 3, f'<caption val="{caption}"/>')
    doc, rows, warnings = _import(body, decimals=3)
    label, paint = _label(doc, rows, 'A')
    assert label == {'mode': 'caption', 'text': expected}
    assert paint['text'] == expected
    assert _codes(warnings, 'A') == warns
    inputs = {rows['A']['native_ids'][0]: {'kind': 'point', 'value': [6., 1.]}}
    assert _label(doc, rows, 'A', inputs)[1]['text'] == expected


def test_unavailable_placeholder_is_diagnosed_with_the_name_and_reason():
    doc, rows, warnings = _import(_segment(3, '<caption val="x = %x"/>'))
    assert _label(doc, rows, 's')[0] == {'mode': 'none'}
    warning, = [w for w in warnings if w.get('ggb_name') == 's']
    assert warning['code'] == 'label_caption_unsupported' and '%x' in warning['detail']


def test_hidden_labels_and_geotext_value_flags_do_not_warn():
    p = _mode(point('A', 1., 2., label_shown=False), 3, '<caption val="%v"/>')
    t = _mode(text('t', '"message"', latex=False), 2)
    doc, rows, warnings = _import(p + t)
    assert not _label(doc, rows, 'A')[1]['shown']
    assert not _label(doc, rows, 't')[1].get('shown')
    assert not warnings


def test_mode_nine_snapshots_the_saved_circle_not_its_rebuilt_radius():
    body = (point('A', 0., 0.) + point('B', 1., 1.)
            + command('Circle', ['A', 'B'], ['c'])
            + _mode(element('conic', 'c', extra='<matrix A0="1" A1="1" A2="-4" A3="0" A4="0" A5="0"/>'),
                    9, '<caption val="radius"/>'))
    doc, rows, warnings = _import(body, decimals=3)
    assert _label(doc, rows, 'c')[0] == {'mode': 'caption', 'text': '$radius = 2$'}
    assert _codes(warnings, 'c') == ['label_caption_simplified']


@pytest.mark.parametrize(('decimals', 'expected'), [(0, '$1$'), (3, '$1.414$'), (16, '$1.4$')])
def test_file_precision_for_live_values_is_unchanged(decimals, expected):
    doc, rows, warnings = _import(_segment(2), decimals=decimals)
    assert _label(doc, rows, 's')[1]['text'] == expected
    assert _codes(warnings, 's') == []


def _radial(kind, mode, caption, saved):
    base = point('A', 0., 0.) + point('B', 1., 1.)
    if kind == 'angle':
        base += point('C', 0., 1.) + command('Angle', ['B', 'A', 'C'], ['obj'])
        payload = '' if saved is None else f'<value val="{saved}"/>'
    else:
        base += command('Circle', ['A', 'B'], ['obj'])
        payload = '' if saved is None else '<matrix ' + ' '.join(
            f'A{i}="{x}"' for i, x in enumerate(saved)) + '/>'
    return base + _mode(element(kind, 'obj', extra=payload), mode, f'<caption val="{caption}"/>')


@pytest.mark.parametrize('kind, saved', [('angle', 'NaN'), ('conic', ['NaN'] * 6)])
@pytest.mark.parametrize(('mode', 'caption', 'expected'), [(3, 'value %v', 'value ?'), (9, 'value', '$value = ?$')])
def test_explicit_undefined_snapshot_is_never_rebuilt(kind, saved, mode, caption, expected):
    doc, rows, warnings = _import(_radial(kind, mode, caption, saved))
    assert _label(doc, rows, 'obj')[1]['text'] == expected
    assert _codes(warnings, 'obj') == ['label_caption_simplified']


@pytest.mark.parametrize('kind, saved', [('angle', 'invalid'), ('conic', ['NaN', '1', '-2', '0', '0', '0'])])
def test_malformed_snapshot_is_not_treated_as_undefined_or_missing(kind, saved):
    doc, rows, warnings = _import(_radial(kind, 9, 'value', saved))
    assert _label(doc, rows, 'obj')[0] == {'mode': 'none'}
    assert _codes(warnings, 'obj') == ['label_caption_unsupported']


@pytest.mark.parametrize('kind, expected', [('angle', r'$value = 45^{\circ}$'), ('conic', '$value = 1.41$')])
def test_absent_saved_scalar_can_use_classic_geometry(kind, expected):
    doc, rows, warnings = _import(_radial(kind, 9, 'value', None))
    assert _label(doc, rows, 'obj')[1]['text'] == expected
    assert _codes(warnings, 'obj') == ['label_caption_simplified']


@pytest.mark.parametrize(('caption', 'expected', 'warns'), [
    ('%%n', r'\%\%n', []),
    ('%%v', r'\%\%v', []),
    ('%%', r'\%\%', []),
    ('%q', r'\%q', []),
    ('%%n/%q/%%%n/%v', r'\%\%n/\%q/\%\%A/(1, 2)', ['label_caption_simplified']),
    (r'$\frac{1}{2} %q %n$', r'$\frac{1}{2} \%q A$', []),
])
def test_caption_percent_pairs(caption, expected, warns):
    doc, rows, warnings = _import(_mode(point('A', 1., 2.), 3, f'<caption val="{caption}"/>'))
    assert _label(doc, rows, 'A')[1]['text'] == expected
    assert _codes(warnings, 'A') == warns


def test_caption_vector_components_are_saved_and_do_not_follow_inputs():
    body = (point('A', 0., 0.) + point('B', 1., -2.) + command('Vector', ['A', 'B'], ['v'])
            + _mode(element('vector', 'v', extra='<coords x="1" y="-2" z="0"/>'), 3,
                    '<caption val="%x/%y/%z (%v)"/>'))
    doc, rows, warnings = _import(body)
    assert _label(doc, rows, 'v')[1]['text'] == '1/-2/0 ((1, -2))'
    inputs = {rows['B']['native_ids'][0]: {'kind': 'point', 'value': [0., 4.]}}
    assert _label(doc, rows, 'v', inputs)[1]['text'] == '1/-2/0 ((1, -2))'
    assert _codes(warnings, 'v') == ['label_caption_simplified']


@pytest.mark.parametrize(('mode', 'decimals', 'expected'), [
    (3, 0, 'value 1'), (9, 0, 'value 1 $= 1$'),
    (3, 13, 'value 1.2345678901235'), (9, 13, 'value 1.2345678901235 $= 1.4142135623731$'),
    (3, 15, 'value 1.234567890123456'), (9, 15, 'value 1.234567890123456 $= 1.414213562373095$'),
])
def test_geotext_snapshot_precision_is_independent_of_live_template(mode, decimals, expected):
    data = (_segment(mode, '<dynamicCaption val="t"/>')
            + element('numeric', 'n', extra='<value val="1.234567890123456"/>')
            + text('t', '"value " + n', latex=False, show=False))
    doc, rows, warnings = _import(data, decimals)
    assert _label(doc, rows, 's')[1]['text'] == expected
    assert _codes(warnings, 's') == ['label_caption_simplified']
    assert rows['t']['ggb_value']['decimals'] == (decimals if decimals <= 10 else 2)


@pytest.mark.parametrize(('mode', 'expected_mode', 'expected'), [(3, 'name', '$s$'), (9, 'name_value', '$s = 1.41$')])
@pytest.mark.parametrize('raw', ['', '   '])
def test_blank_static_caption_falls_back_to_name_or_live_name_value(mode, expected_mode, expected, raw):
    doc, rows, warnings = _import(_segment(mode, f'<caption val="{raw}"/>'))
    label, paint = _label(doc, rows, 's')
    assert label == {'mode': expected_mode}
    assert paint['text'] == expected
    assert not _codes(warnings, 's')


def test_empty_geotext_does_not_fall_back_to_static_caption():
    body = _segment(3, '<dynamicCaption val="t"/><caption val="alternative"/>')
    doc, rows, warnings = _import(body + text('t', '""', latex=False, show=False))
    assert _label(doc, rows, 's')[0] == {'mode': 'caption', 'text': ''}
    assert not _codes(warnings, 's')


_MIXED = r'Сумма $\frac{1}{2}$ и $b$'


@pytest.mark.parametrize(('mode', 'dynamic', 'caption', 'expected'), [
    (3, False, r'A\_1 50\%', r'$A\_1 50\%$'),
    (3, False, r'50\% \& 20', r'$50\% \& 20$'),
    (9, False, r'A\_1 50\%', r'$A\_1 50\% = 1.41$'),
    (3, False, r'50\% \& 20 $\frac{1}{2}$ %n', r'50\% \& 20 $\frac{1}{2}$ s'),
    (3, False, r'$%%n %v$', r'$\%\%n 1.41$'),
    (3, False, _MIXED, _MIXED),
    (9, False, _MIXED, _MIXED + ' $= 1.41$'),
    (9, True, _MIXED, _MIXED + ' $= 1.41$'),
    (9, False, r'Точка %n $\frac{1}{2}$', r'Точка s $\frac{1}{2}$ $= 1.41$'),
    (3, False, r'$\frac{1}{2} %q %n$', r'$\frac{1}{2} \%q s$'),
])
def test_mixed_and_percent_captions_compile_with_tex_metrics(mode, dynamic, caption, expected,
                                                             tmp_path, caplog, monkeypatch):
    import logging
    import shutil
    from xml.sax.saxutils import quoteattr

    pytest.importorskip('manim')
    if not shutil.which('latex') or not shutil.which('dvisvgm'):
        pytest.skip('TeX toolchain unavailable')
    from manim import tempconfig
    from animageo import label_placement
    from animageo.labels import correctedLabel
    from animageo.native.labels import build_document_label_task
    from animageo.ui import _measure_label_ink

    if dynamic:
        body = _segment(mode, '<dynamicCaption val="t"/>') + text('t', f'"{caption}"', show=False)
    else:
        body = _segment(mode, f'<caption val={quoteattr(caption)}/>')
    doc, rows, _ = _import(body)
    eid, = rows['s']['native_ids']
    rendered = _label(doc, rows, 's')[1]['text']
    # Layout's 'tex' backend measures through the renderer's real TeX path.
    # An estimation or plain-text fallback alone cannot pass this assertion.
    _measure_label_ink.cache_clear()
    monkeypatch.setattr(label_placement, '_bbox_cache', {})
    with tempconfig({'media_dir': str(tmp_path), 'verbosity': 'ERROR'}), caplog.at_level(logging.WARNING):
        task = build_document_label_task(doc, backend='tex')
    assert any(label['id'] == eid for label in task['labels'])
    assert 'falling back to escaped plain text' not in caplog.text
    assert rendered == expected
    assert 'bbox measurement failed' not in caplog.text
    assert any(correctedLabel(expected) in file.read_text() and file.with_suffix('.svg').is_file()
               for file in tmp_path.rglob('*.tex'))


def test_defined_equation_values_are_not_replaced_by_a_scalar():
    body = _radial('conic', 3, '%v', ['1', '1', '-2', '0', '0', '0'])
    body += command('Line', ['A', 'B'], ['line']) + _mode(
        element('line', 'line', extra='<coords x="1" y="-1" z="0"/>'), 3, '<caption val="%v"/>')
    doc, rows, warnings = _import(body)
    for name in ('obj', 'line'):
        assert _label(doc, rows, name)[0] == {'mode': 'none'}
        assert _codes(warnings, name) == ['label_caption_unsupported']


@pytest.mark.parametrize('mode', [3, 9])
@pytest.mark.parametrize('caption', [
    r'%n $\frac{1}{2}', r'$x\$', r'$$x\$$',
    r'%n \(x', r'\(x\\)', r'%n \[x', r'\[x\\]',
])
def test_unclosed_tex_scope_hides_caption(mode, caption):
    from xml.sax.saxutils import quoteattr

    doc, rows, warnings = _import(_segment(mode, f'<caption val={quoteattr(caption)}/>'))
    label, paint = _label(doc, rows, 's')
    assert label == {'mode': 'none'} and not paint['shown']
    assert _codes(warnings, 's') == ['label_caption_unsupported']


@pytest.mark.parametrize('mode', [3, 9])
def test_escaped_dollar_does_not_open_a_math_scope(mode):
    doc, rows, warnings = _import(_segment(mode, r'<caption val="Price \$5 %n"/>'))
    assert _label(doc, rows, 's')[1]['text'] == (
        r'Price \$5 s' if mode == 3 else r'Price \$5 s $= 1.41$')
    assert _codes(warnings, 's') == ([] if mode == 3 else ['label_caption_simplified'])


@pytest.mark.parametrize('kind', ['segment', 'vector'])
@pytest.mark.parametrize('coords', ['<coords x="1" z="0"/>', '<coords/>', '<coords x="1" y="1"/>'])
@pytest.mark.parametrize('mode', [3, 9])
def test_incomplete_saved_coords_are_not_rebuilt_for_caption(kind, coords, mode):
    caption = '%v' if mode == 3 else 'length'
    body = (point('A', 0., 0.) + point('B', 1., 1.)
            + command(kind.capitalize(), ['A', 'B'], ['obj'])
            + _mode(element(kind, 'obj', extra=coords), mode, f'<caption val="{caption}"/>'))
    doc, rows, warnings = _import(body)
    label, paint = _label(doc, rows, 'obj')
    assert label == {'mode': 'none'} and not paint['shown']
    assert _codes(warnings, 'obj') == ['label_caption_unsupported']


def test_missing_coords_tag_still_allows_snapshot_from_an_existing_vector():
    body = (point('A', 0., 0.) + point('B', 1., 1.) + command('Vector', ['A', 'B'], ['v'])
            + _mode(element('vector', 'v'), 9, '<caption val="length"/>'))
    doc, rows, warnings = _import(body)
    assert _label(doc, rows, 'v')[1]['text'] == '$length = 1.41$'
    assert _codes(warnings, 'v') == ['label_caption_simplified']


@pytest.mark.parametrize('saved, category, status', [
    ('0.7853981633974483', 'editable', 'passed'),
    ('1.5707963267948966', 'differs', 'failed'),
])
def test_angle_value_and_snapshot_caption_are_reported_independently(saved, category, status):
    body = _radial('angle', 9, 'angle', saved)
    doc, rows, warnings = _import(body)
    angle = rows['obj']
    assert _codes(warnings, 'obj') == ['label_caption_simplified']
    assert (angle['category'], angle['value_check']) == (category, status)
    if status == 'failed':
        assert angle['reason'] == 'value_mismatch'
    else:
        assert 'reason' not in angle
    restored = native.load(native.dumps(doc))
    value = angle['native_ids'][0]
    b = rows['B']['native_ids'][0]
    before = native.evaluate(restored).elements[value]['value']
    after = native.evaluate(restored, inputs={b: {'kind': 'point', 'value': [1., 0.]}}).elements[value]['value']
    assert before != after
    assert restored.data['appearance'][value]['label']['text'] == angle['label']['caption']
