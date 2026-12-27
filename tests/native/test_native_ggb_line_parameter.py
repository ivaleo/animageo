"""GeoGebra path coordinates on lines constructed from variable-length carriers."""
import pytest

from animageo import native
from tests.native.ggb_synth import command, element, ggb_bytes, point
from tests.native.test_native_bridge import bridge_values, same_as_evaluate
from tests.native.test_native_ggb_degenerate import checked, circle, coords
from tests.native.test_native_ggb_inline import eid, imported
from tests.native.test_native_l5_ggb import NS
from tests.native.test_native_tangency_import import producer


def on_line(line='g', x=2., y=3.):
    return command('Point', [line], ['P']) + point('P', x, y)


def bisector_body():
    return (point('A', 0., 0.) + point('B', 4., 0.)
            + command('LineBisector', ['A', 'B'], ['g']) + coords('line', 'g', -4., 0., 8.)
            + on_line())


def move(items, name, x, y):
    return {eid(items, name): {'kind': 'point', 'value': [x, y]}}


def test_bisector_keeps_the_fraction_across_motion_reversal_and_collapse():
    doc, items = imported(bisector_body())
    checked(items, 'g', 'P')
    p = eid(items, 'P')
    assert producer(doc, items, 'P')['op'] == 'point.on_ggb_line'
    assert doc['inputs'][p] == {'kind': 'pathParameter', 'value': .75}
    assert doc['operationRegistryVersion'] == native.min_registry_version(doc) == '1.17'
    doc = native.load(native.dumps(doc))
    for b, xy in [((8., 0.), (4., 6.)), ((4., 2.), (.5, 4.)), ((-4., 0.), (-2., -3.)),
                  ((0., 0.), None), ((4., 0.), (2., 3.))]:
        inputs = move(items, 'B', *b)
        state = native.evaluate(doc, inputs=inputs).elements[p]
        if xy is None:
            assert state['reason'] == 'upstream'
            assert native.project_input(doc, p, (2., 3.), inputs=inputs) is None
            assert native.drag(doc, inputs, p, (2., 3.))['inputs'] == inputs
        else:
            assert state['value'] == pytest.approx(dict(x=xy[0], y=xy[1]))
            assert native.project(doc, p, xy, inputs=inputs) == pytest.approx(.75)
        assert doc.inputs[p]['value'] == .75


def test_projection_drag_timeline_and_incremental_rebuild_share_one_frame():
    from animageo.geo.lib_elements import Point
    doc, items = imported(bisector_body())
    p, b = eid(items, 'P'), eid(items, 'B')
    inputs = move(items, 'B', 8., 0.)
    assert native.project_input(doc, p, (10., -12.), inputs=inputs) == {'kind': 'pathParameter', 'value': -1.5}
    result = native.drag(doc, inputs, p, (10., -12.))
    assert result == {'status': 'ok', 'inputs': {**inputs, p: {'kind': 'pathParameter', 'value': -1.5}}}
    tm = {'version': 2, 'keyframes': [
        {'t': 0, 'values': {p: {'tparam': .75}, b: [4., 0.]}},
        {'t': 2, 'values': {p: {'tparam': -.25}, b: [8., 0.]}, 'easing': 'linear'}]}
    mid = native.evaluate(doc, timeline=tm, t=1.)
    assert mid.elements[p]['value'] == pytest.approx({'x': 3., 'y': 1.5})
    construction, names, _ = bridge_values(doc)
    construction.update(names.by_id[b], Point([8., 0.]))
    construction.update_tparam(names.by_id[p], -1.5)
    construction.rebuild()
    same_as_evaluate(construction, names, doc, result['inputs'])


@pytest.mark.parametrize('base', ['Line', 'Segment', 'Ray'])
@pytest.mark.parametrize('outer', ['Line', 'OrthogonalLine', 'nested'])
def test_inherit_the_scale_of_the_original_direction(base, outer):
    first = 'OrthogonalLine' if outer == 'nested' else outer
    body = (point('A', 0., 0.) + point('B', 4., 0.) + point('Q', 1., 2.)
            + command(base, ['A', 'B'], ['f']) + coords(base.lower(), 'f', 0., 4., 0.)
            + command(first, ['Q', 'f'], ['g']) + (coords('line', 'g', 0., 4., -8.)
                if first == 'Line' else coords('line', 'g', -4., 0., 4.)))
    if outer == 'nested':
        body += command('OrthogonalLine', ['Q', 'g'], ['h']) + coords('line', 'h', 0., -4., 8.)
    vertical = outer == 'OrthogonalLine'
    body += on_line('h' if outer == 'nested' else 'g', 1. if vertical else 3., 4. if vertical else 2.)
    doc, items = imported(body)
    checked(items, 'P')
    p = eid(items, 'P')
    assert producer(doc, items, 'P')['op'] == 'point.on_ggb_line'
    inputs = {**move(items, 'B', 0., 8.), **move(items, 'Q', -2., 3.)}
    expected = {'x': -6., 'y': 3.} if vertical else {'x': -2., 'y': 7.}
    assert native.evaluate(doc, inputs=inputs).elements[p]['value'] == pytest.approx(expected)
    assert bridge_values(doc, inputs)[2][p] == pytest.approx(expected)
    assert native.project(doc, p, tuple(expected.values()), inputs=inputs) == pytest.approx(doc['inputs'][p]['value'])


def tangent_body():
    return (point('A', 0., 0.) + point('B', 10., 0.)
            + element('numeric', 'r', extra='<value val="2"/>')
            + command('Circle', ['A', 'r'], ['c']) + circle('c', 0., 0., 2.)
            + command('Circle', ['B', 'r'], ['d']) + circle('d', 10., 0., 2.)
            + command('Tangent', ['c', 'd'], ['g']) + coords('line', 'g', 0., 2., -4.)
            + on_line(x=3., y=2.))


