"""Normalized GeoGebra Point(path, number) is a dependent point."""
import math

import pytest

from animageo import native
from tests.native.ggb_synth import command, element, expression, point
from tests.native.test_native_bridge import bridge_values, same_as_evaluate
from tests.native.test_native_ggb_degenerate import checked, circle, coords
from tests.native.test_native_ggb_inline import eid, imported
from tests.native.test_native_tangency_import import producer


def paths():
    return (point('O', 0., 0.) + point('A', 2., 0.) + point('B', 0., 2.)
            + command('Circle', ['O', 'A'], ['c']) + circle('c', 0., 0., 2.)
            + command('CircleArc', ['O', 'A', 'B'], ['a'])
            + element('conicpart', 'a', extra='<matrix A0="1" A1="1" A2="-4" A3="0" A4="0" A5="0"/>')
            + command('Segment', ['O', 'A'], ['s']) + coords('segment', 's', 0., 2., 0.))


def parameter_body():
    return (paths() + command('Point', ['c', 't'], ['P']) + point('P', 2., 0.)
            + command('Point', ['a', 't'], ['Q']) + point('Q', math.sqrt(2), math.sqrt(2))
            + command('Point', ['s', 't'], ['R']) + point('R', 1., 0.)
            + element('numeric', 't', extra='<value val="0.5"/>'))


@pytest.mark.parametrize('t', [-1., 0., .25, .5, .75, 1., 2.])
def test_one_late_number_drives_all_three_paths(t):
    doc, rows = imported(parameter_body())
    checked(rows, 'P', 'Q', 'R')
    for name, path in zip('PQR', 'cas'):
        assert eid(rows, name) not in doc['inputs']
        assert rows[name]['depends_on'] == [path, 't']
        op = producer(doc, rows, name)
        assert op['op'] == 'point.at_parameter'
        assert op['args'] == {'path': {'kind': 'ref', 'elementId': eid(rows, path)},
                              'parameter': {'kind': 'ref', 'elementId': eid(rows, 't')}}
    restored = native.load(native.dumps(doc))
    assert native.min_registry_version(restored) == '1.17'
    inputs = {eid(rows, 't'): {'kind': 'number', 'value': t},
              eid(rows, 'A'): {'kind': 'point', 'value': [4., 0.]}}
    states = native.evaluate(restored, inputs=inputs).elements
    u = min(1., max(0., t))
    for name, angle in [('P', math.tau * u - math.pi), ('Q', math.pi / 2 * u)]:
        assert states[eid(rows, name)]['value'] == pytest.approx(dict(x=4 * math.cos(angle), y=4 * math.sin(angle)))
    assert states[eid(rows, 'R')]['value'] == pytest.approx(dict(x=4 * u, y=0.))
    construction, names, _ = bridge_values(doc, inputs=inputs)
    same_as_evaluate(construction, names, doc, inputs)


@pytest.mark.parametrize('path,t,xy', [('c', '1/4', (0., -2.)), ('a', '1+1/5', (0., 2.))])
def test_constant_uses_the_same_frame_and_introduces_no_free_input(path, t, xy):
    doc, rows = imported(paths() + command('Point', [path, t], ['P']) + point('P', *xy))
    checked(rows, 'P')
    assert rows['P']['depends_on'] == [path] and eid(rows, 'P') not in doc['inputs']
    assert producer(doc, rows, 'P')['op'] == 'point.at_parameter'


def test_undefined_parameter_propagates_and_recovers():
    doc, rows = imported(paths() + element('numeric', 'a1', extra='<value val="4"/>')
                         + expression('t', '1 / a1', 'numeric') + element('numeric', 't', extra='<value val="0.25"/>')
                         + command('Point', ['c', 't'], ['P']) + point('P', 0., -2.))
    checked(rows, 'P')
    for value, expected in [(0., 'undefined'), (2., 'defined')]:
        result = native.evaluate(doc, inputs={eid(rows, 'a1'): {'kind': 'number', 'value': value}})
        assert result.elements[eid(rows, 'P')]['state'] == expected


def test_a_sector_is_not_silently_interpreted_as_an_arc():
    body = paths().replace('CircleArc', 'CircleSector')
    doc, rows = imported(body + command('Point', ['a', '0.5'], ['P']) + point('P', 1., 1.))
    assert rows['P']['category'] != 'editable' and not rows['P']['native_ids']
