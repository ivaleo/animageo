"""Ordinary GGB TeX remains editable; unknown macros keep an explicit fallback."""
import pytest

from animageo import native
from tests.native.ggb_synth import command, element, expression, point
from tests.native.test_native_ggb_inline import eid, imported


def text(label, exp, *, latex=True, anchor='<startPoint x="1" y="2" z="1"/>', show=True):
    return expression(label, exp) + element('text', label, show=show,
        extra=anchor + f'<isLaTeX val="{str(latex).lower()}"/>')


def text_body():
    return (point('A', 1., 2.) + element('numeric', 'n', extra='<value val="3"/>')
            + text('t', r'"\[\dfrac{\alpha_1}{2} = " + n + "\]"', anchor='<startPoint exp="A"/>', show=False))


@pytest.mark.parametrize('source, expected', [
    (r'\frac{1}{2}+\sqrt{3}', r'$\frac{1}{2}+\sqrt{3}$'),
    (r'\[\dfrac{1}{2}\]', r'$\displaystyle \dfrac{1}{2}$'),
    (r'\(x_1^2\)', r'$x_1^2$'),
    ('Value $x_1$ is positive', 'Value $x_1$ is positive'),
    (r'\text{Value}\;\beta', r'$\text{Value}\;\beta$'),
])
def test_standard_tex_preserves_math_and_literal_braces(source, expected):
    doc, items = imported(text('t', '"' + source + '"'))
    t = items['t']
    assert t['category'] == 'editable' and t['value_check'] == 'passed'
    assert native.evaluate(doc).elements[eid(items, 't')]['value']['text'] == expected
    assert t['native_value']['text'] == expected
    helpers = set(doc['elements']) - {eid(items, 't')}
    assert len(helpers) == 1
    assert all(doc['appearance'][h]['visible'] is False and doc['appearance'][h]['locked'] for h in helpers)


def test_dynamic_math_keeps_refs_hidden_visibility_and_moving_anchor():
    doc, items = imported(text_body())
    assert all(i['category'] == 'editable' for i in items.values())
    assert set(items['t']['depends_on']) == {'n', 'A'}
    assert items['t']['hidden'] is True and doc['appearance'][eid(items, 't')]['visible'] is False
    ev = native.evaluate(doc, inputs={eid(items, 'n'): {'kind': 'number', 'value': 4.25},
                                     eid(items, 'A'): {'kind': 'point', 'value': [-2., 5.]}})
    t = ev.elements[eid(items, 't')]['value']
    assert t['text'] == r'$\displaystyle \dfrac{\alpha_1}{2} = 4.25$'
    assert t['anchor'] == [-2., 5.]
    op = doc['operations'][doc['elements'][eid(items, 't')]['producer']['operationId']]
    assert op['args']['refs']['items'] == [{'kind': 'ref', 'elementId': eid(items, 'n')}]


def test_dynamic_segment_length_uses_live_measure():
    body = (point('A', 0., 0.) + point('B', 3., 4.) + command('Segment', ['A', 'B'], ['s'])
            + element('segment', 's') + text('t', '"length = " + s', latex=False))
    doc, items = imported(body)
    assert items['t']['category'] == 'editable'
    assert native.evaluate(doc).elements[eid(items, 't')]['value']['text'] == 'length = 5'
    moved = native.evaluate(doc, inputs={eid(items, 'B'): {'kind': 'point', 'value': [0., 6.]}})
    assert moved.elements[eid(items, 't')]['value']['text'] == 'length = 6'
    assert any(op['op'] == 'measure.length' for op in doc['operations'].values())


@pytest.mark.parametrize('source', [r'\myMacro{x}', r'\def\x{1}\x', r'\input{file}', r'\input{file}\sqrt{3',
                                    r'\frac{1}{2', '$$x$$', '$x',
                                    'a & b', r'x % y', '#1', r'\frac{1}{2} \\ x', '\u202e', 'a\u200bb'])
def test_unknown_or_malformed_tex_has_reason_and_no_editable_copy(source):
    doc, items = imported(text('t', '"' + source + '"'))
    assert doc is None
    assert items['t']['category'] == 'picture' and items['t']['reason'] == 'latex_macros'
    assert items['t']['detail'] and items['t']['native_ids'] == []


def test_plain_text_with_control_characters_stays_a_picture():
    doc, items = imported(text('t', '"right\u202eleft"', latex=False))
    assert items['t']['category'] == 'picture' and items['t']['reason'] == 'fixed_text'
    assert items['t']['detail'] and items['t']['native_ids'] == []


@pytest.mark.parametrize('exp', ['"unterminated', '"x" + Unknown[n]', '"x" n'])
def test_unknown_text_expression_is_not_promoted(exp):
    doc, items = imported(text('t', exp))
    assert items['t']['category'] != 'editable'
    assert items['t']['native_ids'] == []


def test_stale_numeric_insert_is_not_declared_editable():
    body = (element('numeric', 'a', extra='<value val="2"/>') + expression('n', 'a+1')
            + element('numeric', 'n', extra='<value val="8"/>') + text('t', '"n=" + n'))
    doc, items = imported(body)
    assert items['n']['reason'] == 'value_mismatch'
    assert items['t']['category'] == 'picture' and items['t']['native_ids'] == []
    assert 'не совпадает' in items['t']['detail']


