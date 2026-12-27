"""Opt-in GeoGebra controls use typed native references and a closed grammar."""
import math
from xml.sax.saxutils import quoteattr

import pytest

from animageo import native
from tests.native.conftest import number_input, point_input
from tests.native.ggb_synth import command, element, expression, ggb_bytes, point
from tests.native.test_native_ggb_degenerate import coords
from tests.native.test_native_ggb_inline import eid
from tests.native.test_native_l5_ggb import _by_name, _import
from tests.native.test_native_tangency_import import producer


def checkbox(name='gate', value=False, extra=''):
    return element('boolean', name, extra=f'<value val="{str(value).lower()}"/><checkbox fixed="false"/>{extra}')


def governed(name, condition, *, show=False):
    return point(name, 1., 2., show=show, extra=f'<condition showObject={quoteattr(condition)}/>')


def live(body, **kwargs):
    doc, report = _import(ggb_bytes(body), live_controls=True, **kwargs)
    return doc, report, _by_name(report)


def live_body():
    return (checkbox() + element('numeric', 'n', extra='<value val="2"/>') + point('P', 0., 0.)
            + governed('A', 'gate ∧ n ≥ 2') + governed('B', '¬gate ∨ n = 1', show=True)
            + governed('C', '-3 < x(P) < 3 && y(P) ≠ 1', show=True))


def test_controls_are_opt_in_and_round_trip_as_a_native_input_and_typed_rules():
    old, legacy = _import(ggb_bytes(live_body()))
    assert _by_name(legacy)['gate']['category'] == 'interactive'
    assert legacy['interactivity'] == ['checkbox', 'condition']
    assert not any('showIf' in a or 'control' in a for a in old['appearance'].values())
    assert native.has('from_ggb.live_controls')
    doc, report, rows = live(live_body(), mode='strict')
    assert report['summary']['editable'] == 6 and 'interactivity' not in report
    assert not any(d['kind'] == 'conditional_visibility' for d in report['dropped'])
    assert not any(w['code'] == 'conditional_visibility_dropped' for w in report['warnings'])
    assert rows['gate']['ggb_value'] == {'kind': 'boolean', 'value': False}
    gate, n, p, a, c = [eid(rows, name) for name in ('gate', 'n', 'P', 'A', 'C')]
    assert doc['appearance'][gate]['control'] == {'kind': 'checkbox'}
    assert doc['inputs'][gate] == number_input(0.)
    op = producer(doc, rows, 'gate')
    assert op['op'] == 'number.free'
    assert op['args'] == {'min': number_input(0.), 'max': number_input(1.), 'step': number_input(1.)}
    assert doc['appearance'][a]['visible'] is True and rows['A']['hidden'] is True
    assert rows['A']['depends_on'] == []
    assert report['boolean_dependents']['gate'] == [
        {'ggb_name': name, 'native_ids': rows[name]['native_ids']} for name in ('A', 'B')]
    assert doc['appearance'][a]['showIf'] == {
        'version': 1, 'refs': [gate, n], 'ast': {'and': [
            {'cmp': '=', 'args': [{'ref': 0, 'field': 'value'}, {'num': 1}]},
            {'cmp': '>=', 'args': [{'ref': 1, 'field': 'value'}, {'num': 2}]}]}}
    assert doc['appearance'][c]['showIf']['refs'] == [p]
    restored = native.load(native.dumps(doc))
    assert native.min_registry_version(restored) == '1.17'
    for val, step, x, y, expected in [
            (0., 2., 0., 0., [False, True, True]), (1., 2., 0., 1., [True, False, False]),
            (1., 1., -3., 0., [False, True, False]), (1., 1.1, 3., 0., [False, False, False]),
            (1., 3., -2.999, 0., [True, False, True])]:
        ev = native.evaluate(restored, inputs={gate: number_input(val), n: number_input(step), p: point_input(x, y)})
        assert [ev.elements[eid(rows, name)]['visible'] for name in 'ABC'] == expected


def test_empty_control_only_document_keeps_its_checkbox_and_name():
    doc, report, rows = live(checkbox(value=True))
    assert report['summary']['editable'] == 1 and 'interactivity' not in report
    gate = eid(rows, 'gate')
    assert doc['inputs'][gate] == number_input(1.)
    assert doc['elements'][gate]['displayName'] == 'gate'


