"""Gliders on proved circular traces use the saved view's sampling scale."""
import math

import pytest

from animageo import native
from animageo.native.kernel import paths
from animageo.native.kernel.evaluate import path_frame
from tests.native.conftest import DocBuilder, num, path_input, point_input, ref
from tests.native.test_native_bridge import bridge_values, same_as_evaluate


def locus_doc(turns=1, scale=40., *, phase=44.25, bad=False):
    b = DocBuilder('ggb-locus', registry_version='1.17')
    b.free('A', 0., 0.).free('B', 1., 0.).circle('c', 'A', 'B').on_path('P', 'c', 2.)
    if turns == 1 and not bad:
        b.midpoint('T', 'A', 'P')
    else:
        x, y = ({'fn': axis, 'args': [{'ref': 0}]} for axis in 'xy')
        ast = {'pair': [
            {'op': '-', 'args': [{'op': '*', 'args': [x, x]}, {'op': '*', 'args': [y, y]}]},
            {'op': '*', 'args': [{'num': 1. if bad else 2.}, {'op': '*', 'args': [x, y]}]},
        ]}
        b.op('op_T', 'point.expression', {'expr': {'kind': 'expr', 'ast': ast},
                                          'refs': {'kind': 'list', 'items': [ref('P')]}},
             [('point', 'T', 'point')])
    b.op('op_L', 'locus.of_point', {'trace': ref('T'), 'mover': ref('P')}, [('locus', 'L', 'locus')])
    b.op('op_Q', 'point.on_ggb_locus', {'path': ref('L'), 'scaleX': num(scale),
                                        'scaleY': num(scale), 'turns': num(turns)}, [('point', 'Q', 'point')])
    b.doc['inputs']['Q'] = path_input(phase)
    return b.doc


def frame_of(doc, **changes):
    states = native.evaluate(doc, inputs={k: point_input(*v) for k, v in changes.items()})
    return path_frame('L', doc['elements'], doc['operations'], states.elements, states.tolerances.scale,
                      operation=doc['operations']['op_Q'])


@pytest.mark.parametrize('turns,scale,size', [(1, 40., 158), (2, 40., 158), (2, 70., 283)])
def test_view_dependent_chords_start_at_negative_pi_and_follow_absolute_indices(turns, scale, size):
    doc = locus_doc(turns, scale)
    assert native.validate(doc) == []
    f = frame_of(doc)
    assert f.kind == 'polyline' and len(f.vertices) == size
    assert native.min_registry_version(doc) == '1.17'
    checked = native.load(native.dumps(doc))
    first = -math.pi + 1e-8
    r = .5 if turns == 1 else 1.

    def expected(t):
        return (r*math.cos(turns*t), r*math.sin(turns*t))

    assert f.vertices[0] == pytest.approx(expected(first), abs=1e-14)
    # The high scale already splits the last doubling before the angular cap.
    index = 23 if size == 158 else 24
    assert f.vertices[index] == pytest.approx(expected(-math.pi + 2**23 * 1e-8), abs=1e-12)
    step = math.tau/128 if size == 158 else 2**21 * 1e-8
    assert f.vertices[index+1] == pytest.approx(expected(-math.pi + 2**23 * 1e-8 + step), abs=1e-12)
    q = native.evaluate(checked).elements['Q']
    assert q['value'] == pytest.approx(paths.point_at(f, 44.25))
    assert paths.point_at(f, -4.) == paths.point_at(f, 0.)
    assert paths.point_at(f, 1e4) == paths.point_at(f, size - 1.)
    assert max(max(abs(x-y) for x, y in zip(a, b)) * scale for a, b in zip(f.vertices, f.vertices[1:])) <= 5.
    c, names, _ = bridge_values(doc)
    same_as_evaluate(c, names, doc, {})


def test_projection_drag_and_seeking_use_the_first_nearest_link_and_recover_the_index():
    doc = locus_doc(2, 40., phase=203.125)
    dense = {'B': point_input(1.35, 0.)}
    sparse = frame_of(doc)
    assert len(sparse.vertices) == 158
    before = native.evaluate(doc).elements['Q']['value']
    assert before == pytest.approx(paths.point_at(sparse, 157.))
    richer = frame_of(doc, B=(1.35, 0.))
    assert len(richer.vertices) == 286
    assert native.evaluate(doc, inputs=dense).elements['Q']['value'] == pytest.approx(paths.point_at(richer, 203.125))
    point = paths.point_at(sparse, 31.5)
    xy = point['x'], point['y']
    assert native.project(doc, 'Q', xy) == pytest.approx(31.5)
    assert native.project(doc, 'L', xy) < 1.
    assert native.drag(doc, {}, 'Q', xy)['inputs']['Q'] == pytest.approx(path_input(31.5))
    assert native.evaluate(doc, inputs={'B': point_input(0., 0.)}).elements['Q']['state'] == 'undefined'
    assert native.evaluate(doc).elements['Q']['value'] == before
    assert doc['inputs']['Q']['value'] == 203.125
    assert native.check(doc).results['op_Q:on_path'] == 'passed'


