"""A GeoGebra intersection can scale the direction of a line through it."""
import pytest

from animageo import native
from tests.native.ggb_synth import command, point
from tests.native.test_native_bridge import bridge_values, same_as_evaluate
from tests.native.test_native_ggb_degenerate import checked, coords
from tests.native.test_native_ggb_inline import eid, imported
from tests.native.test_native_ggb_line_parameter import move, on_line


def intersecting_lines():
    return (point('A', 0., 0.) + point('B', 2., 0.)
            + point('C', 1., -1.) + point('D', 1., 1.) + point('R', 3., 4.)
            + command('Line', ['A', 'B'], ['f']) + coords('line', 'f', 0., 2., 0.)
            + command('Line', ['C', 'D'], ['g']) + coords('line', 'g', -2., 0., 2.)
            + command('Intersect', ['f', 'g'], ['Q']) + coords('point', 'Q', 4., 0., 4.))


def intersection_body():
    return (intersecting_lines()
            + command('OrthogonalLine', ['Q', 'f'], ['h']) + coords('line', 'h', -8., 0., 8.)
            + on_line('h', 1., 2.)
            + command('OrthogonalLine', ['R', 'h'], ['j']) + coords('line', 'j', 0., -8., 32.)
            + command('Point', ['j'], ['W']) + point('W', 1., 4.))


def test_glider_inherits_the_signed_intersection_weight_through_nested_lines():
    from animageo.geo.lib_elements import Point
    doc, rows = imported(intersection_body())
    checked(rows, 'P', 'Q', 'W')
    p, w, d = (eid(rows, key) for key in ('P', 'W', 'D'))
    assert doc['inputs'][p]['value'] == pytest.approx(.25)
    assert doc['inputs'][w]['value'] == pytest.approx(.25)
    classic, names, _ = bridge_values(doc)
    for x, y, u, v in [(1., 3., 1., 4.), (3., 3., 1.5, 4.), (3., -1., None, None),
                       (1., -3., 1., -2.), (1., 1., 1., 2.)]:
        inputs = move(rows, 'D', x, y)
        actual = native.evaluate(doc, inputs=inputs).elements
        classic.update(names.by_id[d], Point([x, y]))
        classic.rebuild()
        same_as_evaluate(classic, names, doc, inputs)
        if u is None:
            assert actual[p]['state'] == actual[w]['state'] == 'undefined'
            assert native.project_input(doc, p, (1., 2.), inputs=inputs) is None
        else:
            assert actual[p]['value'] == pytest.approx({'x': u, 'y': v})
            assert actual[w]['value'] == pytest.approx({'x': 3. - v, 'y': 4.})
            assert native.project(doc, p, (u, v), inputs=inputs) == pytest.approx(.25)
            assert native.drag(doc, inputs, w, (3. - 2 * v, 5.))['inputs'][w]['value'] == pytest.approx(.5)


def test_parallel_through_the_intersection_preserves_the_same_signed_weight():
    body = (intersecting_lines() + command('Line', ['Q', 'f'], ['k']) + coords('line', 'k', 0., 8., 0.)
            + on_line('k', 3., 0.))
    doc, rows = imported(body)
    checked(rows, 'P', 'Q')
    inputs = move(rows, 'D', 1., -3.)
    assert native.evaluate(doc, inputs=inputs).elements[eid(rows, 'P')]['value'] == pytest.approx(dict(x=-1., y=0.))
