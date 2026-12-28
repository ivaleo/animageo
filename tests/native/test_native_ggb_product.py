"""An exact point on one sheet of a clipped, imported distance-product curve."""
import math

import pytest

from animageo import native
from animageo.native.kernel import paths
from tests.native.conftest import DocBuilder, num, path_input, point_input, ref
from tests.native.test_native_bridge import bridge_values, same_as_evaluate
from tests.native.test_native_ggb_locus_grid import frame_of, locus_doc
from tests.native.test_native_ggb_product_kernel import QUAD, phase


def product_doc(component=0, t=1.25, *, bounds=(-10., -10., 10., 10.)):
    b = DocBuilder('distance-product', bounds=bounds, registry_version='1.17')
    for name, xy in zip('ABCD', QUAD):
        b.free(name, *xy)
    b.op('op_L', 'locus.distance_product_ggb', {n.lower(): ref(n) for n in 'ABCD'}, [('locus', 'L', 'locus')])
    b.op('op_Q', 'point.on_ggb_product', {'path': ref('L'), 'component': num(component)},
         [('point', 'Q', 'point')])
    b.doc['inputs']['Q'] = path_input(t)
    return b.doc


@pytest.mark.parametrize('component', [0, 1])
def test_live_branches_bridge_and_free_projection_across_the_cut(component):
    doc = product_doc(component)
    assert native.validate(doc) == []
    assert native.min_registry_version(doc) == '1.17'
    assert native.dump(native.load(native.dumps(doc))) == doc
    assert all(native.registry().get(name)['moduleGroup'] == 'locus'
               for name in ('locus.distance_product_ggb', 'point.on_ggb_product'))
    f = frame_of(doc)
    assert paths.parameter_range(f) == (0., math.tau)
    assert paths.outside(f) == 'wrap'
    assert native.check(doc).results['op_Q:on_path'] == 'passed'
    assert any(i.code == 'unprintable_operation' for i in native.print_commands(doc).issues)
    for t in (.01, -2., 3.7, 6*math.pi+.23):
        inp = {'Q': path_input(t)}
        states = native.evaluate(doc, inputs=inp).elements
        curve = states['L']['value']
        assert curve['range'] == [0., 2*math.tau] and not curve['closed']
        assert curve['product'] == QUAD
        point = states['Q']['value']
        xy = point['x'], point['y']
        assert phase(QUAD, complex(*xy)) == pytest.approx(complex(math.cos(t), math.sin(t)))
        assert native.project(doc, 'Q', xy) == pytest.approx(t % math.tau, abs=1e-9)
        assert native.drag(doc, {}, 'Q', xy)['inputs']['Q'] == pytest.approx(path_input(t % math.tau))
        assert 0 <= native.project(doc, 'L', xy) <= 1
        c, names, _ = bridge_values(doc, inp)
        same_as_evaluate(c, names, doc, inp)


def test_pole_coincident_anchors_and_topology_change_return_the_same_component():
    doc = product_doc(0, 0.)
    assert native.evaluate(doc).elements['Q']['reason'] == 'out_of_domain'
    assert native.evaluate(product_doc(1, 0.)).elements['Q']['value'] == pytest.approx({'x': 15., 'y': 0.})
    doc = product_doc(1)
    before = native.evaluate(doc).elements['Q']
    for xy in [QUAD[0], [-3., -4.], [-3., -3.]]:
        inp = {'D': point_input(*xy)}
        states = native.evaluate(doc, inputs=inp).elements
        assert states['L']['reason'] == 'degenerate_locus' and states['Q']['reason'] == 'upstream'
        assert native.project_input(doc, 'Q', [0., 0.], inputs=inp) is None
    reverse = {n: point_input(*p) for n, p in zip('ABCD', QUAD[1:]+QUAD[:1])}
    assert native.evaluate(doc, inputs=reverse).elements['Q']['state'] == 'defined'
    assert native.evaluate(doc).elements['Q'] == before


