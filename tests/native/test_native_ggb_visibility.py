"""Saved show conditions affect appearance without becoming live dependencies."""
from xml.sax.saxutils import quoteattr

import pytest

from tests.native.ggb_synth import command, element, expression, ggb_bytes, point
from tests.native.test_native_l5_ggb import _import


@pytest.mark.parametrize(('raw', 'policy', 'expected'), [
    (True, 'remap:{False: True}', None),   # saved condition beats a raw remap miss
    (False, 'remap:{False: True}', True),  # a hit is an explicit decision
    (True, 'const:None', None),
])
def test_appearance_visibility_only_patches_explicit_decisions(raw, policy, expected):
    from animageo import native
    from animageo.native.convert import resolve_ggb_appearance

    data = ggb_bytes(point('V', 4., 7., show=raw, extra='<condition showObject="false"/>'))
    doc, report = native.from_ggb(data, id_namespace='02e35446-8fa4-4f2c-aaa1-04e7d95de25a', style_input=True)
    row = report['elements'][0]
    eid = row['native_ids'][0]
    assert doc['appearance'][eid]['visible'] is False
    patch = resolve_ggb_appearance(row['ggb_style_input'], {'import': {'policy': {'visible': policy}}},
                                   native_type='point')
    if expected is None:
        assert 'visible' not in patch and 'visible' not in patch['sources']
    else:
        assert patch['visible'] is expected and patch['sources']['visible'] == 'policy'
        doc['appearance'][eid]['visible'] = patch['visible']
    assert native.resolve_paint(doc)['elements'][eid]['drawn'] is bool(expected)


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
    assert items['gate']['category'] == 'interactive'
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


def test_report_records_typed_visibility_references_and_reverse_boolean_ids():
    body = (element('boolean', 'gate', extra='<value val="true"/>')
            + element('boolean', 'extra', extra='<value val="false"/>')
            + element('numeric', 'n', extra='<value val="4"/>')
            + element('numeric', 'x', extra='<value val="99"/>')
            + point('P', 2., 3.)
            + point('V', 4., 7., extra='<condition showObject="gate &amp;&amp; x(P) &lt; n || extra"/>')
            + point('W', 1., 7., extra='<condition showObject="gate ∧ ¬gate"/>')
            + point('Z', 2., 7., extra='<condition showObject="extra ? unknown"/>'))
    _, report = _import(ggb_bytes(body))
    items = {e['ggb_name']: e for e in report['elements']}
    assert items['V']['visibility_condition'] == {
        'expression': 'gate && x(P) < n || extra',
        'refs': [{'ggb_name': 'gate', 'ggb_type': 'boolean'},
                 {'ggb_name': 'P', 'ggb_type': 'point'},
                 {'ggb_name': 'n', 'ggb_type': 'numeric'},
                 {'ggb_name': 'extra', 'ggb_type': 'boolean'}],
        'value': True,
    }
    assert items['W']['visibility_condition']['value'] is False
    assert items['Z']['visibility_condition'] == {
        'expression': 'extra ? unknown', 'refs': [{'ggb_name': 'extra', 'ggb_type': 'boolean'}], 'value': None,
    }
    assert report['boolean_dependents'] == {
        'gate': [{'ggb_name': n, 'native_ids': items[n]['native_ids']} for n in ('V', 'W')],
        'extra': [{'ggb_name': n, 'native_ids': items[n]['native_ids']} for n in ('V', 'Z')],
    }
    assert all(items[n]['depends_on'] == [] for n in ('V', 'W', 'Z'))
