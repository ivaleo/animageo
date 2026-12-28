"""Fixed ranks and saved-output binding for intersections of named graphs."""
import pytest

from animageo import native
from tests.native.conftest import num, point_input, ref
from tests.native.ggb_synth import command, point
from tests.native.test_native_function_analysis_import import function, number, producer, undefined
from tests.native.test_native_ggb_degenerate import coords
from tests.native.test_native_ggb_inline import eid, imported


def graphs():
    return number('a', 4.) + function('x^2') + function('a+0*x', label='g')


def pair_body():
    return (graphs() + command('Intersect', ['f', 'g', '1'], ['P']) + point('P', -2., 4.)
            + command('Intersect', ['g', 'f', '2'], ['Q']) + point('Q', 2., 4.))


def graph_line_body(*, reverse=False):
    args = ['l', 'f'] if reverse else ['f', 'l']
    return (function('x^2') + point('A', 2., 0.) + point('B', 2., 1.)
            + command('Line', ['A', 'B'], ['l']) + coords('line', 'l', -1., 0., 2.)
            + command('Intersect', args, ['P']) + point('P', 2., 4.))


def test_indexed_pair_keeps_ranks_across_contact_disappearance_and_return():
    doc, rows = imported(pair_body())
    assert all(x['category'] == 'editable' for x in rows.values())
    assert native.dump(native.load(native.dumps(doc))) == doc
    for n, name in enumerate(('P', 'Q'), 1):
        op = producer(doc, rows, name)
        assert op['op'] == 'intersect.function_function'
        assert op['args']['count'] == num(n)
        assert op['outputs'][0]['slot'] == f'point.{n}'
        assert eid(rows, name) not in doc['inputs']
    for a in (1., 0., -1., 9.):
        ev = native.evaluate(doc, inputs={eid(rows, 'a'): num(a)}).elements
        for name, sign in [('P', -1), ('Q', 1)]:
            state = ev[eid(rows, name)]
            if a < 0:
                assert state['state'] == 'undefined' and state['reason'] == 'no_intersection'
            else:
                assert state['value'] == pytest.approx({'x': sign*a**.5, 'y': a}, abs=1e-8)


def test_unindexed_saved_positive_root_and_grouped_reversed_pair():
    for outputs in (['P'], ['P', 'Q']):
        body = graphs() + command('Intersect', ['f', 'g'], outputs) + point('P', 2., 4.)
        if len(outputs) == 2:
            body += point('Q', -2., 4.)
        doc, rows = imported(body)
        assert all(x['category'] == 'editable' for x in rows.values())
        op = producer(doc, rows, 'P')
        assert op['args']['count'] == num(2)
        assert doc['elements'][eid(rows, 'P')]['producer']['slot'] == 'point.2'
        if len(outputs) == 2:
            assert op == producer(doc, rows, 'Q')
            assert doc['elements'][eid(rows, 'Q')]['producer']['slot'] == 'point.1'


@pytest.mark.parametrize('reverse', [False, True])
def test_vertical_and_sloped_lines_keep_both_live_inputs(reverse):
    doc, rows = imported(graph_line_body(reverse=reverse))
    assert all(x['category'] == 'editable' for x in rows.values())
    op = producer(doc, rows, 'P')
    assert op['op'] == 'intersect.function_line'
    assert op['args'] == {'line': ref(eid(rows, 'l')), 'function': ref(eid(rows, 'f')), 'count': num(1)}
    for x, y in [(-2., 4.), (0., 0.), (3., 9.)]:
        ev = native.evaluate(doc, inputs={eid(rows, 'A'): point_input(x, 0.),
                                          eid(rows, 'B'): point_input(x, 3.)})
        assert ev.elements[eid(rows, 'P')]['value'] == pytest.approx({'x': x, 'y': y})
    ev = native.evaluate(doc, inputs={eid(rows, 'A'): point_input(-1., 4.), eid(rows, 'B'): point_input(1., 4.)})
    assert ev.elements[eid(rows, 'P')]['value'] == pytest.approx({'x': -2., 'y': 4.})


