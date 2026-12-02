"""Live GeoGebra constructions which change the number of distinct outputs."""
import json
import math

import pytest

from animageo import native
from animageo.native import parity
from animageo.native._fixture_compare import same_fixture
from tests.native.conftest import NATIVE_DIR
from tests.native.ggb_synth import command, element, point
from tests.native.test_native_ggb_inline import eid, imported
from tests.native.test_native_tangency_import import coefficients, producer


def coords(kind, label, x, y, z):
    return element(kind, label, extra=f'<coords x="{x}" y="{y}" z="{z}"/>')


def circle(label, x, y, r):
    matrix = (1, 1, x*x + y*y - r*r, 0, -x, -y)
    return element('conic', label, extra='<matrix ' + ' '.join(
        f'A{i}="{v}"' for i, v in enumerate(matrix)) + '/>')


def evaluate(doc, items, **changes):
    return native.evaluate(doc, inputs={eid(items, name): {'kind': 'point', 'value': list(xy)}
                                        for name, xy in changes.items()})


def checked(items, *names):
    assert [(n, items[n]['category'], items[n]['value_check']) for n in names] == [
        (n, 'editable', 'passed') for n in names]


def tangent_body():
    return (point('A', 0., 0.) + point('B', 2., 0.)
            + command('Circle', ['A', '1'], ['c']) + circle('c', 0, 0, 1)
            + command('Circle', ['B', '1'], ['d']) + circle('d', 2, 0, 1)
            # Shuffled finite witnesses must override provisional slot order.
            + command('Tangent', ['c', 'd'], ['i1', 'top', 'i2', 'bottom'])
            + coords('line', 'i1', 1, 0, -1) + coords('line', 'top', 0, 3, -3)
            + coords('line', 'i2', -2, 0, 2) + coords('line', 'bottom', 0, -1, -1))


def test_common_tangents_match_as_a_group_and_split_after_motion():
    doc, items = imported(tangent_body())
    names = ('i1', 'top', 'i2', 'bottom')
    checked(items, *names)
    assert len({producer(doc, items, n)['id'] for n in names}) == 4
    assert {producer(doc, items, n)['op'] for n in names} == {'line.common_tangents'}
    saved = evaluate(doc, items)
    assert coefficients(saved, items, 'i1') == pytest.approx([1, 0, -1])
    assert coefficients(saved, items, 'i2') == pytest.approx([1, 0, -1])
    moved = evaluate(doc, items, B=(4, 0))
    assert coefficients(moved, items, 'top') == pytest.approx([0, 1, -1])
    assert coefficients(moved, items, 'bottom') == pytest.approx([0, 1, 1])
    slopes = sorted(coefficients(moved, items, n)[1] for n in ('i1', 'i2'))
    assert slopes == pytest.approx([-math.sqrt(3)/2, math.sqrt(3)/2])
    overlapping = evaluate(doc, items, B=(1, 0))
    assert all(overlapping.elements[eid(items, n)]['state'] == 'undefined' for n in ('i1', 'i2'))
    assert coefficients(overlapping, items, 'top') == pytest.approx([0, 1, -1])


def indexed_body(*, left=-2., height=1.):
    return (point('O', 0., 0.) + point('P', left, height) + point('Q', 2., height)
            + command('Circle', ['O', '1'], ['c']) + circle('c', 0, 0, 1)
            + command('Segment', ['P', 'Q'], ['s']) + coords('segment', 's', 0, 1, -height)
            + command('Intersect', ['s', 'c', '2'], ['J'])
            + (coords('point', 'J', 'NaN', 'NaN', 'NaN') if height == 1. else point('J', 1., 0.))
            + command('Midpoint', ['O', 'J'], ['M'])
            + (coords('point', 'M', 'NaN', 'NaN', 'NaN') if height == 1. else point('M', .5, 0.)))


def test_indexed_intersection_recovers_after_tangency_with_undefined_dependents():
    doc, items = imported(indexed_body())
    checked(items, 'J', 'M')
    assert items['J']['ggb_value']['value'] is None
    saved = evaluate(doc, items)
    assert saved.elements[eid(items, 'J')]['state'] == 'undefined'
    assert saved.elements[eid(items, 'M')]['state'] == 'undefined'
    for left in (-2., .25):
        secant = evaluate(doc, items, P=(left, 0), Q=(2, 0))
        assert secant.elements[eid(items, 'J')]['value'] == {'x': 1., 'y': 0.}
        assert secant.elements[eid(items, 'M')]['value'] == {'x': .5, 'y': 0.}