def test_geometric_fields_and_degree_literals_are_typed():
    body = (point('A', 1., 0.) + point('O', 0., 0.) + point('B', 0., 1.)
            + command('Angle', ['A', 'O', 'B'], ['delta'])
            + element('angle', 'delta', extra=f'<value val="{math.pi/2}"/>')
            + command('Segment', ['A', 'B'], ['s']) + coords('segment', 's', -1., -1., 1.)
            + command('Polygon', ['O', 'A', 'B'], ['shape']) + element('polygon', 'shape')
            + governed('P', 'delta ≥ 90° && s > 1 && shape >= 0.5'))
    doc, _, rows = live(body)
    p = eid(rows, 'P')
    rule = doc['appearance'][p]['showIf']
    assert rule['refs'] == [eid(rows, name) for name in ('delta', 's', 'shape')]
    assert native.evaluate(doc).elements[p]['visible'] is True
    assert native.evaluate(doc, inputs={eid(rows, 'B'): point_input(.5, 1.)}).elements[p]['visible'] is False


@pytest.mark.parametrize('text', ['gate && unknown', 'sin(1) > 0', 'x(gate) > 1', 'n', 'n > 1; true',
                                  '!(gate == true)', 'gate || ' + ' && '.join(['true']*33)])
def test_unrepresentable_conditions_keep_a_saved_flag_and_a_diagnostic(text):
    doc, report, rows = live(checkbox() + element('numeric', 'n', extra='<value val="1"/>')
                             + governed('A', text, show=False) + governed('B', '!gate', show=True))
    assert 'showIf' not in doc['appearance'][eid(rows, 'A')]
    assert 'showIf' in doc['appearance'][eid(rows, 'B')]
    assert {'kind': 'conditional_visibility', 'count': 1, 'names': ['A']} in report['dropped']
    assert any(w.get('ggb_name') == 'A' and w['code'] == 'conditional_visibility_dropped'
               for w in report['warnings'])
    if rows['A']['visibility_condition']['value'] is None:
        assert 'condition' not in report.get('interactivity', [])


def test_computed_or_scripted_booleans_never_become_independent_inputs():
    body = (expression('b', 'true', 'boolean') + checkbox('b', True)
            + checkbox('c', False, '<javascript val="unknown()"/>')
            + governed('P', 'b || c'))
    doc, report, rows = live(body)
    assert all(not rows[n]['native_ids'] for n in ('b', 'c'))
    assert 'showIf' not in doc['appearance'][eid(rows, 'P')]
    assert 'script' in report['interactivity']
    assert all('unknown()' not in str(data) for data in (doc, report))


@pytest.mark.parametrize('bad', [None, [], {'kind': 'toggle'}, {'kind': 'checkbox', 'action': 'noop'}])
def test_editing_the_control_payload_by_hand_requires_a_matching_input(bad):
    doc, _, rows = live(checkbox() + point('P', 2., 1.))
    gate, p = eid(rows, 'gate'), eid(rows, 'P')
    doc['appearance'][gate]['control'] = bad
    with pytest.raises(native.LoadError):
        native.load(doc)
    del doc['appearance'][gate]['control']
    doc['appearance'][p]['control'] = {'kind': 'checkbox'}
    with pytest.raises(native.LoadError):
        native.load(doc)


def test_checkbox_range_and_free_status_are_checked_on_load_and_redefinition():
    doc, _, rows = live(checkbox() + point('O', 0., 0.) + point('A', 1., 0.))
    gate = eid(rows, 'gate')
    op = producer(doc, rows, 'gate')
    replacement = {'op': 'measure.distance',
                   'args': {s: {'kind': 'ref', 'elementId': eid(rows, n)} for s, n in zip(('point', 'to'), ('O', 'A'))}}
    changed = native.redefine(doc, op['id'], replacement)
    assert changed.effects['removed']['control'] == [gate]
    assert 'control' not in changed.document.data['appearance'][gate]
    op['args']['max']['value'] = 2.
    with pytest.raises(native.LoadError):
        native.load(doc)