def test_mismatched_index_and_absent_rank_are_not_rebound_by_current_value():
    doc, rows = imported(graphs() + command('Intersect', ['f', 'g', '1'], ['P']) + point('P', 2., 4.)
                         + command('Intersect', ['f', 'g', '3'], ['Q']) + undefined('Q'))
    assert rows['P']['reason'] == 'value_mismatch'
    assert producer(doc, rows, 'P')['outputs'][0]['slot'] == 'point.1'
    assert rows['Q']['category'] == 'editable'
    assert native.evaluate(doc).elements[eid(rows, 'Q')]['reason'] == 'branch_absent'


@pytest.mark.parametrize('extra', [['0'], ['1.5'], ['101'], ['a'], ['a+1'], ['1', '2'], ['9'*120]])
def test_unsupported_signatures_refuse_saved_coordinates(extra):
    _, rows = imported(graphs() + command('Intersect', ['f', 'g', *extra], ['P']) + point('P', 2., 4.))
    assert rows['P']['category'] != 'editable' and rows['P']['native_ids'] == []
    assert rows['P']['reason'] == 'unsupported_signature'


def test_two_off_grid_roots_and_contact_have_the_same_live_operands():
    c = .1234567
    body = number('a', 0.) + function('(x-0.1234567)^2') + function('a+0*x', label='g')
    for i, name in enumerate(('P', 'Q'), 1):
        body += command('Intersect', ['f', 'g', str(i)], [name]) + point(name, c, 0.)
    doc, rows = imported(body)
    assert all(x['category'] == 'editable' for x in rows.values())
    for value in (.37, 0., .0783):
        states = native.evaluate(doc, inputs={eid(rows, 'a'): num(value)}).elements
        for name, sign in [('P', -1.), ('Q', 1.)]:
            state = states[eid(rows, name)]
            assert state['value'] == pytest.approx({'x': c+sign*value**.5, 'y': value}, abs=1e-8)
            if value == 0:
                assert state['detail']['multiplicity'] == 2


def test_unindexed_contact_cannot_prove_which_slot_a_single_saved_name_follows():
    body = function('x^2') + function('0*x', label='g')
    _, rows = imported(body + command('Intersect', ['f', 'g'], ['P']) + point('P', 0., 0.))
    assert rows['P']['reason'] == 'unsupported_signature'
    assert rows['P']['native_ids'] == []


def test_explicit_domain_and_search_window_refuse_outside_candidates():
    body = (command('Function', ['x^2', '0', '3'], ['f'])
            + '<element type="function" label="f"/>' + function('4+0*x', label='g')
            + command('Intersect', ['f', 'g', '1'], ['P']) + point('P', 2., 4.))
    doc, rows = imported(body)
    assert rows['P']['value_check'] == 'passed'
    doc['viewDefaults']['bounds'] = [-.1, -.1, .1, .1]
    assert native.evaluate(doc).elements[eid(rows, 'P')]['reason'] == 'no_intersection'


@pytest.mark.parametrize('kind,cmd', [('ray', 'Ray'), ('segment', 'Segment')])
def test_straight_parts_retain_carrier_rank_outside_the_visible_part(kind, cmd):
    body = (function('x^2') + point('A', 0., 4.) + point('B', 3., 4.)
            + command(cmd, ['A', 'B'], ['l']) + coords(kind, 'l', 0., 3., -12.)
            + command('Intersect', ['l', 'f'], ['P']) + point('P', 2., 4.))
    doc, rows = imported(body)
    assert rows['P']['category'] == 'editable'
    assert producer(doc, rows, 'P')['outputs'][0]['slot'] == 'point.2'
    ev = native.evaluate(doc, inputs={eid(rows, 'B'): point_input(-3., 4.)})
    assert ev.elements[eid(rows, 'P')]['reason'] == 'outside_part'