def test_indexed_intersection_does_not_hide_unexpected_defined_value():
    body = indexed_body(height=0.).replace(point('J', 1., 0.), coords('point', 'J', 'NaN', 'NaN', 'NaN'))
    _, items = imported(body)
    assert items['J']['category'] == 'differs' and items['J']['reason'] == 'value_mismatch'


def test_indexed_intersection_preserves_a_finite_saved_contact_witness():
    body = indexed_body()
    for label in ('J', 'M'):
        body = body.replace(coords('point', label, 'NaN', 'NaN', 'NaN'), point(label, 0., 1. if label == 'J' else .5))
    doc, items = imported(body)
    checked(items, 'J', 'M')
    assert evaluate(doc, items).elements[eid(items, 'J')]['value'] == {'x': 0., 'y': 1.}
    secant = evaluate(doc, items, P=(-2., 0.), Q=(2., 0.))
    assert secant.elements[eid(items, 'J')]['value'] == {'x': 1., 'y': 0.}


@pytest.mark.parametrize('distance', [1., 3.])
def test_indexed_circle_intersection_keeps_only_the_first_slot_at_contact(distance):
    body = (point('A', 0., 0.) + point('B', distance, 0.)
            + command('Circle', ['A', '2'], ['c']) + circle('c', 0, 0, 2)
            + command('Circle', ['B', '1'], ['d']) + circle('d', distance, 0, 1)
            + command('Intersect', ['c', 'd', '1'], ['I']) + point('I', 2., 0.)
            + command('Intersect', ['c', 'd', '2'], ['J']) + coords('point', 'J', 'NaN', 'NaN', 'NaN'))
    doc, items = imported(body)
    checked(items, 'I', 'J')
    saved = evaluate(doc, items)
    assert saved.elements[eid(items, 'I')]['value'] == {'x': 2., 'y': 0.}
    assert saved.elements[eid(items, 'J')]['state'] == 'undefined'
    secant = evaluate(doc, items, B=(2., 0.))
    assert secant.elements[eid(items, 'I')]['value']['y'] > 0
    assert secant.elements[eid(items, 'J')]['value']['y'] < 0


def test_initial_secant_keeps_saved_slot_when_index_two_does_not_match_native_order():
    body = indexed_body(height=0.).replace(point('J', 1., 0.), point('J', -1., 0.))
    body = body.replace(point('M', .5, 0.), point('M', -.5, 0.))
    doc, items = imported(body)
    checked(items, 'J', 'M')
    saved = evaluate(doc, items)
    assert saved.elements[eid(items, 'J')]['value'] == {'x': -1., 'y': 0.}
    contact = evaluate(doc, items, P=(-2., 1.), Q=(2., 1.))
    assert contact.elements[eid(items, 'J')]['state'] == 'undefined'


def point_circle_body():
    return (''.join(point(n, 2., 3.) for n in 'ABC')
            + command('Circle', ['A', 'B', 'C'], ['c']) + circle('c', 2, 3, 0)
            + command('Center', ['c'], ['O']) + point('O', 2., 3.)
            + command('Point', ['c'], ['P']) + point('P', 2., 3.)
            + command('Segment', ['A', 'P'], ['s']) + coords('segment', 's', 0, 0, 0))


def test_point_circle_is_defined_only_for_three_exactly_coincident_inputs():
    doc, items = imported(point_circle_body())
    checked(items, 'c', 'O', 'P', 's')
    saved = evaluate(doc, items)
    assert saved.elements[eid(items, 'c')]['value'] == {'c': [2., 3.], 'r': 0.}
    assert saved.elements[eid(items, 'O')]['value'] == saved.elements[eid(items, 'P')]['value'] == {
        'x': 2., 'y': 3.}
    assert saved.elements[eid(items, 's')]['value']['length'] == 0.
    for b, c in [((2. + 1e-12, 3), (2, 3)), ((4, 3), (6, 3))]:
        collinear = evaluate(doc, items, B=b, C=c)
        assert collinear.elements[eid(items, 'c')]['reason'] == 'collinear_points'
        assert all(collinear.elements[eid(items, n)]['state'] == 'undefined' for n in ('O', 'P'))
    moved = evaluate(doc, items, B=(4, 3), C=(2, 5))
    assert moved.elements[eid(items, 'O')]['value'] == {'x': 3., 'y': 4.}
    assert moved.elements[eid(items, 'c')]['value']['r'] == pytest.approx(math.sqrt(2))
    assert moved.elements[eid(items, 'P')]['state'] == 'defined'


