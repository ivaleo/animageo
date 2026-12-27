"""Imported conic points keep a reproducible axis direction of their own."""
import math

import pytest

from animageo import native
from tests.native.ggb_synth import command, ggb_bytes, point
from tests.native.test_native_bridge import bridge_values, same_as_evaluate
from tests.native.test_native_ggb_conics import conic_body, matrix
from tests.native.test_native_ggb_degenerate import checked
from tests.native.test_native_ggb_inline import eid, imported
from tests.native.test_native_l5_ggb import NS, _check
from tests.native.test_native_tangency_import import producer


def glider_body(kind='Ellipse'):
    return (conic_body(kind) + command('Point', ['q'], ['P'])
            + point('P', 3. if kind == 'Ellipse' else -3., 0.) + point('H', 0., 0.))


def five_body():
    coords = [(3., 0.), (0., 2.), (-3., 0.), (0., -2.), (1.8, 1.6)]
    return (''.join(point(n, *xy) for n, xy in zip('ABCDE', coords))
            + command('Conic', list('ABCDE'), ['q']) + matrix('q', [4, 9, -36, 0, 0, 0])
            + command('Point', ['q'], ['P']) + point('P', -1.8, 1.6))


def swap(kind):
    f = math.sqrt(5 if kind == 'Ellipse' else 13)
    return {'F': [f, 0.], 'G': [-f, 0.]}


def vertical(kind):
    f = math.sqrt(5 if kind == 'Ellipse' else 13)
    return {'F': [0., -f], 'G': [0., f], 'T': [2., 0.] if kind == 'Ellipse' else [0., 3.]}


def changed(rows, points):
    return {eid(rows, n): {'kind': 'point', 'value': xy} for n, xy in points.items()}


@pytest.mark.parametrize('kind', ['Ellipse', 'Hyperbola'])
def test_axis_anchor_is_local_reversible_and_shared_by_projection_and_export(kind):
    from animageo.geo.lib_elements import Point
    doc, rows = imported(glider_body(kind))
    checked(rows, *rows)
    p, q = eid(rows, 'P'), eid(rows, 'q')
    op = producer(doc, rows, 'P')
    assert op['op'] == 'point.on_ggb_conic'
    assert [op['args'][k] for k in ('axisX', 'axisY')] == [
        {'kind': 'number', 'value': 1.}, {'kind': 'number', 'value': 0.}]
    assert native.min_registry_version(doc) == '1.17'
    restored = native.load(native.dumps(doc))
    assert restored.inputs[p]['pathKind'] == kind.lower()
    if kind == 'Hyperbola':
        assert restored.inputs[p]['branch'] == -1
    c, names, _ = bridge_values(doc)
    x = 3. if kind == 'Ellipse' else -3.
    for changes, axis, expected in [(swap(kind), [-1., 0.], [x, 0.]), (vertical(kind), [0., 1.], [0., x])]:
        inputs = changed(rows, changes)
        result = native.evaluate(restored, inputs=inputs)
        assert result.elements[q]['value']['axis'] == pytest.approx(axis)
        assert result.elements[p]['value'] == pytest.approx(dict(x=expected[0], y=expected[1]))
        for n, pos in changes.items():
            c.update(names.by_id[eid(rows, n)], Point(pos))
        c.rebuild()
        same_as_evaluate(c, names, doc, inputs)
        projected = native.project_input(restored, p, expected, inputs=inputs)
        assert projected['pathKind'] == kind.lower()
        assert projected['value'] == pytest.approx(0., abs=1e-10)
        if kind == 'Hyperbola':
            assert projected['branch'] == -1
    assert native.evaluate(restored).elements[p]['value'] == pytest.approx(dict(x=x, y=0.))


@pytest.mark.parametrize('kind', ['Ellipse', 'Hyperbola'])
def test_drag_uses_the_oriented_frame_including_the_other_hyperbola_branch(kind):
    doc, rows = imported(glider_body(kind))
    p, q = eid(rows, 'P'), eid(rows, 'q')
    inputs = changed(rows, swap(kind))
    xy = ([3*math.cos(.5), 2*math.sin(.5)] if kind == 'Ellipse'
          else [3*math.cosh(.5), 2*math.sinh(.5)])
    result = native.drag(doc, inputs, p, xy)
    dragged = result['inputs'][p]
    assert dragged['value'] == pytest.approx(.5)
    assert dragged == native.project_input(doc, p, xy, inputs=inputs)
    assert native.project(doc, p, xy, inputs=inputs) == pytest.approx(.5)
    assert native.project(doc, q, xy, inputs=inputs) != pytest.approx(.5)
    if kind == 'Hyperbola':
        assert dragged['branch'] == 1
    value = native.evaluate(doc, inputs=result['inputs']).elements[p]['value']
    assert value == pytest.approx(dict(x=xy[0], y=xy[1]))


