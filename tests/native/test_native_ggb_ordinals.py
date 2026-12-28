"""Large XML ordinals cannot be interpreted as a different output slot."""
import pytest

from animageo.native.convert import ImportRefused
from tests.native.ggb_synth import command, element, expression, ggb_bytes, point
from tests.native.test_native_l5_ggb import _by_name, _import


@pytest.mark.parametrize('name,args,kind,group', [
    ('Root', ['f'], 'point', 'function analysis'), ('Tangent', ['1', 'f'], 'line', 'tangency'),
])
def test_oversize_sparse_output_uses_the_existing_capacity_refusal(name, args, kind, group):
    body = (expression('f', 'x^2-1', 'function') + element('function', 'f')
            + command(name, args, ['P']).replace('output a0', 'output a' + '9'*5000) + element(kind, 'P'))
    with pytest.raises(ImportRefused, match=group+' output capacity exceeds 100'):
        _import(ggb_bytes(body))


def test_leading_zeroes_do_not_consume_slots_or_integer_conversion_budget():
    body = (expression('f', 'x^2-1', 'function') + element('function', 'f')
            + command('Root', ['f'], ['P']).replace('output a0', 'output a'+'0'*5000)
            + point('P', -1., 0.))
    doc, report = _import(ggb_bytes(body))
    row = _by_name(report)['P']
    assert row['category'] == 'editable'
    assert doc['elements'][row['native_ids'][0]]['producer']['slot'] == 'root.1'


@pytest.mark.parametrize('mode', ['--1', '²', '9'*5000], ids=['two-signs', 'non-decimal', 'oversize'])
def test_bad_label_mode_cannot_prevent_geometry_import(mode):
    body = point('A', 1., 2.).replace('labelMode val="0"', f'labelMode val="{mode}"')
    doc, report = _import(ggb_bytes(body))
    assert doc is not None and _by_name(report)['A']['category'] == 'editable'
    assert any(w['code'] == 'label_mode_invalid' and w['ggb_name'] == 'A' for w in report['warnings'])


def test_zero_padded_label_mode_keeps_the_original_point_and_source_mode():
    body = point('A', 1., 2.).replace('labelMode val="0"', 'labelMode val="' + '0'*5000 + '1"')
    doc, report = _import(ggb_bytes(body), style_input=True)
    assert doc is not None and _by_name(report)['A']['category'] == 'editable'
    assert not any(w['code'] == 'label_mode_invalid' for w in report['warnings'])
    assert _by_name(report)['A']['ggb_style_input']['label_mode'] == 1
