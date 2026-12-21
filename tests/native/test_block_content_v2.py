"""Structured blocks retain the editable spelling and never infer mathematics."""
import pytest

from animageo import native


def block(*runs):
    return {'version': 'text-block/v2', 'paragraphs': [{'runs': list(runs)}]}


def test_literal_boundaries_and_no_implicit_upgrade():
    content = block({'kind': 'text', 'text': r'$f$ {0} %v \input{x} <b>'},
                    {'kind': 'text', 'text': '−', 'bold': False, 'italic': True, 'size': 1},
                    {'kind': 'break'}, {'kind': 'break'}, {'kind': 'text', 'text': 'Ё', 'bold': True},
                    {'kind': 'inline_math', 'latex': r'\frac12+\sqrt9', 'size': 0.5},
                    {'kind': 'display_math', 'latex': r'\angle ABC=90^{\circ}'})
    content['paragraphs'].insert(0, {'runs': []})
    result = native.validate_text_block(content)
    assert result == content
    assert native.text_block_plain_text(result) == (
        '\n\n' + r'$f$ {0} %v \input{x} <b>−' + '\n\nЁ' + r'\frac12+\sqrt9\angle ABC=90^{\circ}')
    result['paragraphs'][1]['runs'][1]['size'] = 2
    assert result != content
    old = native.normalize_text_block(native.text_block_plain_text(content))
    assert old['version'] == 'text-block/v1'
    assert native.validate_text_block(old) == old
    with pytest.raises(ValueError):
        native.validate_text_block(dict(content, version='text-block/v1'))


@pytest.mark.parametrize('run', [
    None, [], {}, {'kind': ['break']}, {'kind': 'text', 'text': ''}, {'kind': 'break', 'text': 'x'},
    {'kind': 'text', 'text': 'a\rb'}, {'kind': 'text', 'text': 'a\tb'}, {'kind': 'text', 'text': '\ud800'},
    {'kind': 'text', 'text': 'abc', 'bold': 1}, {'kind': 'text', 'text': 'A', 'italic': None},
    {'kind': 'text', 'text': 't', 'size': True}, {'kind': 'text', 'text': 0},
    {'kind': 'text', 'text': 't', 'size': float('nan')}, {'kind': 'text', 'text': 't', 'html': '<b>'},
    {'kind': 'inline_math', 'latex': 'x', 'italic': False}, {'kind': 'inline_math', 'latex': 'x', 'bold': True},
    {'kind': 'display_math', 'latex': 'x', 'size': 0.4}, {'kind': 'display_math', 'latex': 'x', 'size': 4.1},
    {'kind': 'inline_math', 'latex': 'x', 'source': 'x'}, {'kind': 'ref', 'elementId': 'n'},
])
def test_closed_run_shapes(run):
    with pytest.raises(native.TextBlockError) as exc:
        native.validate_text_block(block({'kind': 'break'}, run))
    detail = exc.value.to_dict()
    assert detail['code'] == 'invalid_text_block'
    assert (detail['paragraphIndex'], detail['runIndex']) == (0, 1)
    assert detail['path'].startswith('/paragraphs/0/runs/1')


@pytest.mark.parametrize('latex', [r'\foo{x}', r'x^{}', r'\frac{1}{', r'\frac{a}{}', r'\frac{a}',
    r'\input{a}', r'\begin{array}a\end{array}', r'<b>x</b>', '$x$', '^^', 'x' * 1001, None, 7])
def test_formula_refusal_points_to_source(latex):
    source = block({'kind': 'text', 'text': 'Дано '}, {'kind': 'inline_math', 'latex': latex})
    source['paragraphs'].insert(0, {'runs': []})
    with pytest.raises(native.TextBlockError) as exc:
        native.validate_text_block(source)
    detail = exc.value.to_dict()
    assert detail['code'] == 'invalid_formula'
    assert detail['path'] == '/paragraphs/1/runs/1/latex'
    assert (detail['paragraphIndex'], detail['runIndex']) == (1, 1)
    assert isinstance(detail['index'], int) and detail['index'] >= 0
    with pytest.raises(native.TextBlockError) as standalone:
        native.validate_text_formula(latex)
    assert standalone.value.index == detail['index']


def test_v2_limits_and_closed_content():
    plain = block({'kind': 'text', 'text': 'a' * 20000})
    assert native.validate_text_block(plain) == plain
    math = block(*[{'kind': 'inline_math', 'latex': 'x'} for _ in range(100)])
    assert native.validate_text_block(math) == math
    assert native.validate_text_formula(r'\frac12+\sqrt9') == r'\frac12+\sqrt9'
    for malformed in [dict(plain, paragraphs=[]), dict(plain, paragraphs=[{'runs': []}] * 201),
                      dict(plain, paragraphs=[{'runs': [], 'other': True}]), dict(plain, source='y'),
                      dict(plain, paragraphs=[*plain['paragraphs'], {'runs': []}]),
                      block(*([{'kind': 'break'}] * 20001)), block(*math['paragraphs'][0]['runs'],
                                                               {'kind': 'display_math', 'latex': 'x'})]:
        with pytest.raises(ValueError):
            native.validate_text_block(malformed)
    with pytest.raises(native.TextBlockError) as exc:
        native.validate_text_block(dict(plain, version='text-block/v900'))
    assert (exc.value.code, exc.value.path) == ('needs_newer_registry', '/version')


def test_top_level_v2_refusals_also_have_structured_diagnostics():
    content = block({'kind': 'text', 'text': 'x'})
    for value in (dict(content, raw='unused'), {'version': 'text-block/v2'}):
        with pytest.raises(native.TextBlockError) as error:
            native.validate_text_block(value)
        assert error.value.to_dict()['code'] == 'invalid_text_block'
    # The future shape might have different fields. Never report a
    # malformed v1 document for an unrecognized content version.
    with pytest.raises(native.TextBlockError) as error:
        native.validate_text_block({'version': 'text-block/v3', 'body': []})
    assert (error.value.code, error.value.path) == ('needs_newer_registry', '/version')
