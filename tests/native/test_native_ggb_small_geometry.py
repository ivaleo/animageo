"""Small XML overloads stay live when their parent points move."""
from copy import deepcopy

import pytest

from animageo import native
from tests.native.ggb_synth import command, element, ggb_bytes, point
from tests.native.test_native_ggb_inline import eid, imported
from tests.native.test_native_l5_ggb import NS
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


def _arc_and_ray(start, end, *, outlying=None):
    def flag(kind):
        return '<outlyingIntersections val="true"/>' if outlying == kind else ''

    dx, dy = end[0] - start[0], end[1] - start[1]
    c = dy * start[0] - dx * start[1]
    return (point('A', 2., 0.) + point('B', 0., 2.) + point('C', -2., 0.)
            + command('CircumcircleArc', ['A', 'B', 'C'], ['arc'])
            + element('conicpart', 'arc', extra=flag('arc') +
                      '<matrix A0="1" A1="1" A2="-4" A3="0" A4="0" A5="0"/>')
            + point('D', *start) + point('E', *end)
            + command('Ray', ['D', 'E'], ['r'])
            + element('ray', 'r', extra=flag('ray') + f'<coords x="{-dy}" y="{dx}" z="{c}"/>'))


@pytest.mark.parametrize('index', ['n', 'n + 0'])
def test_live_arc_ray_index_is_not_frozen(index):
    body = (_arc_and_ray((-3., 1.), (3., 1.)) + element('numeric', 'n', extra='<value val="1"/>')
            + command('Intersect', ['arc', 'r', index], ['P']) + point('P', -(3. ** .5), 1.))
    doc, items = imported(body)
    p = items['P']
    assert p['category'] == 'picture' and p['native_ids'] == []
    assert p['reason'] == 'unsupported_signature' and 'индекс' in p['detail']
    assert 'n' in p['depends_on']
    assert items['n']['category'] == 'editable'
    assert 'P' not in doc['bindings']['legacyNames'].values()


@pytest.mark.parametrize('args', [('arc', 'r'), ('r', 'arc')])
@pytest.mark.parametrize('start,end,saved', [
    ((0., -3.), (0., -1.), (0., 2.)),       # sole admissible root is carrier slot second
    ((0., 3.), (0., -1.), (0., 2.)),        # same root is now carrier slot first
    ((-3., 1.), (3., 1.), (-(3. ** .5), 1.)),  # two admissible roots
])
def test_literal_index_keeps_a_live_point_and_segment(args, start, end, saved):
    x, y = saved
    body = (_arc_and_ray(start, end) + command('Intersect', [*args, '1'], ['P']) + point('P', x, y)
            + linear('Segment', ['A', 'P'], 's', (-y, x - 2, 2 * y)))
    doc, items = imported(body)
    p, s = items['P'], items['s']
    assert p['category'] == s['category'] == 'editable'
    assert p['value_check'] == s['value_check'] == 'passed'
    assert set(p['depends_on']) == {'arc', 'r'}
    assert p['ggb_value']['value'] == [x, y]
    assert doc['elements'][eid(items, 'P')]['producer']['slot'] == 'first'
    inputs = native.drag(doc, {}, eid(items, 'D'), (-3., 1.))['inputs']
    inputs = native.drag(doc, inputs, eid(items, 'E'), (3., 1.))['inputs']
    moved = native.evaluate(native.load(native.dumps(doc)), inputs=inputs).elements
    assert moved[eid(items, 'P')]['value'] == pytest.approx(dict(x=-(3. ** .5), y=1.))
    assert moved[eid(items, 's')]['value']['b'] == pytest.approx([-(3. ** .5), 1.])