def test_clipping_entirely_outside_the_window_does_not_remove_an_exact_point_in_the_bridge():
    d = product_doc(bounds=(200., 20., 201., 21.))
    ev = native.evaluate(d).elements
    assert ev['L']['value']['points'] == [None]
    assert ev['Q']['state'] == 'defined'
    c, names, _ = bridge_values(d, {})
    same_as_evaluate(c, names, d, {})


@pytest.mark.parametrize('component', [-1., 2., 1.5])
def test_invalid_component_never_selects_another_branch(component):
    doc = product_doc(component)
    assert native.evaluate(doc).elements['Q']['reason'] == 'invalid_parameter'
    assert native.project_input(doc, 'Q', [1., 1.]) is None


def test_no_parameter_leakage_between_circular_and_product_loci():
    first, second = product_doc(), locus_doc()
    first['operations']['op_Q'], second['operations']['op_Q'] = (
        second['operations']['op_Q'], first['operations']['op_Q'])
    for doc in (first, second):
        assert native.validate(doc) == []
        assert native.evaluate(doc).elements['Q']['reason'] == 'invalid_parameter'
        assert native.project_input(doc, 'Q', [1., 1.]) is None


def test_a_second_path_without_a_registered_intersection_preserves_the_original():
    doc = product_doc()
    statement = {'kind': 'eq', 'left': {'len': {'pair': ['A', 'Q']}}, 'right': {'num': 4.}}
    assert any(r['elementId'] == 'Q' and r['ok'] for r in native.condition_candidates(doc, statement))
    result = native.apply_condition(doc, {'statement': statement, 'mode': 'construct'}, receiver='Q')
    assert result.refusal.code == 'unsupported_condition'
    assert native.dump(result.document) == doc


def test_product_uses_the_native_scale_and_only_explicit_gaps_break_a_branch():
    from animageo.native.kernel.bridge import locus_runs

    doc = product_doc()
    scene, names, _ = bridge_values(doc)
    curve = scene.objectByName(names.by_id['L']).data
    assert curve._native_locus_scale == native.evaluate(doc).tolerances.scale
    samples = [[0., 1.], [2., 3.], None, [2.01, 3.], [2.02, 4.]]
    assert locus_runs({'points': samples, 'product': QUAD}, 1.)[1] == [2]
    assert locus_runs({'points': samples}, 1.)[1] == [1, 2, 3]


def phase_track(start, end, direction='short'):
    return {'version': 2, 'keyframes': [
        {'t': 0., 'values': {'Q': {'tparam': start}}},
        {'t': 1., 'values': {'Q': {'tparam': end, 'direction': direction}}, 'easing': 'linear'},
    ]}


@pytest.mark.parametrize('component', [0, 1])
@pytest.mark.parametrize('start,end', [(6.2, .1), (.1, 6.2)])
@pytest.mark.parametrize('direction', ['short', 'long', 'cw', 'ccw'])
def test_only_the_oval_interpolates_across_the_phase_cut(component, start, end, direction):
    from tests.native.test_native_l3a4_timeline import _classic_at

    doc = product_doc(component)
    track = phase_track(start, end, direction)
    bridge = native.timeline_to_bridge(doc, track)
    if component and direction in ('short', 'cw' if start < end else 'ccw'):
        end += -math.tau if start < end else math.tau
    assert bridge['keyframes'][1]['values']['e_Q']['tparam'] == pytest.approx(end)
    for t in (0., .25, .5, .75, 1.):
        value = start + (end-start)*t
        assert native.sample_timeline(doc, track, t)['inputs']['Q']['value'] == pytest.approx(value)
        current = native.evaluate(doc, inputs={'Q': path_input(value)}).elements['Q']['value']
        classic, names = _classic_at(doc, bridge, t)
        assert list(classic.element(names.by_id['Q']).data.coords) == pytest.approx([current['x'], current['y']])


def test_a_literal_crossing_of_infinity_is_not_shortened_on_the_open_branch():
    doc = product_doc(0)
    track = phase_track(-.1, .1)
    assert native.evaluate(doc, timeline=track, t=.5).elements['Q']['reason'] == 'out_of_domain'