def test_common_tangent_uses_the_contact_and_first_radius():
    doc, items = imported(tangent_body())
    checked(items, 'P', 'g')
    p = eid(items, 'P')
    assert producer(doc, items, 'P')['op'] == 'point.on_ggb_line'
    inputs = {eid(items, 'r'): {'kind': 'number', 'value': 3.},
              **move(items, 'A', 2., 1.), **move(items, 'B', 2., 11.)}
    assert native.evaluate(doc, inputs=inputs).elements[p]['value'] == pytest.approx({'x': -1., 'y': 5.5})
    assert native.project(doc, p, (-1., 5.5), inputs=inputs) == pytest.approx(doc['inputs'][p]['value'])
    assert bridge_values(doc, inputs)[2][p] == pytest.approx({'x': -1., 'y': 5.5})


def test_existing_point_on_path_keeps_the_distance_on_a_bisector():
    doc, items = imported(bisector_body())
    p = eid(items, 'P')
    producer(doc, items, 'P')['op'] = 'point.on_path'
    doc['inputs'][p]['value'] = 3.
    doc['operationRegistryVersion'] = native.min_registry_version(doc)
    assert doc['operationRegistryVersion'] == '1.2'
    doc = native.load(native.dumps(doc))
    inputs = move(items, 'B', 8., 0.)
    assert native.evaluate(doc, inputs=inputs).elements[p]['value'] == {'x': 4., 'y': 3.}
    assert native.project(doc, p, (4., 6.), inputs=inputs) == 6.


def test_unsupported_base_keeps_the_ordinary_path_with_a_warning():
    body = (point('A', 0., 1.) + point('B', 0., 0.) + point('C', 1., 0.)
            + command('AngularBisector', ['A', 'B', 'C'], ['f']) + coords('line', 'f', -1., 1., 0.)
            + command('Line', ['C', 'f'], ['g']) + coords('line', 'g', -1., 1., 1.) + on_line(x=3., y=2.))
    doc, report = native.from_ggb(ggb_bytes(body), id_namespace=NS)
    items = {e['ggb_name']: e for e in report['elements']}
    assert producer(doc, items, 'P')['op'] == 'point.on_path'
    assert any(w['code'] == 'line_parameter_fallback' and w['ggb_name'] == 'P' for w in report['warnings'])
    producer(doc, items, 'P')['op'] = 'point.on_ggb_line'
    doc['operationRegistryVersion'] = '1.17'
    p = eid(items, 'P')
    assert native.evaluate(doc).elements[p]['reason'] == 'invalid_parameter'
    assert native.project_input(doc, p, (3., 2.)) is None


def constrained_bisector():
    doc, rows = imported(bisector_body())
    a, p = eid(rows, 'A'), eid(rows, 'P')
    statement = {'kind': 'eq', 'left': {'len': {'pair': [a, p]}}, 'right': {'num': 20**.5}}
    assert any(r['elementId'] == p and r['ok'] for r in native.condition_candidates(doc, statement))
    result = native.apply_condition(doc, {'statement': statement, 'mode': 'construct'}, receiver=p)
    assert result.refusal is None
    assert result.condition['receiverOrigin']['op'] == 'point.on_ggb_line'
    assert result.condition['receiverOrigin']['input'] == {'pathParameter': .75}
    assert p not in result.document.inputs
    assert native.min_registry_version(result.document) == '1.17'
    older = dict(native.dump(result.document), operationRegistryVersion='1.16')
    assert any(i.code == 'needs_newer_registry' and i.path.endswith('/receiverOrigin/op')
               for i in native.validate(older))
    return native.load(native.dumps(result.document)), result.condition, rows


@pytest.mark.parametrize('pass_evaluation', [False, True])
def test_condition_release_projects_in_the_original_import_frame(pass_evaluation):
    doc, condition, rows = constrained_bisector()
    p = eid(rows, 'P')
    ev = native.evaluate(doc)
    assert ev.elements[p]['value'] == pytest.approx({'x': 2., 'y': 4.})
    second = native.apply_condition(doc, {'statement': condition['statement'], 'mode': 'construct'}, receiver=p)
    assert second.refusal.code == 'too_many_conditions'
    released = native.release_condition(doc, condition['id'], ev=ev if pass_evaluation else None)
    assert released.refusal is None
    restored = released.document
    assert producer(restored.data, rows, 'P')['op'] == 'point.on_ggb_line'
    assert restored.inputs[p]['value'] == pytest.approx(1.)
    moved = native.evaluate(restored, inputs=move(rows, 'B', 8., 0.))
    assert moved.elements[p]['value'] == pytest.approx({'x': 4., 'y': 8.})


def test_releasing_an_undefined_intersection_recovers_the_original_parameter():
    doc, condition, rows = constrained_bisector()
    p = eid(rows, 'P')
    doc.data['inputs'].update(move(rows, 'B', 0., 0.))
    evaluated = native.evaluate(doc)
    assert evaluated.elements[p]['state'] == 'undefined'
    released = native.release_condition(doc, condition['id'], ev=evaluated)
    assert 'restored_origin' in released.effects['warnings']
    assert released.document.inputs[p] == {'kind': 'pathParameter', 'value': .75}
    moved = native.evaluate(released.document, inputs=move(rows, 'B', 8., 0.))
    assert moved.elements[p]['value'] == pytest.approx({'x': 4., 'y': 6.})
