"""The math profile used by formatted native text blocks."""
import json
from math import isfinite
from pathlib import Path

import pytest

from animageo.native.labels.block_math import FormulaError, typeset_math, validate_text_formula


# Cases shared with the editor's formula profile and the text-block handoff.
ACCEPTED = (
    r'\frac{1}{2}+\sqrt{9}', r'\angle ABC=90^{\circ}', r'S=\frac{ah}{2}',
    r'a_{1}^{2}+b_{2}^{2}=c^{2}', r'\frac{1+\sqrt{x}}{1-\frac{1}{y}}',
    r'x\in[0;1]', r'\alpha+\beta=\pi', r'\triangle ABC', r'\sqrt[3]{a^{2}+b^{2}}',
    r'\left(\frac{a}{b}\right)^{2}', r'AB\parallel CD', r'AM\perp BC',
    r'\sin^{2}x+\cos^{2}x=1', r'\vec{a}\cdot\vec{b}', r'\left|x-1\right|\leq 3',
    r'\overline{AB}=4', r'A_{1}B_{1}=2\sqrt{3}', r'\sum_{k=1}^{n}k=\frac{n(n+1)}{2}',
    r'x_{1,2}=\frac{-b\pm\sqrt{D}}{2a}', r'\angle C=45^{\circ}+\alpha',
    r'\frac12+\sqrt9', '-x+1', r'\frac{1}{\frac{2}{3}}', r'\left[0,1\right)',
    r'\frac12 + \sqrt9 + x_1^2 \,\in\left[-1;3\right)', r'x^{2}_1',
    r'\left.\sqrt{a+b}\right\rvert', r"f''(x)+f'(x)", r"f'_1",
)
REJECTED = (
    (r'\unknown{x}', 0), ('x^{}', 3), (r'\frac{1}{2', 10), (r'\frac{a}{}', 9),
    (r'\frac{a}', 8), (r'\input{file}', 0), (r'\begin{array}a\end{array}', 0),
    ('<b>x</b>', 0), ('$a$', 0), (r'\placeholder{}', 0), (r'\sqrt{}', 6),
    ('x^^2', 1), ('a_1_2', 3), (r'\left(x', 7), (r'\write18{a}', 0),
    (r'\def\x{a}', 0), (r'\text{X}', 0), ('x^', 2), ('x%', 1),
    (r'\href{x}{y}', 0), (r'\sqrt[]{x}', 6), ('x\u2212y', 1), ('x😀', 1),
    ('x\\', 1), ('a\u0000', 1), (r'\frac{\!}{2}', 8), ('x{y]', 3),
    (r'\left(x\right x', 14), ('^1', 0), (r'x^{\enspace}', 11),
)


@pytest.mark.parametrize('source', ACCEPTED)
def test_shared_accepted_cases(source):
    assert validate_text_formula(source) == source


@pytest.mark.parametrize('source, index', REJECTED)
def test_shared_rejections_with_code_point_offsets(source, index):
    with pytest.raises(FormulaError) as exc:
        validate_text_formula(source)
    assert exc.value.index == index


def test_validation_input_limits_and_untouched_whitespace():
    assert validate_text_formula(' \nx + y\t') == ' \nx + y\t'
    assert validate_text_formula('x' * 1000) == 'x' * 1000
    assert validate_text_formula('{' * 24 + 'x' + '}' * 24)
    with pytest.raises(FormulaError, match='1000'):
        validate_text_formula('x' * 1001)
    with pytest.raises(FormulaError, match='nested'):
        validate_text_formula('{' * 25 + 'x' + '}' * 25)
    for source in (None, 1, [], '\t', r'\quad\!'):
        with pytest.raises(FormulaError):
            validate_text_formula(source)


@pytest.mark.parametrize('display', [False, True])
@pytest.mark.parametrize('source', ACCEPTED)
def test_reference_geometry_is_finite_and_deterministic(source, display):
    result = typeset_math(source, display)
    assert result == typeset_math(source, display)
    width, ascent, descent, glyphs = result
    assert width > 0 and ascent > 0 and descent >= 0
    assert all(map(isfinite, (width, ascent, descent)))
    assert glyphs
    for glyph in glyphs:
        assert glyph['scaleX'] > 0 and glyph['scaleY'] > 0
        x0, y0, x1, y1 = glyph['ink']
        assert x0 <= x1 and -ascent <= y0 <= y1 <= descent