def test_zero_carrier_segment_still_checks_the_length_of_a_rebuilt_segment():
    body = (point('A', 0., 0.) + point('B', 2., 0.)
            + command('Midpoint', ['A', 'B'], ['M']) + point('M', 0., 0.)
            + command('Segment', ['A', 'M'], ['s']) + coords('segment', 's', 0, 0, 0))
    _, items = imported(body)
    assert all(items[n]['reason'] == 'value_mismatch' for n in ('M', 's'))


def collapsed_polygon_body():
    return (point('A', -8., 0.) + point('E', -8., 2.)
            + command('Segment', ['A', 'E'], ['s']) + coords('segment', 's', 1, 0, 8)
            + command('Point', ['s'], ['B']) + point('B', -8., -1e-16)
            + command('Polygon', ['A', 'B', '4'], ['p', 's1', 's2', 's3', 's4', 'C', 'D'])
            + element('polygon', 'p') + coords('segment', 's1', 1e-16, 0, 8e-16)
            + coords('segment', 's2', -1e-16, 0, -8e-16)
            + coords('segment', 's3', 0, 0, 0) + coords('segment', 's4', 0, 0, 0)
            + point('C', -8., 0.) + point('D', -8., 0.))


def test_collapsed_polygon_checks_vertices_and_side_endpoints_instead_of_noisy_carriers():
    doc, items = imported(collapsed_polygon_body())
    sides = ('s1', 's2', 's3', 's4')
    checked(items, 'p', *sides, 'C', 'D')
    assert items['s1']['ggb_value'] == {'kind': 'segment', 'value': [[-8., 0.], [-8., -1e-16]]}
    saved = evaluate(doc, items)
    assert saved.elements[eid(items, 'p')]['value'] == {'vertices': [[-8., 0.]] * 4, 'area': 0.}
    for n in sides:
        assert saved.elements[eid(items, n)]['value'] == {'a': [-8., 0.], 'b': [-8., 0.], 'length': 0.}
    moved = native.evaluate(doc, inputs={eid(items, 'B'): {'kind': 'pathParameter', 'value': 1.}})
    vertices = ((-8., 0.), (-8., 2.), (-10., 2.), (-10., 0.))
    for k, n in enumerate(sides):
        value = moved.elements[eid(items, n)]['value']
        assert value['a'] == pytest.approx(vertices[k])
        assert value['b'] == pytest.approx(vertices[(k+1) % 4])
        assert value['length'] == pytest.approx(2.)


def test_regular_polygon_side_does_not_override_an_explicitly_undefined_carrier():
    body = collapsed_polygon_body().replace(coords('segment', 's3', 0, 0, 0),
        coords('segment', 's3', 'NaN', 'NaN', 'NaN'))
    _, items = imported(body)
    assert items['s3']['ggb_value']['value'] is None
    assert items['s3']['reason'] == 'value_mismatch'


PARITY_CASES = {
    'ggb_common_tangent_contact': (tangent_body, {
        'separated': {'B': ('point', [4., 0.])},
        'overlapping': {'B': ('point', [1., 0.])},
    }),
    'ggb_indexed_circle_contact': (indexed_body, {
        'secant': {'P': ('point', [-2., 0.]), 'Q': ('point', [2., 0.])},
        'first_root_outside': {'P': ('point', [.25, 0.]), 'Q': ('point', [2., 0.])},
    }),
    'ggb_point_circle': (point_circle_body, {
        'collinear': {'B': ('point', [4., 3.]), 'C': ('point', [6., 3.])},
        'triangle': {'B': ('point', [4., 3.]), 'C': ('point', [2., 5.])},
    }),
    'ggb_collapsed_regular_polygon': (collapsed_polygon_body, {
        'square': {'B': ('pathParameter', 1.)},
    }),
}


def parity_scene(name):
    body, changes = PARITY_CASES[name]
    doc, items = imported(body())
    assert all(e['category'] == 'editable' for e in items.values())
    doc['documentId'] = name
    cases = [{'name': 'saved'}] + [
        {'name': label, 'inputs': {eid(items, key): {'kind': kind, 'value': value}
                                   for key, (kind, value) in change.items()}}
        for label, change in changes.items()]
    return {'format': 'animageo-parity/v1', 'id': name, 'document': doc, 'cases': cases}


@pytest.mark.parametrize('name', PARITY_CASES)
def test_synthetic_degeneracy_matches_parity_fixture(name):
    fixture_path = NATIVE_DIR / 'parity/v1/ggb' / (name + '.json')
    fixture = json.loads(fixture_path.read_text(encoding='utf-8'))
    assert same_fixture(fixture, parity.generate_scene(parity_scene(name)))
    assert parity.verify_fixture(fixture) == []