def test_five_point_glider_reports_the_change_of_kind_and_recovers_on_seeking():
    doc, report = native.from_ggb(ggb_bytes(five_body()), id_namespace=NS)
    _check(doc, report)
    rows = {e['ggb_name']: e for e in report['elements']}
    assert any(w['code'] == 'conic_branch_ambiguous' and w['ggb_name'] == 'P' for w in report['warnings'])
    p, q, e = (eid(rows, key) for key in 'PqE')
    assert producer(doc, rows, 'P')['op'] == 'point.on_ggb_conic'
    tm = {'version': 2, 'keyframes': [{'t': 0., 'values': {e: [1.8, 1.6]}},
                                      {'t': 1., 'values': {e: [5., 1.]}}]}
    for t in (1., 0., 1., 0.):
        ev = native.evaluate(doc, timeline=tm, t=t)
        if t:
            assert ev.elements[q]['value']['kind'] == 'hyperbola'
            assert ev.elements[p]['reason'] == 'path_kind_changed'
        else:
            assert ev.elements[p]['value'] == pytest.approx(dict(x=-1.8, y=1.6))


def test_invalid_axis_has_no_projection_and_cannot_move_the_curve():
    doc, rows = imported(glider_body())
    p, q = eid(rows, 'P'), eid(rows, 'q')
    producer(doc, rows, 'P')['args'].update({k: {'kind': 'number', 'value': 0.} for k in ('axisX', 'axisY')})
    ev = native.evaluate(doc)
    assert ev.elements[q]['state'] == 'defined'
    assert ev.elements[p]['reason'] == 'invalid_parameter'
    assert native.project_input(doc, p, (0., 2.)) is None


@pytest.mark.parametrize('kind,radius', [('Ellipse', 2.5), ('Hyperbola', 4.)])
def test_releasing_a_condition_recovers_the_full_conic_input(kind, radius):
    doc, rows = imported(glider_body(kind))
    p, h = eid(rows, 'P'), eid(rows, 'H')
    original = producer(doc, rows, 'P')
    before = doc['inputs'][p]
    spec = {'kind': 'eq', 'left': {'len': {'pair': [h, p]}}, 'right': {'num': radius}}
    result = native.apply_condition(doc, {'statement': spec, 'mode': 'construct'}, receiver=p)
    assert result.refusal is None
    origin = result.condition['receiverOrigin']
    assert origin['op'] == 'point.on_ggb_conic' and origin['args'] == original['args']
    assert origin['input'] == {'pathParameter': before['value'], 'pathKind': kind.lower(),
                               **({'branch': -1} if kind == 'Hyperbola' else {})}
    constrained = native.load(native.dumps(result.document))
    assert native.min_registry_version(constrained) == '1.17'
    constrained.data['inputs'].update(changed(rows, swap(kind)))
    ev = native.evaluate(constrained)
    xy = ev.elements[p]['value']
    released = native.release_condition(constrained, result.condition['id'], ev=ev)
    assert released.refusal is None
    after = released.document
    assert producer(after.data, rows, 'P')['args'] == original['args']
    assert after.inputs[p]['pathKind'] == kind.lower()
    assert native.evaluate(after).elements[p]['value'] == pytest.approx(xy)
    constrained.data['inputs'][h] = {'kind': 'point', 'value': [0., 50.]}
    missing = native.evaluate(constrained)
    assert missing.elements[p]['state'] == 'undefined'
    restored = native.release_condition(constrained, result.condition['id'], ev=missing)
    assert restored.document.inputs[p] == before
    assert 'restored_origin' in restored.effects['warnings']


@pytest.mark.parametrize('kind', ['Ellipse', 'Hyperbola'])
def test_line_condition_occupies_the_last_free_degree_and_restores_on_release(kind):
    doc, rows = imported(glider_body(kind))
    p = eid(rows, 'P')
    condition = {'statement': {'kind': 'on', 'point': {'ref': p},
                               'object': {'pair': [eid(rows, key) for key in 'FG']}},
                 'mode': 'construct'}
    result = native.apply_condition(doc, condition, receiver=p)
    assert result.refusal is None
    assert producer(result.document.data, rows, 'P')['op'] == 'intersect.line_conic'
    assert native.apply_condition(result.document, condition, receiver=p).refusal.code == 'too_many_conditions'
    older = dict(native.dump(result.document), operationRegistryVersion='1.16')
    assert any(i.code == 'needs_newer_registry' and i.path.endswith('/receiverOrigin/op')
               for i in native.validate(older))
    released = native.release_condition(result.document, result.condition['id'])
    assert released.refusal is None
    assert released.document.inputs[p]['pathKind'] == kind.lower()
    assert producer(released.document.data, rows, 'P')['op'] == 'point.on_ggb_conic'


def test_native_points_keep_the_curve_frame_in_the_same_document():
    doc, rows = imported(glider_body())
    p, q = eid(rows, 'P'), eid(rows, 'q')
    doc['operations']['old'] = {'id': 'old', 'op': 'point.on_path',
                               'args': {'path': {'kind': 'ref', 'elementId': q}},
                               'outputs': [{'slot': 'point', 'elementId': 'old-point'}]}
    doc['elements']['old-point'] = {'id': 'old-point', 'type': 'point', 'displayName': 'N',
                                    'producer': {'operationId': 'old', 'slot': 'point'}}
    doc['inputs']['old-point'] = dict(doc['inputs'][p])
    ev = native.evaluate(doc, inputs=changed(rows, swap('Ellipse')))
    assert ev.elements['old-point']['value']['x'] == pytest.approx(-3.)
    assert ev.elements[p]['value']['x'] == pytest.approx(3.)