def test_carrier_slots_change_as_a_ray_moves_between_one_and_two_valid_roots():
    body = (_arc_and_ray((0., -3.), (0., -1.))
            + command('Intersect', ['arc', 'r', '1'], ['P']) + point('P', 0., 2.))
    doc, items = imported(body)
    assert items['P']['category'] == 'editable'
    # Probe the unchanged native carrier slots alongside the imported point.
    # The same sole admissible point can be in either carrier slot.
    probe = deepcopy(doc)
    outputs = [{'slot': s, 'elementId': 'probe-' + s} for s in ('first', 'second')]
    probe['operations']['probe'] = {'id': 'probe', 'op': 'intersect.line_circle', 'outputs': outputs,
        'args': {k: {'kind': 'ref', 'elementId': eid(items, n)} for k, n in [('circle', 'arc'), ('line', 'r')]}}
    for out in outputs:
        p, slot = out['elementId'], out['slot']
        probe['elements'][p] = {'id': p, 'type': 'point', 'displayName': '',
                                'producer': {'operationId': 'probe', 'slot': slot}}
    inputs = {}
    for start, end, valid in [
        ((0., -3.), (0., -1.), ['second']),
        ((0., 3.), (0., -1.), ['first']),
        ((-3., 1.), (3., 1.), ['first', 'second']),
        ((0., -3.), (0., -1.), ['second']),
    ]:
        inputs = native.drag(probe, inputs, eid(items, 'D'), start)['inputs']
        inputs = native.drag(probe, inputs, eid(items, 'E'), end)['inputs']
        states = native.evaluate(probe, inputs=inputs).elements
        assert [out['slot'] for out in outputs if states[out['elementId']]['state'] == 'defined'] == valid
        assert states[eid(items, 'P')]['value'] == states['probe-' + valid[0]]['value']


@pytest.mark.parametrize('index', ['1', '2'])
def test_tangent_arc_ray_gives_one_distinct_point_and_regains_both_after_drag(index):
    saved = point('P', 0., 2.) if index == '1' else element('point', 'P',
        extra='<coords x="NaN" y="NaN" z="NaN"/>')
    body = _arc_and_ray((-3., 2.), (3., 2.)) + command('Intersect', ['arc', 'r', index], ['P']) + saved
    doc, items = imported(body)
    p = items['P']
    assert p['category'] == 'editable' and p['value_check'] == 'passed'
    assert p['ggb_value']['value'] == ([0., 2.] if index == '1' else None)
    saved = native.evaluate(doc).elements[eid(items, 'P')]
    if index == '1':
        assert saved['detail']['multiplicity'] == 2
    else:
        assert saved['state'] == 'undefined' and saved['reason'] == 'branch_absent'
    inputs = native.drag(doc, {}, eid(items, 'D'), (-3., 1.))['inputs']
    inputs = native.drag(doc, inputs, eid(items, 'E'), (3., 1.))['inputs']
    value = native.evaluate(doc, inputs=inputs).elements[eid(items, 'P')]['value']
    assert value == pytest.approx(dict(x=(3. ** .5) * (-1 if index == '1' else 1), y=1.))


def indexed_pair_body():
    return (_arc_and_ray((-3., 1.), (3., 1.))
            + command('Intersect', ['arc', 'r', '1'], ['P']) + point('P', -(3. ** .5), 1.)
            + command('Intersect', ['r', 'arc', '2'], ['Q']) + point('Q', 3. ** .5, 1.))


def test_distinct_roots_preserve_the_verified_name_and_warn_about_branch_history():
    body = (_arc_and_ray((-3., 1.), (3., 1.))
            + command('Intersect', ['r', 'arc', '1'], ['P']) + point('P', 3. ** .5, 1.))
    doc, report = native.from_ggb(ggb_bytes(body), id_namespace=NS)
    entry = next(e for e in report['elements'] if e['ggb_name'] == 'P')
    assert entry['category'] == 'editable' and entry['value_check'] == 'passed'
    assert doc['elements'][entry['native_ids'][0]]['producer']['slot'] == 'second'
    assert any(w['code'] == 'intersection_branch_ambiguous' and w['ggb_name'] == 'P'
               for w in report['warnings'])


