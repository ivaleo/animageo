"""XML and classic definitions share an order of computation, independent of paint order."""
import math
import uuid

import pytest

from animageo import native
from tests.native.ggb_synth import command, element, expression, ggb_bytes, point
from tests.native.test_native_l5_ggb import NS, _by_name, _import


def number(label, value, formula=None):
    return ((expression(label, formula) if formula else '')
            + element('numeric', label, show=False, extra=f'<value val="{value}"/>'))


def circle(label, radius, saved):
    return (command('Circle', ['O', radius], [label]) + element('conic', label, extra=(
        f'<matrix A0="1" A1="1" A2="{-saved ** 2}" A3="0" A4="0" A5="0"/>')))


@pytest.mark.parametrize('order', ['abdOc', 'abdOcu', 'aubdOc', 'adbuOc', 'aOcdbu'])
def test_deferred_expressions_and_commands_keep_their_names_and_live_inputs(order):
    parts = {'a': number('a', 1), 'b': number('b', .5, '(a + 1)/4'),
             'd': number('d', math.pi/3, 'acos(b)'), 'O': point('O', 0., 0.),
             'c': circle('c', 'd', math.pi/3), 'u': number('u', 4, 'a + 3')}
    data = ggb_bytes(''.join(parts[n] for n in order))
    doc, report = _import(data)
    rows = _by_name(report)
    assert list(rows) == list(order)
    assert all(e['category'] == 'editable' for e in rows.values()), rows
    ids = {name: e['native_ids'][0] for name, e in rows.items()}
    assert set(doc['inputs']) == {ids['a'], ids['O']}
    assert [doc['operations'][doc['elements'][ids[n]]['producer']['operationId']]['seq']
            for n in order] == list(range(1, len(order) + 1))
    assert native.from_ggb(data, id_namespace=NS, mode='strict')[0] == doc
    assert {eid: doc['bindings']['legacyNames'][eid] for eid in ids.values()} == {
        str(uuid.uuid5(NS, f'el:ggb:{n}')): n for n in order}
    reopened = native.load(native.dumps(doc))
    for a in (1., 2., 5., 0., 1.):
        scene = native.evaluate(reopened, inputs={ids['a']: {'kind': 'number', 'value': a}}).elements
        b = (a + 1)/4
        assert scene[ids['b']]['value']['value'] == pytest.approx(b)
        if b > 1:
            assert scene[ids['d']]['reason'] == 'out_of_domain'
            assert scene[ids['c']]['reason'] == 'upstream'
        else:
            assert scene[ids['d']]['value']['value'] == pytest.approx(math.acos(b))
            assert scene[ids['c']]['value']['r'] == pytest.approx(math.acos(b))


def test_cycle_and_missing_reference_are_not_free_values_or_unsupported_overloads():
    body = (number('a', 1) + number('b', 2, 'sqrt(d)') + number('d', 4, 'sqrt(b)')
            + number('k', 7, 'sqrt(missing)') + number('f', 2, 'floor(a)') + point('O', 0., 0.)
            + circle('c', 'b', 2.) + command('Segment', ['O', 'absent'], ['s']) + element('segment', 's')
            + number('u', 4, 'a + 3'))
    doc, report = _import(ggb_bytes(body))
    rows = _by_name(report)
    assert {e['ggb_name'] for e in rows.values() if e['native_ids']} == {'O', 'u', 'a'}
    assert {w['ggb_name'] for w in report['warnings'] if w['code'] == 'dependency_cycle'} == {'b', 'd'}
    assert {w['ggb_name'] for w in report['warnings'] if w['code'] == 'missing_reference'} == {'k', 's'}
    assert rows['f']['reason'] == 'formula_unsupported' and rows['c']['category'] == 'closure'
    assert native.validate(native.load(native.dumps(doc))) == []


def test_self_reference_is_a_cycle_even_if_the_classic_parser_retains_a_snapshot():
    _, report = _import(ggb_bytes(number('n', 2, 'n + 1')))
    assert not _by_name(report)['n']['native_ids']
    assert any(w['code'] == 'dependency_cycle' and w['ggb_name'] == 'n' for w in report['warnings'])


def test_a_later_free_number_supplies_an_earlier_classic_placeholder():
    doc, report = _import(ggb_bytes(number('b', 3, 'a + 1') + number('a', 2)))
    a, b = (_by_name(report)[k]['native_ids'][0] for k in ('a', 'b'))
    assert doc['inputs'] == {a: {'kind': 'number', 'value': 2.}}
    ev = native.evaluate(native.load(native.dumps(doc)), inputs={a: {'kind': 'number', 'value': -2.}})
    assert ev.elements[b]['value']['value'] == -1.
