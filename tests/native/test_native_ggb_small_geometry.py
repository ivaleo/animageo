"""Small XML overloads stay live when their parent points move."""
import pytest

from animageo import native
from tests.native.ggb_synth import command, element, point
from tests.native.test_native_ggb_inline import eid, imported
from tests.native.test_native_ggb_line_equation import line
from tests.native.test_native_ggb_linear_angles import linear


def dragged(doc, items, moved, xy):
    inputs = native.drag(doc, {}, eid(items, moved), xy)['inputs']
    return native.evaluate(doc, inputs=inputs).elements


@pytest.mark.parametrize('expr, x, y', [('(2 - 1) / 5', 2., 3.), ('-2/3', 1., 1.), ('1 + 1/5', 6., 11.)])
def test_constant_point_on_segment_is_not_a_free_glider(expr, x, y):
    body = (point('A', 1., 1.) + point('B', 6., 1.)
            + linear('Segment', ['A', 'B'], 's', (0, 5, -5))
            + command('Point', ['s', expr], ['P']) + point('P', x, 1.))
    doc, items = imported(body)
    assert items['P']['category'] == 'editable' and items['P']['value_check'] == 'passed'
    assert items['P']['depends_on'] == ['s'] and eid(items, 'P') not in doc['inputs']
    moved = dragged(doc, items, 'B', (1., 11.))
    assert moved[eid(items, 'P')]['value'] == pytest.approx(dict(x=1., y=y))


def test_segment_endpoint_is_a_point_scaled_about_the_origin_by_triangle_area():
    body = (point('A', 1., 1.) + point('B', 3., 1.) + point('C', 1., 4.)
            + linear('Segment', ['A', '(B * Polygon[A, B, C])'], 's', (-2, 8, -6)))
    doc, items = imported(body)
    s = items['s']
    assert s['category'] == 'editable' and s['value_check'] == 'passed'
    assert set(s['depends_on']) == {'A', 'B', 'C'}

    def value(states):
        s = states[eid(items, 's')]['value']
        return s['a'], s['b']

    assert value(native.evaluate(doc).elements) == ([1., 1.], [9., 3.])
    assert value(dragged(doc, items, 'C', (1., 2.))) == ([1., 1.], [3., 1.])
    assert value(dragged(doc, items, 'C', (1., -2.))) == ([1., 1.], [9., 3.])
    assert value(dragged(doc, items, 'C', (0., 1.))) == ([1., 1.], [0., 0.])
    helpers = set(doc['elements']) - {eid(items, n) for n in ('A', 'B', 'C', 's')}
    assert helpers and all(doc['appearance'][h]['locked'] and not doc['appearance'][h]['visible']
                           for h in helpers)
    assert all(doc['elements'][h]['origin']['source'] == doc['elements'][eid(items, 's')]['producer']['operationId']
               for h in helpers)


@pytest.mark.parametrize('reversed_args', [False, True])
def test_indexed_ray_arc_matches_saved_branch_and_keeps_part_filters(reversed_args):
    args = ['r', 'arc'] if reversed_args else ['arc', 'r']
    body = (point('A', 2., 0.) + point('B', 0., 2.) + point('C', -2., 0.)
            + command('CircumcircleArc', ['A', 'B', 'C'], ['arc'])
            + element('conicpart', 'arc', extra='<matrix A0="1" A1="1" A2="-4" A3="0" A4="0" A5="0"/>')
            + point('D', 0., -3.) + point('E', 0., -1.)
            + command('Ray', ['D', 'E'], ['r']) + element('ray', 'r', extra='<coords x="-2" y="0" z="0"/>')
            + command('Intersect', [*args, '1'], ['P']) + point('P', 0., 2.)
            + linear('Segment', ['A', 'P'], 's', (-2, -2, 4)))
    doc, items = imported(body)
    assert all(items[n]['category'] == 'editable' for n in ('P', 's'))
    p, s = eid(items, 'P'), eid(items, 's')
    assert doc['elements'][p]['producer']['slot'] == 'second'
    moved = dragged(doc, items, 'B', (0., 3.))
    assert moved[p]['value'] == pytest.approx(dict(x=0., y=3.))
    assert moved[s]['value']['b'] == pytest.approx([0., 3.])
    moved = dragged(doc, items, 'E', (0., -4.))
    assert moved[p]['state'] == moved[s]['state'] == 'undefined'


def test_second_ray_arc_root_does_not_duplicate_a_tangency_after_drag():
    body = (point('A', 2., 0.) + point('B', 0., 2.) + point('C', -2., 0.)
            + command('CircumcircleArc', ['A', 'B', 'C'], ['arc'])
            + element('conicpart', 'arc', extra='<matrix A0="1" A1="1" A2="-4" A3="0" A4="0" A5="0"/>')
            + point('D', -3., 1.) + point('E', 3., 1.)
            + command('Ray', ['D', 'E'], ['r']) + element('ray', 'r', extra='<coords x="0" y="6" z="-6"/>')
            + command('Intersect', ['arc', 'r', '2'], ['P']) + point('P', 3.**0.5, 1.))
    doc, items = imported(body)
    assert items['P']['category'] == 'editable'
    p = eid(items, 'P')
    d = native.drag(doc, {}, eid(items, 'D'), (-3., 2.))['inputs']
    e = native.drag(doc, d, eid(items, 'E'), (3., 2.))['inputs']
    assert native.evaluate(doc, inputs=e).elements[p]['state'] == 'undefined'


def test_empty_equation_named_like_a_segment_is_not_imported_as_geometry():
    body = (point('A', 1., 1.) + point('B', 4., 1.) + linear('Segment', ['A', 'B'], 's', (0, 3, -3))
            + line('eq', 'rad = Segment[A, B]', (0, 0, -2)))
    doc, items = imported(body)
    eq = items['eq']
    assert eq['category'] == 'unsupported' and eq['reason'] == 'formula_unsupported'
    assert 'не задаёт прямую' in eq['detail']
    assert eq['ggb_value'] == {'kind': 'line', 'value': None} and eq['native_ids'] == []
    assert eq['depends_on'] == ['A', 'B']
    assert dragged(doc, items, 'B', (1., 5.))[eid(items, 's')]['value']['length'] == 4.
    assert 'eq' not in doc['bindings']['legacyNames'].values()
