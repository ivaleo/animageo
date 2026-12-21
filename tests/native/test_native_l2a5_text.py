"""text.free and its templates (docs/native/ops/text.free.md, registry 1.4, 1.8.1a5)."""
import math

import pytest

import animageo.native as native
from animageo.native.commands import parse_commands, print_commands
from animageo.native.expr import MAX_TEMPLATE_LENGTH, format_value, split_template, template_problems
from tests.native.conftest import DocBuilder, num, number_input, point_input, ref, ref_list


class TestTemplate:
    def test_split(self):
        assert split_template('a = {0}, b = {1}') == [('text', 'a = '), ('ref', 0), ('text', ', b = '), ('ref', 1)]
        assert split_template('{{x}} {12}{0}') == [('text', '{x} '), ('ref', 12), ('ref', 0)]
        assert split_template('') == []
        assert split_template('Дано: {{ABC}}') == [('text', 'Дано: {ABC}')]

    @pytest.mark.parametrize('template, text', [
        ('a {', 'column 3: an unclosed {'),
        ('a } b', 'column 3: a lone }'),
        ('{x}', 'column 1: an insert is {k}'),
        ('{ 0}', 'an insert is {k}'),
        ('{-1}', 'an insert is {k}'),
        ('{01}', 'an insert is {k}'),
        ('{}', 'an insert is {k}'),
        ('{٣}', 'an insert is {k}'),            # not an ASCII digit
        ('{0}{1}{2}', 'insert {2} is outside refs (2 items)'),
        (7, 'a template must be a string'),
        ('я' * (MAX_TEMPLATE_LENGTH + 1), 'longer than 1000'),
    ])
    def test_problems(self, template, text):
        found = template_problems(template, 2)
        assert len(found) == 1 and text in found[0], found

    def test_valid(self):
        assert template_problems('я' * MAX_TEMPLATE_LENGTH, 0) == []
        assert template_problems('{0}{1}', 2) == []
        assert template_problems('{5}') == []                   # no ref count: no range check

    @pytest.mark.parametrize('value, decimals, text', [
        (0.125, 2, '0.12'),            # an exact tie: half to even
        (0.375, 2, '0.38'),
        (2.5, 0, '2'),
        (-2.5, 0, '-2'),
        (3.5, 0, '4'),
        (1.005, 2, '1'),               # the binary value of 1.005 is below the tie
        (2.0, 2, '2'),
        (1.5, 3, '1.5'),
        (-0.004, 2, '0'),
        (-0.0, 2, '0'),
        (123456.789, 1, '123456.8'),
        (1e15, 2, '1e+15'),
        (-2.5e20, 2, '-2.5e+20'),
        (999999999999999.9, 0, '1000000000000000'),
    ])
    def test_format_value(self, value, decimals, text):
        assert format_value(value, decimals) == text


def text_doc(template, *refs, decimals=None, anchor='A'):
    b = DocBuilder('text_doc', registry_version='1.4')
    b.free('A', 1, 2).free('V', 0, 0).free('C', 4, 0)
    b.number('a', 0.125)
    b.angle('ang', 'C', 'V', 'A')
    b.op('op_m', 'measure.angle', {'angle': ref('ang')}, [('number', 'm', 'number')])
    args = {'text': {'kind': 'template', 'value': template}, 'anchor': ref(anchor), 'refs': ref_list(*refs)}
    if decimals is not None:
        args['decimals'] = num(decimals)
    b.op('op_t', 'text.free', args, [('text', 't', 'text')])
    return b