@pytest.mark.parametrize('turns,scale,bad', [(2, 40., True), (3, 40., False), (1, 0., False),
                                             (1, -2., False), (2, 1e5, False), (1, 1e20, False)])
def test_unproved_profile_bad_scale_and_sampling_overflow_do_not_create_a_path(turns, scale, bad):
    doc = locus_doc(turns, scale, bad=bad)
    evaluated = native.evaluate(doc)
    assert evaluated.elements['L']['state'] == 'defined'
    assert evaluated.elements['Q']['reason'] == 'invalid_parameter'
    assert native.project_input(doc, 'Q', (1., 2.)) is None


def test_a_collapsed_trace_has_no_admissible_chord():
    doc = locus_doc(2)
    args = doc['operations']['op_T']['args']
    args['expr']['ast'] = {'op': '-', 'args': [{'ref': 0}, {'ref': 0}]}
    assert native.evaluate(doc).elements['Q']['reason'] == 'degenerate_locus'
    assert native.project(doc, 'Q', (0., 0.)) is None


def locus_scene(name):
    turns = 1 if name == 'ggb_locus_single' else 2
    doc = locus_doc(turns, phase=44.25 if turns == 1 else 203.125)
    doc['documentId'] = name
    if name == 'ggb_locus_collapsed':
        doc['operations']['op_T']['args']['expr']['ast'] = {'op': '-', 'args': [{'ref': 0}, {'ref': 0}]}
        return {'format': 'animageo-parity/v1', 'id': name, 'document': doc, 'cases': [{'name': 'point'}]}
    if turns == 1:
        # The same path cannot certify a two-turn frame. The last case
        # would require more than 4096 vertices even at the initial scale.
        for suffix, count, scale in [('wrong', 2, 40.), ('overflow', 1, 1e5)]:
            op = doc['operations']['op_Q']
            oid = 'op_' + suffix
            doc['operations'][oid] = dict(op, id=oid, args=dict(op['args'], turns=num(count), scaleX=num(scale),
                                                               scaleY=num(scale)),
                                         outputs=[{'elementId': suffix, 'slot': 'point'}])
            doc['elements'][suffix] = dict(doc['elements']['Q'], id=suffix, displayName=suffix,
                                           producer={'operationId': oid, 'slot': 'point'})
            doc['inputs'][suffix] = path_input(1.)
    return {'format': 'animageo-parity/v1', 'id': name, 'document': doc, 'cases': [
        {'name': 'saved'},
        {'name': 'dense', 'inputs': {'B': point_input(1.35, 0.)}},
        {'name': 'move-point', 'inputs': {'Q': path_input(31.5)}},
        {'name': 'missing', 'inputs': {'B': point_input(0., 0.)}},
        {'name': 'restore', 'inputs': {'B': point_input(1., 0.)}},
    ]}


@pytest.mark.parametrize('name', ['ggb_locus_single', 'ggb_locus_double', 'ggb_locus_collapsed'])
def test_adaptive_locus_fixture(name):
    import json

    from animageo.native import parity
    from animageo.native._fixture_compare import same_fixture
    from tests.native.conftest import NATIVE_DIR

    path = NATIVE_DIR / 'parity/v1/ggb' / (name + '.json')
    saved = json.loads(path.read_text(encoding='utf-8'))
    assert same_fixture(saved, parity.generate_scene(locus_scene(name)))
    assert parity.verify_fixture(saved) == []


def test_locus_glider_is_editable_but_cannot_meet_an_additional_line():
    doc = locus_doc()
    before = native.dumps(doc)
    condition = {'statement': {'kind': 'on', 'point': {'ref': 'Q'}, 'object': {'pair': ['A', 'B']}},
                 'mode': 'construct'}
    result = native.apply_condition(doc, condition, receiver='Q')
    assert result.refusal.code == 'unsupported_condition'
    assert native.dumps(doc) == before