def _profile_samples():
    profile = json.loads((Path(__file__).parents[2] / 'animageo/native/labels/block_commands.json').read_text())
    for name in profile['symbols']:
        yield '\\' + name
    for name in profile['unary']:
        yield rf'\{name}{{ABC+f}}'
    for name in profile['binary']:
        yield rf'\{name}{{x+1}}{{3}}'
    for name in profile['radical']:
        yield rf'\{name}[3]{{x}}'
    for name in profile['delimiters']:
        yield rf'\left\{name}\frac{{1}}{{2}}\right.'
    for name in profile['spacing']:
        yield rf'a\{name} b'


@pytest.mark.parametrize('source', tuple(_profile_samples()))
def test_each_allowed_command_can_be_drawn(source):
    assert validate_text_formula(source) == source
    assert typeset_math(source)[3]
    assert typeset_math(r'x^{' + source + '}')[3]


def test_fraction_separates_centred_numerator_and_denominator():
    inline = typeset_math(r'\frac{ab}{c}')
    display = typeset_math(r'\frac{ab}{c}', True)
    assert display[0] > inline[0] and display[1] > inline[1] and display[2] > inline[2]
    first, second, rule, third = display[3]
    assert first['ink'][3] < rule['ink'][1] < rule['ink'][3] < third['ink'][1]
    assert first['x'] < third['x'] < second['x'] + 0.5
    assert typeset_math(r'\frac12') == typeset_math(r'\frac{1}{2}')


def test_scripts_radical_and_plain_glyphs_have_independent_baselines():
    base, sub, sup = typeset_math('x_1^2')[3]
    assert sup['ink'][3] < base['y'] < sub['ink'][3]
    assert sub['x'] >= base['x'] and sup['x'] >= base['x']
    width, _, _, glyphs = typeset_math(r'\sqrt[3]{\frac{a}{b}}')
    assert len(glyphs) >= 6
    assert any(g['ink'][2] == pytest.approx(width) for g in glyphs)


def test_display_sum_limits_are_centered_on_larger_operator():
    inline = typeset_math(r'\sum_1^2')
    display = typeset_math(r'\sum_1^2', True)
    operation, lower, upper = display[3]
    assert lower['x'] > operation['x'] and upper['x'] > operation['x']
    assert upper['ink'][3] < operation['ink'][1]
    assert lower['ink'][1] > operation['ink'][3]
    inline_operation = inline[3][0]
    assert operation['ink'][2] - operation['ink'][0] > inline_operation['ink'][2] - inline_operation['ink'][0]


def test_delimiters_scale_to_their_body_and_can_be_invisible():
    body = r'\frac{1}{\frac{2}{\frac{3}{4}}}'
    _, _, _, glyphs = typeset_math(r'\left(' + body + r'\right)')
    left, *contents, right = glyphs
    for delimiter in (left, right):
        assert delimiter['ink'][1] <= min(g['ink'][1] for g in contents) + 0.04
        assert delimiter['ink'][3] >= max(g['ink'][3] for g in contents) - 0.04
    invisible = typeset_math(r'\left.' + body + r'\right.')
    assert len(invisible[3]) == len(glyphs) - 2


def test_math_alphabets_use_different_glyphs():
    sources = ('A', r'\mathrm A', r'\mathbf A', r'\mathbb A', r'\mathcal A')
    codes = {typeset_math(source)[3][0]['code'] for source in sources}
    assert len(codes) == len(sources)


@pytest.mark.parametrize('source', ('x', 'a+b', '2x^2', 'a_{1}^{2}+b_{2}^{2}=c^{2}',
                                    r'\alpha+\beta=\pi', r'AB\parallel CD', r'AM\perp BC'))
def test_simple_inline_ink_matches_native_label_math(source):
    from animageo.native.labels.tex import ink_box

    _, _, _, glyphs = typeset_math(source)
    boxes = [g['ink'] for g in glyphs]
    actual = (min(b[0] for b in boxes), min(b[1] for b in boxes),
              max(b[2] for b in boxes), max(b[3] for b in boxes))
    x0, y0, x1, y1 = ink_box('$' + source + '$')
    assert actual == pytest.approx((x0 / 10, -y1 / 10, x1 / 10, -y0 / 10))


@pytest.mark.parametrize('source', (r'\angle АБВ=90^{\circ}', r'\frac{А}{Ё}',
                                    r'Р_{а}',
                                    r'\mathit{Ответ}+\mathbf{Решение}', r'К^{ё}_{я}',
                                    r'\left (x\right )', r'\left<x\right>', '{{x}}',
                                    r"\left(x'_{1}\right)^{2}", "x'_1^2", "x^2'^3"))
def test_new_web_profile_accepts_cyrillic_and_valid_pairs(source):
    assert validate_text_formula(source) == source
    assert typeset_math(source)[3]