class TestTextFree:
    @pytest.mark.parametrize('content', [
        r'$\frac{x^{2}}{y}$',
        r'Площадь $\frac{x^{2}}{y_{1}}$',
    ])
    def test_inline_math_reaches_the_display_boundary(self, content):
        from animageo.geo.lib_elements import resolve_text_string, text_to_display_latex
        from animageo.native.kernel.bridge import to_classic

        template = content.replace('{', '{{').replace('}', '}}')
        doc = text_doc(template).doc
        assert native.validate(doc) == []
        value = native.evaluate(native.load(native.canonical_json(doc))).elements['t']['value']
        text = to_classic('text', value)
        assert resolve_text_string(None, text, 2) == content
        assert text_to_display_latex(None, text, 2) == content

    @pytest.mark.parametrize('content, expected', [
        ('Дано: AB = 5', 'Дано: AB = 5'),
        ('90° и $45°$', r'90° и $45\ensuremath{{}^{\circ}}$'),
        (r'\$90°\$ / $$60°$$ / $30°', r'\textbackslash{}\$90°\textbackslash{}\$ / \$\$60°\$\$ / \$30°'),
        (r'$90^{\circ}$', r'$90^{\circ}$'),
        (r'Цена $5; {x} [y] \frac (a_b) & 50%',
         r'Цена \$5; \{x\} [y] \textbackslash{}frac (a\_b) \& 50\%'),
        (r'50% & S_1 = $\frac{x^{2}}{y}$ # {ok}',
         r'50\% \& S\_1 = $\frac{x^{2}}{y}$ \# \{ok\}'),
        (r'$x$ и $y_{1}$; z^2', r'$x$ и $y_{1}$; z\textasciicircum{}2'),
        (r'\(x^2\)', r'\textbackslash{}(x\textasciicircum{}2\textbackslash{})'),
        (r'\$x\$', r'\textbackslash{}\$x\textbackslash{}\$'),
        (r'\\$x^2$', r'\textbackslash{}\textbackslash{}$x^2$'),
        (r'$\text{price \$5}$', r'$\text{price \$5}$'),
        ('$$x$$', r'\$\$x\$\$'),
        ('$x$$y$', r'\$x\$\$y\$'),
        ('$ $', r'\$ \$'),
        ('$x$ и $', r'$x$ и \$'),
        ('строка\n50% & {x}', 'строка\n50\\% \\& \\{x\\}'),
        ('\xa0 ', ''),
    ])
    def test_native_display_escapes_only_the_plain_parts(self, content, expected):
        from animageo.geo.lib_elements import resolve_text_string, text_to_display_latex
        from animageo.native.kernel.bridge import from_classic, to_classic

        value = {'text': content, 'anchor': [1, 2], 'parts': [{'text': content}]}
        text = to_classic('text', value)
        assert resolve_text_string(None, text, 2) == content
        assert from_classic('text', text) == value
        assert text_to_display_latex(None, text, 2) == expected

    def test_angle_insert_keeps_unicode_across_rebuilds(self):
        from animageo.geo.lib_elements import Point, resolve_text_string, text_to_display_latex
        from animageo.native.kernel.bridge import build_construction, from_classic

        doc = text_doc(r'Угол {0}: $\angle ABC={0}$', 'm', anchor='V').doc
        geo, names = build_construction(doc)
        geo.rebuild(full=True)
        for x, degrees in [(0, '90'), (2, '45')]:
            geo.update(names.by_id['A'], Point([x, 2]))
            geo.rebuild()
            text = geo.objectByName(names.by_id['t']).data
            value = native.evaluate(doc, inputs={'A': point_input(x, 2)}).elements['t']['value']
            assert from_classic('text', text) == value
            expected = 'Угол ' + degrees + r'°: $\angle ABC=' + degrees
            assert resolve_text_string(geo, text, 2) == value['text'] == expected + '°$'
            assert text_to_display_latex(geo, text, 2) == expected + r'\ensuremath{{}^{\circ}}$'

    def test_math_and_template_refs_follow_incremental_rebuild(self):
        from animageo.geo.lib_elements import Point, resolve_text_string, text_to_display_latex
        from animageo.native.kernel.bridge import build_construction, from_classic

        doc = text_doc(r'Дано {{x}}: $\frac{{{0}^{{2}}}}{{y_{{1}}}}$, A = {1}', 'a', 'A').doc
        assert native.validate(doc) == []
        geo, names = build_construction(doc)
        geo.rebuild(full=True)
        for number, point in [(0.125, [1, 2]), (3.5, [-1, 0.5])]:
            geo.update(names.by_id['a'], number)
            geo.update(names.by_id['A'], Point(point))
            geo.rebuild()
            text = geo.objectByName(names.by_id['t']).data
            value = native.evaluate(doc, inputs={'a': number_input(number), 'A': point_input(*point)}).elements['t']['value']
            assert from_classic('text', text) == value
            assert resolve_text_string(geo, text, 2) == value['text']
            assert text_to_display_latex(geo, text, 2) == value['text'].replace('{x}', r'\{x\}')
            assert text.position == pytest.approx(point)

    def test_markup_and_code_stay_template_data(self):
        from animageo.geo.lib_elements import latex_escape_text, text_to_display_latex
        from animageo.native.kernel.bridge import build_construction

        content = r'<script>bad()</script> __import__("os"); \input{missing} {x} $x^{2}$'
        doc = text_doc(content.replace('{', '{{').replace('}', '}}')).doc
        operations = native.canonical_json(doc['operations'])
        assert native.validate(doc) == []
        geo, names = build_construction(doc)
        geo.rebuild(full=True)
        text = geo.objectByName(names.by_id['t']).data
        assert native.canonical_json(doc['operations']) == operations
        assert text_to_display_latex(geo, text, 2) == latex_escape_text(content[:-7]) + '$x^{2}$'

    def test_value(self):
        doc = text_doc('a = {0}, угол = {1}, A{2} {{x}}', 'a', 'm', 'A').doc
        assert native.validate(doc) == []
        t = native.evaluate(doc).elements['t']
        size = math.degrees(math.atan2(2, 1))
        assert t['value'] == {
            'anchor': [1.0, 2.0],
            'text': f'a = 0.12, угол = {size:.2f}°, A(1, 2) {{x}}',
            'parts': [{'text': 'a = '}, {'ref': 0, 'text': '0.12'}, {'text': ', угол = '},
                      {'ref': 1, 'text': f'{size:.2f}°'}, {'text': ', A'}, {'ref': 2, 'text': '(1, 2)'},
                      {'text': ' {x}'}],
        }

    def test_the_text_follows_the_construction(self):
        doc = text_doc('{0} at {1}', 'a', 'A', anchor='V').doc
        t = native.evaluate(doc, inputs={'a': number_input(3.14159), 'A': point_input(-1, 0.5),
                                         'V': point_input(5, 5)}).elements['t']
        assert t['value']['text'] == '3.14 at (-1, 0.5)' and t['value']['anchor'] == [5.0, 5.0]

    @pytest.mark.parametrize('decimals, ok', [(0, True), (10, True), (2.0, True), (-1, False), (11, False),
                                              (1.5, False)])
    def test_decimals(self, decimals, ok):
        t = native.evaluate(text_doc('{0}', 'a', decimals=decimals).doc).elements['t']
        assert (t['state'] == 'defined') == ok
        if not ok:
            assert t['reason'] == 'invalid_parameter'

    def test_a_bad_template(self):
        doc = text_doc('a = {1}', 'a').doc
        issues = native.validate(doc)
        assert [(i.code, i.path) for i in issues] == [('formula', '/operations/op_t/args/text/value')]
        t = native.evaluate(doc).elements['t']
        assert (t['state'], t['reason']) == ('error', 'formula')

    def test_kinds_and_types(self):
        b = text_doc('x', 'a')
        b.doc['operations']['op_t']['args']['text'] = {'kind': 'number', 'value': 1}
        assert [i.code for i in native.validate(b.doc)] == ['type_mismatch']
        assert native.evaluate(b.doc).elements['t']['reason'] == 'type_mismatch'
        b = text_doc('{0}', 'ang')                     # an angle element is not insertable
        assert [i.code for i in native.validate(b.doc)] == ['type_mismatch']
        b = text_doc('x')
        b.doc['operations']['op_m']['args']['angle'] = {'kind': 'template', 'value': 'x'}
        assert 'type_mismatch' in [i.code for i in native.validate(b.doc)]

    def test_upstream(self):
        b = text_doc('{0}', 'a')
        b.doc['inputs']['a'] = {'kind': 'number', 'value': 1}
        b.doc['operations']['op_a']['args'] = {'min': num(2), 'max': num(1)}
        t = native.evaluate(b.doc).elements['t']
        assert (t['state'], t['reason'], t['cause']) == ('undefined', 'upstream', 'a')

    def test_commands_print_and_keep(self):
        doc = text_doc('a = "{0}"', 'a').doc
        printed = print_commands(doc)
        assert printed.text.splitlines()[-1] == 't = Текст("a = \\"{0}\\"", A, a)'
        assert [i.code for i in printed.issues] == ['unprintable_operation']
        result = parse_commands(printed.text, base=doc)
        assert [i.code for i in result.issues] == ['syntax']
        assert native.canonical_json(result.document.data) == native.canonical_json(doc)
