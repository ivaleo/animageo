"""Saved show conditions affect appearance without becoming live dependencies."""
from xml.sax.saxutils import quoteattr

import pytest

from tests.native.ggb_synth import command, element, expression, ggb_bytes, point
from tests.native.test_native_l5_ggb import _import


@pytest.mark.parametrize('condition, raw, expected', [
    ('gate', True, False),
    ('!gate', False, True),
    ('¬gate ∧ (n ≥ 5 || false)', False, True),
    ('false && true ∨ true', False, True),
    ('-1 < x(Q) ≤ 3 && y(Q) ≟ -2', False, True),
    ('n = 5 ∧ n ≠ 6 ∧ n > 4 ∧ s ≥ 5', False, True),
    ('false || n < 3', True, False),
    ('true', False, True),
])
def test_visibility_uses_saved_values(condition, raw, expected):
    body = (element('boolean', 'gate', show=False, extra='<value val="false"/>')
            + element('numeric', 'k', extra='<value val="2"/>')
            + expression('n', 'k + 1') + element('numeric', 'n', extra='<value val="5"/>')
            + point('P', 0., 0.) + point('Q', 3., -2.) + point('R', 3., 4.)
            + command('Segment', ['P', 'R'], ['s']) + element('segment', 's')
            + point('V', 4., 7., show=raw, extra=f'<condition showObject={quoteattr(condition)}/>'))
    doc, report = _import(ggb_bytes(body))
    items = {e['ggb_name']: e for e in report['elements']}
    assert items['gate']['reason'] == 'ui_object'
    assert items['n']['ggb_value']['value'] == 5 and items['n']['native_value']['value'] == 3
    assert items['V']['category'] == 'editable' and items['V']['depends_on'] == []
    assert doc['appearance'][items['V']['native_ids'][0]]['visible'] is expected
    assert items['V'].get('hidden', False) is not expected
    assert {'kind': 'conditional_visibility', 'count': 1, 'names': ['V']} in report['dropped']


@pytest.mark.parametrize('condition', ['missing', 'sin(0) = 0', 'x(U) > 0', 'n', 'true || missing', ''])
def test_unresolved_visibility_keeps_raw_flag_with_diagnostic(condition):
    body = (element('point', 'U', extra='<coords x="1" y="2" z="0"/>')
            + element('numeric', 'n', extra='<value val="1"/>')
            + point('V', 4., 7., show=True, extra=f'<condition showObject={quoteattr(condition)}/>'))
    doc, report = _import(ggb_bytes(body))
    v = next(e for e in report['elements'] if e['ggb_name'] == 'V')
    assert doc['appearance'][v['native_ids'][0]]['visible'] is True
    assert any(w['ggb_name'] == 'V' and w.get('code') == 'conditional_visibility_dropped'
               and repr(condition) in w.get('detail', '') for w in report['warnings'])