@pytest.mark.parametrize('source, index', [
    ('А\u00a0+ Б', 1), ('x\u202f+y', 1), ('x\vy', 1), ('x\ufeffy', 1),
    ('x_я', 2), (r'\sqrtё', 5), (r'\fracАВ', 5), (r'x^А', 2),
    ('https://example.com', 0), ('2 + www.foo', 4), ('Бwww.a', 1),
    ('x {{y}}', 2), ('a\t{{b}}', 2), ('x\n{{y}}', 2),
    (r'\left(x\right )', 7), (r'\left (x\right)', 0),
    (r'\left<x\right)', 0), (r'\left(x\right>', 7), ("x'^2^3", 4), ('<aя>', 0),
])
def test_new_web_profile_rejects_links_and_manipulated_delimiters(source, index):
    with pytest.raises(FormulaError) as exc:
        validate_text_formula(source)
    assert exc.value.index == index


def test_cyrillic_glyphs_use_native_text_faces_at_each_script_size():
    from animageo.native.labels.block_fonts import glyph_slot

    _, _, _, glyphs = typeset_math(r'А_{ё^{Б}}+\mathbf{Я}+\mathit{Ю}')
    fonts_and_slots = [glyph_slot(item['code']) for item in glyphs]
    assert fonts_and_slots == [
        ('larm1000', 0xC0), ('larm0700', 0xBC), ('larm0500', 0xC1), ('cmr10', 0x2B),
        ('labx1000', 0xDF), ('cmr10', 0x2B), ('lati1000', 0xDE),
    ]
    first, index, nested = glyphs[:3]
    assert first['y'] == 0 < index['y']
    assert nested['y'] < index['y']


@pytest.mark.parametrize('prefix', [r'\!', r'\!\!\!\!\!', r'\!\!\!\!\!\!\!\!\!'])
def test_rules_have_positive_geometry_with_explicit_negative_kerns(prefix):
    from animageo.native.labels.block_fonts import RULE

    source = r'\overline{' + prefix + r'\frac{\sqrt{' + prefix + r'x}}{' + prefix + 'x}}'
    width, ascent, descent, glyphs = typeset_math(source)
    assert width > 0 and ascent > 0 and descent > 0
    bars = [g for g in glyphs if g['code'] == RULE]
    assert len(bars) == 3
    for bar in bars:
        x0, y0, x1, y1 = bar['ink']
        assert bar['scaleX'] == pytest.approx(x1 - x0)
        assert bar['scaleX'] > 0
        assert bar['scaleY'] == pytest.approx(y1 - y0)
        assert bar['scaleY'] > 0


def test_tall_parentheses_and_radical_use_unstretched_caps():
    from animageo.native.labels.block_fonts import RULE, glyph_slot

    # Delimiters outside this nest exceed the last single-glyph size at 10pt.
    body = 'x'
    for _ in range(14):
        body = r'\frac{1}{' + body + '}'
    for lhs, rhs, expected in [
        (r'\left(', r'\right)', {0x30, 0x40, 0x31, 0x41}),
        (r'\left[', r'\right]', {0x32, 0x34, 0x33, 0x35}),
        (r'\left\{', r'\right\}', {0x38, 0x3C, 0x3A, 0x39, 0x3D, 0x3B}),
        (r'\sqrt{', '}', {0x76, 0x74}),
    ]:
        _, ascent, descent, glyphs = typeset_math(lhs + body + rhs, True)
        caps = {}
        for g in glyphs:
            if g['code'] == RULE:
                continue
            font, slot = glyph_slot(g['code'])
            if font == 'cmex10' and slot in expected:
                caps[slot] = g
        assert ascent + descent > 3
        assert set(caps) == expected
        assert all(v['scaleX'] == v['scaleY'] == 1 for v in caps.values())


def test_negative_leading_kern_does_not_lengthen_rules_or_fragment():
    """Normalize ink to the fragment origin after respecting signed math advance."""
    negative = r'\!' * 450
    for expression in (r'\overline{%sx}', r'\sqrt{%sx}', r'\frac{%sx}{1}'):
        ref_width, a, d, ref = typeset_math(expression % '')
        width, ascent, descent, glyphs = typeset_math(expression % negative)
        # The leading sidebearing may be trimmed with the negative kern.
        assert width == pytest.approx(ref_width, abs=0.04)
        assert (ascent, descent) == pytest.approx((a, d))
        assert [g['code'] for g in glyphs] == [g['code'] for g in ref]
        for positioned, expected in zip(glyphs, ref):
            assert positioned['ink'] == pytest.approx(expected['ink'], abs=0.04)