@pytest.mark.parametrize('start,end,valid', [
    ((0., -3.), (0., -1.), [0]),     # first carrier root misses the arc
    ((0., 1.), (2., 1.), [0]),       # first carrier root lies behind the ray
    ((3., 1.), (4., 1.), []),        # both behind the ray
    ((-3., -1.), (3., -1.), []),     # both miss the arc
    ((-3., 3.), (3., 3.), []),       # empty carrier intersection
    ((-3., 2.), (3., 2.), [0]),      # tangency
    ((-3., 1.), (3., 1.), [0, 1]),   # secant
])
def test_both_part_filters_run_before_the_distinct_root_index(start, end, valid):
    doc, items = imported(indexed_pair_body())
    inputs = native.drag(doc, {}, eid(items, 'D'), start)['inputs']
    inputs = native.drag(doc, inputs, eid(items, 'E'), end)['inputs']
    ev = native.evaluate(doc, inputs=inputs)
    assert [i for i, n in enumerate('PQ') if ev.elements[eid(items, n)]['state'] == 'defined'] == valid


@pytest.mark.parametrize('index', ['0', '3', '1.5', '1.00000000000000001', '1 + 0'])
def test_index_must_be_an_exact_literal_one_or_two(index):
    body = (_arc_and_ray((-3., 1.), (3., 1.))
            + command('Intersect', ['arc', 'r', index], ['P']) + point('P', -(3. ** .5), 1.))
    _, items = imported(body)
    assert items['P']['category'] == 'picture'
    assert items['P']['reason'] == 'unsupported_signature'


@pytest.mark.parametrize('outlying', ['ray', 'arc'])
def test_outlying_flag_on_either_part_is_not_ignored(outlying):
    body = (_arc_and_ray((-3., 1.), (3., 1.), outlying=outlying)
            + command('Intersect', ['r', 'arc', '1'], ['P']) + point('P', -(3. ** .5), 1.))
    _, items = imported(body)
    p = items['P']
    assert p['category'] == 'picture' and p['native_ids'] == []
    assert p['reason'] == 'unsupported_signature' and 'outlyingIntersections' in p['detail']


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


def test_undefined_source_diagnostics_distinguish_missing_definitions_and_live_degeneracy():
    from tests.native.test_native_l5_ggb import _check

    missing = '<coords x="NaN" y="NaN" z="1"/>'
    body = (point('A', 1., 1.) + point('B', 4., 1.) + point('C', 4., 1.)
            + element('point', 'U', extra=missing)
            + command('Line', ['B', 'C'], ['l'])
            + element('line', 'l', extra='<coords x="0" y="0" z="0"/>')
            + command('Point', ['l'], ['P']) + element('point', 'P', extra=missing)
            + line('eq', 'radius = Segment[A, B]', (0, 0, -2)))
    doc, report = native.from_ggb(ggb_bytes(body), id_namespace=NS)
    _check(doc, report)
    rows = {e['ggb_name']: e for e in report['elements']}
    assert rows['U']['category'] == 'unsupported' and rows['U']['native_ids'] == []
    assert 'нет' in rows['U']['detail'] and 'координат' in rows['U']['detail']
    assert rows['eq']['reason'] == 'formula_unsupported'
    assert 'не задаёт прямую' in rows['eq']['detail']
    assert 'Segment[' not in rows['eq']['detail']
    warnings = [(w['code'], w['ggb_name']) for w in report['warnings']
                if w['code'] in ('undefined_source_point', 'equation_zero_normal')]
    assert warnings == [('undefined_source_point', 'U'), ('equation_zero_normal', 'eq')]
    assert rows['l']['category'] == 'editable'
    assert dragged(doc, rows, 'C', (4., 2.))[eid(rows, 'l')]['state'] == 'defined'
