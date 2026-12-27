"""Follow a verified common point instead of assuming a fixed root order."""
import pytest

from animageo import native
from tests.native.ggb_synth import command, point
from tests.native.test_native_bridge import bridge_values, same_as_evaluate
from tests.native.test_native_ggb_conics import conic_body
from tests.native.test_native_ggb_degenerate import checked, circle, evaluate
from tests.native.test_native_ggb_inline import eid, imported
from tests.native.test_native_ggb_linear_angles import linear


def producer(doc, eid):
    return doc['operations'][doc['elements'][eid]['producer']['operationId']]


def cc_body(reverse=False, swap=False):
    inputs = ['d', 'c'] if reverse else ['c', 'd']
    outputs = ['Q', 'P'] if swap else ['P', 'Q']
    return (point('O', 1., 0.) + point('T', 0., 1.) + point('A', 0., 0.)
            + command('Circle', ['O', 'A'], ['c']) + circle('c', 1, 0, 1)
            + command('Circle', ['T', 'A'], ['d']) + circle('d', 0, 1, 1)
            + command('Intersect', inputs, outputs) + point('P', 0., 0.) + point('Q', 1., 1.)
            + linear('Segment', ['P', 'Q'], 's', (-1, 1, 0)))


@pytest.mark.parametrize('reverse', [True, False])
@pytest.mark.parametrize('swap', [True, False])
def test_common_point_and_other_root_keep_name_at_reversal_contact_and_recovery(reverse, swap):
    doc, items = imported(cc_body(reverse, swap))
    checked(items, *items)
    doc = native.load(native.dumps(doc)).data
    p, q, a, s = (eid(items, n) for n in 'PQAs')
    assert producer(doc, p)['op'] == 'intersect.nearest'
    assert producer(doc, p)['args']['near']['elementId'] == a
    assert producer(doc, q)['op'] == 'intersect.other_than'
    assert producer(doc, q)['args']['known']['elementId'] == a
    classic, names, _ = bridge_values(doc)
    from animageo.geo.lib_elements import Point
    for xy, answer in [((0, -1), (1, -1)), ((-1, 0), (0, 0)), ((1, 0), None), ((0, 1), (1, 1))]:
        ev = evaluate(doc, items, T=xy)
        classic.update(names.by_id[eid(items, 'T')], Point(list(xy)))
        classic.rebuild()
        same_as_evaluate(classic, names, doc, {eid(items, 'T'): {'kind': 'point', 'value': list(xy)}})
        if answer is None:
            assert all(ev.elements[obj]['state'] == 'undefined' for obj in (p, q, s))
        else:
            assert ev.elements[p]['value'] == pytest.approx(dict(x=0., y=0.))
            assert ev.elements[q]['value'] == pytest.approx(dict(x=answer[0], y=answer[1]))
            assert ev.elements[s]['value']['b'] == pytest.approx(answer)


def lc_body(reverse=False, saved=(-1.2, 1.6), through='A'):
    return (point('O', 0., 0.) + point('A', 2., 0.) + point('B', 0., 1.)
            + (point('U', 2., 0.) if through == 'U' else '')
            + command('Circle', ['O', 'A'], ['c']) + circle('c', 0, 0, 2)
            + linear('Line', [through, 'B'], 'g', (-1, -2, 2))
            + command('Intersect', (['c', 'g'] if reverse else ['g', 'c']) + ['2'], ['Q'])
            + point('Q', *saved))


@pytest.mark.parametrize('reverse', [True, False])
@pytest.mark.parametrize('known', [True, False])
def test_indexed_second_keeps_its_distinctness_gate_with_either_verified_root(reverse, known):
    doc, items = imported(lc_body(reverse, (2., 0.) if known else (-1.2, 1.6)))
    checked(items, 'Q')
    q = eid(items, 'Q')
    gate = producer(doc, q)
    assert gate['op'] == 'point.expression'
    root = gate['args']['refs']['items'][0]['elementId']
    assert producer(doc, root)['op'] == ('intersect.nearest' if known else 'intersect.other_than')
    assert doc['elements'][root]['origin'] == {'kind': 'auto', 'source': gate['id']}
    assert evaluate(doc, items, B=(2., 1.)).elements[q]['state'] == 'undefined'
    assert evaluate(doc, items, B=(4., 1.)).elements[q]['value'] == pytest.approx(
        dict(x=2., y=0.) if known else dict(x=-1.2, y=-1.6))


@pytest.mark.parametrize('reverse', [True, False])
def test_line_through_a_glider_on_the_conic_tracks_the_other_point(reverse):
    inputs = ['q', 'g'] if reverse else ['g', 'q']
    body = (conic_body() + command('Point', ['q'], ['P']) + point('P', 0., 2.)
            + point('A', 0., 0.) + point('B', 0., 1.)
            + linear('Line', ['A', 'B'], 'l', (-1, 0, 0))
            + linear('Line', ['P', 'l'], 'g', (-1, 0, 0))
            + command('Intersect', inputs + ['2'], ['R']) + point('R', 0., -2.))
    doc, items = imported(body)
    checked(items, 'q', 'P', 'g', 'R')
    e = eid(items, 'R')
    op = producer(doc, e)
    assert op['op'] == 'intersect.other_than'
    assert op['args']['known']['elementId'] == eid(items, 'P')
    assert evaluate(doc, items, B=(0., -1.)).elements[e]['value'] == pytest.approx(dict(x=0., y=-2.))
    assert evaluate(doc, items, B=(1., 0.)).elements[e]['value'] == pytest.approx(dict(x=0., y=2.))