@pytest.mark.parametrize('position, saved, anchor', [
    ('(2.5, -4)', '<startPoint x="2.5" y="-4" z="1"/>', [2.5, -4.]),
    ('(2.5, -4)', '', [2.5, -4.]),
    ('A', '<startPoint exp="A"/>', [1., 2.]),
])
def test_text_command_keeps_literal_or_live_anchor(position, saved, anchor):
    body = (point('A', 1., 2.) + command('Text', [r'"A {token}: \"ok\""', position], ['label'])
            + element('text', 'label', extra=saved))
    doc, items = imported(body)
    t = items['label']
    assert t['category'] == 'editable' and t['value_check'] == 'passed'
    label = eid(items, 'label')
    assert native.evaluate(doc).elements[label]['value']['text'] == 'A {token}: "ok"'
    assert native.evaluate(doc).elements[label]['value']['anchor'] == anchor
    if position == 'A':
        assert t['depends_on'] == ['A']
        moved = native.evaluate(doc, inputs={eid(items, 'A'): {'kind': 'point', 'value': [-2., 5.]}})
        assert moved.elements[label]['value']['anchor'] == [-2., 5.]
    else:
        helper, = set(doc['elements']) - {label, eid(items, 'A')}
        assert doc['appearance'][helper]['visible'] is False
        assert doc['appearance'][helper]['locked'] is True


@pytest.mark.parametrize('source, position, saved, latex, category', [
    ('"unterminated', '(2, -4)', '', False, 'unsupported'),
    (r'"escaped closing quote\"', '(2, -4)', '', False, 'unsupported'),
    (r'"\foo{file}"', '(2, -4)', '', True, 'picture'),
    ('"hello"', '(1+1, -4)', '<startPoint x="2" y="-4" z="1"/>', False, 'picture'),
    ('"hello"', '(2, -4)', '<startPoint x="3" y="-4" z="1"/>', False, 'picture'),
])
def test_unsafe_or_inconsistent_text_command_is_not_editable(source, position, saved, latex, category):
    _, items = imported(command('Text', [source, position], ['t'])
                        + element('text', 't', extra=saved + f'<isLaTeX val="{str(latex).lower()}"/>'))
    assert items['t']['category'] == category and items['t']['native_ids'] == []


def test_script_on_text_preserves_text():
    body = text('t', '"x"', latex=False).replace('</element>', '<ggbscript val="SetValue[n,1]"/></element>')
    doc, items = imported(body)
    assert items['t']['category'] == 'editable'
    assert native.evaluate(doc).elements[eid(items, 't')]['value']['text'] == 'x'


@pytest.mark.parametrize('position, saved', [
    ('(2, -4)', '<startPoint x="3" y="-4" z="1"/>'),
    ('(1+1, -4)', '<startPoint x="3" y="-4" z="1"/>'),
    ('(1+1, -4)', '<startPoint exp="(3,-4)"/>'),
])
def test_text_command_picture_keeps_decoded_literal_and_saved_anchor(position, saved):
    doc, items = imported(command('Text', [r'"hello \"world\""', position], ['label'])
                          + element('text', 'label', extra=saved))
    label = items['label']
    assert doc is None and label['category'] == 'picture'
    assert label['ggb_value']['text'] == 'hello "world"'
    assert label['ggb_value']['anchor'] == [3., -4.]
    assert 'template' not in label['ggb_value']


def test_text_command_without_known_content_or_anchor_has_no_picture():
    doc, items = imported(command('Text', ['unknown', '(1+1,-4)'], ['label'])
                          + element('text', 'label'))
    assert doc is None and items['label']['category'] == 'unsupported'


def test_latex_literal_on_derived_point_accepts_roundoff_in_saved_anchor():
    body = (point('A', 0.1, 1.) + point('B', 0.2, 3.)
            + command('Midpoint', ['A', 'B'], ['M']) + point('M', 0.15, 2.)
            + text('t', '"R"', anchor='<startPoint exp="M"/>'))
    doc, items = imported(body)
    assert items['t']['category'] == 'editable' and items['t']['depends_on'] == ['M']
    moved = native.drag(doc, {}, eid(items, 'B'), (0.9, 5.))
    value = native.evaluate(doc, inputs=moved['inputs']).elements[eid(items, 't')]['value']
    assert value['text'] == '$R$' and value['anchor'] == [0.5, 3.]


def test_literal_terminal_numeric_radical_is_completed_without_expanding_tex():
    body = point('A', 1., 2.) + text('t', r'"d=\sqrt{13"', anchor='<startPoint exp="A"/>')
    doc, items = imported(body)
    assert items['t']['category'] == 'editable'
    assert items['t']['ggb_value']['shown'] == r'd=\sqrt{13'
    moved = native.drag(doc, {}, eid(items, 'A'), (3., 7.))
    value = native.evaluate(doc, inputs=moved['inputs']).elements[eid(items, 't')]['value']
    assert value['text'] == r'$d=\sqrt{13}$' and value['anchor'] == [3., 7.]