def test_incidental_coincidence_does_not_create_a_reference():
    doc, items = imported(lc_body(through='U'))
    checked(items, 'Q')
    q = eid(items, 'Q')
    root = producer(doc, q)['args']['refs']['items'][0]['elementId']
    assert producer(doc, root)['op'] == 'intersect.line_circle'
    moved = evaluate(doc, items, U=(0., 2.)).elements[q]
    assert moved['value'] == pytest.approx(dict(x=0., y=-2.))


def test_stale_witness_does_not_confirm_a_structural_assignment():
    doc, items = imported(lc_body(saved=(0., 3.)))
    assert items['Q']['category'] == 'differs'
    q = eid(items, 'Q')
    root = producer(doc, q)['args']['refs']['items'][0]['elementId']
    assert producer(doc, root)['op'] == 'intersect.line_circle'


def test_two_shared_points_do_not_select_an_arbitrary_reference():
    body = (point('O', 0., 0.) + command('Circle', ['O', '2'], ['c']) + circle('c', 0, 0, 2)
            + command('Point', ['c'], ['P']) + point('P', 2., 0.)
            + command('Point', ['c'], ['Q']) + point('Q', -2., 0.)
            + linear('Line', ['P', 'Q'], 'f', (0, -4, 0))
            + command('Intersect', ['f', 'c'], ['X', 'Y']) + point('X', 2., 0.) + point('Y', -2., 0.))
    doc, items = imported(body)
    checked(items, 'X', 'Y')
    assert producer(doc, eid(items, 'X'))['op'] == 'intersect.line_circle'
    assert producer(doc, eid(items, 'Y'))['op'] == 'intersect.line_circle'


def test_a_previous_intersection_proves_membership_and_the_segment_still_filters():
    body = (point('O', 0., 0.) + point('A', -3., 0.) + point('B', 3., 0.)
            + point('C', -2., -1.) + point('D', -2., 1.)
            + linear('Segment', ['A', 'B'], 's', (0, 6, 0))
            + linear('Line', ['C', 'D'], 'g', (-2, 0, -4))
            + command('Intersect', ['g', 's'], ['K']) + point('K', -2., 0.)
            + command('Circle', ['O', 'K'], ['c']) + circle('c', 0, 0, 2)
            + command('Intersect', ['s', 'c', '2'], ['R']) + point('R', 2., 0.))
    doc, items = imported(body)
    checked(items, *items)
    r = eid(items, 'R')
    root = producer(doc, r)['args']['refs']['items'][0]['elementId']
    assert producer(doc, root)['args']['known']['elementId'] == eid(items, 'K')
    assert evaluate(doc, items, B=(1., 0.)).elements[r]['state'] == 'undefined'
    assert evaluate(doc, items, A=(3., 0.), B=(-3., 0.)).elements[r]['value'] == pytest.approx(
        dict(x=2., y=0.))


def test_indexed_circle_point_keeps_its_incidence_through_the_tangency_gate():
    body = (point('O', 1., 0.) + point('T', 0., 1.) + point('B', 0., 0.)
            + command('Circle', ['O', '1'], ['c']) + circle('c', 1, 0, 1)
            + command('Circle', ['T', '1'], ['d']) + circle('d', 0, 1, 1)
            + command('Intersect', ['c', 'd', '2'], ['P']) + point('P', 1., 1.)
            + linear('Line', ['B', 'P'], 'g', (-1, 1, 0))
            + command('Intersect', ['d', 'g', '2'], ['R']) + point('R', 0., 0.))
    doc, items = imported(body)
    checked(items, *items)
    p, r = eid(items, 'P'), eid(items, 'R')
    assert producer(doc, p)['op'] == 'point.expression'
    root = producer(doc, r)['args']['refs']['items'][0]['elementId']
    assert producer(doc, root)['op'] == 'intersect.other_than'
    assert producer(doc, root)['args']['known']['elementId'] == p
    assert evaluate(doc, items, B=(2., 2.)).elements[r]['value'] == pytest.approx(dict(x=0., y=0.))
    assert evaluate(doc, items, T=(-1., 0.)).elements[r]['state'] == 'undefined'
    assert evaluate(doc, items, T=(0., 1.)).elements[r]['value'] == pytest.approx(dict(x=0., y=0.))


@pytest.mark.parametrize('reverse_assignment', [False, True])
def test_separate_index_commands_follow_their_saved_roots_and_keep_their_own_contact_rules(reverse_assignment):
    saved = [(0., 0.), (1., 1.)]
    if reverse_assignment:
        saved.reverse()
    body = (point('O', 1., 0.) + point('T', 0., 1.) + point('A', 0., 0.)
            + command('Circle', ['O', 'A'], ['c']) + circle('c', 1, 0, 1)
            + command('Circle', ['T', 'A'], ['d']) + circle('d', 0, 1, 1)
            + command('Intersect', ['c', 'd', '1'], ['P']) + point('P', *saved[0])
            + command('Intersect', ['c', 'd', '2'], ['Q']) + point('Q', *saved[1]))
    doc, items = imported(body)
    checked(items, 'P', 'Q')
    p, q = eid(items, 'P'), eid(items, 'Q')
    moved = evaluate(doc, items, T=(0., -1.)).elements
    for name, (x, y) in zip((p, q), saved):
        assert moved[name]['value'] == pytest.approx(dict(x=x, y=-y))
    contact = evaluate(doc, items, T=(-1., 0.)).elements
    assert contact[p]['value'] == pytest.approx(dict(x=0., y=0.))
    assert contact[q]['state'] == 'undefined'
