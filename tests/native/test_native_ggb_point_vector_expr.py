"""Live source point/vector formulas and private Vector arguments."""
import math

import pytest

from animageo import native
from tests.native.ggb_synth import command, element, expression, point
from tests.native.test_native_ggb_inline import eid, imported
from tests.native.test_native_ggb_rotate_angle import assert_helper, producer


def operands():
    return (point('A', 1., 2.) + point('B', 3., -1.) + point('O', 0., 0.)
            + element('numeric', 'a', extra='<value val="2"/>')
            + element('angle', 'α', extra=f'<value val="{math.pi / 3}"/>')
            + command('Vector', ['O', 'B'], ['v'])
            + element('vector', 'v', extra='<coords x="3" y="-1" z="0"/>')
            + expression('f', 'a*x^2', 'function') + element('function', 'f'))


@pytest.mark.parametrize('text, saved, moved', [
    ('A + v', (4., 1.), (7., 4.)), ('A + B', (4., 1.), (7., 4.)),
    ('(a, 4)', (2., 4.), (5., 4.)), ('2A − B', (-1., 5.), (5., 11.)),
    ('(x(A), y(v))', (1., -1.), (4., -1.)),
    ('(cos(α), sin(α))', (.5, math.sqrt(3) / 2), (.5, math.sqrt(3) / 2)),
    ('(1, f(2))', (1., 8.), (1., 20.)),
])
@pytest.mark.parametrize('kind', ['point', 'vector'])
def test_source_expression_and_dependencies_stay_live(kind, text, saved, moved):
    coords = f'<coords x="{saved[0]}" y="{saved[1]}" z="{1 if kind == "point" else 0}"/>'
    doc, items = imported(operands() + expression('P', text, kind) + element(kind, 'P', extra=coords))
    assert items['P']['category'] == 'editable', items['P']
    assert producer(doc, eid(items, 'P'))['op'] == kind + '.expression'
    assert doc['operationRegistryVersion'] == '1.10'
    ev = native.evaluate(doc, inputs={eid(items, 'a'): {'kind': 'number', 'value': 5.},
                                    eid(items, 'A'): {'kind': 'point', 'value': [4., 5.]}})
    value = ev.elements[eid(items, 'P')]['value']
    if kind == 'point':
        assert value == pytest.approx(dict(zip(('x', 'y'), moved)))
    else:
        assert value['a'] == [0., 0.]
        assert value['b'] == pytest.approx(moved)


@pytest.mark.parametrize('text', ['A / B', 'A + 1', '(a, 1, 2)', '(a; α)', '{A, B}',
                                  '(x(Midpoint[A, B]), 0)', 'x(A)'])
def test_unsupported_point_formula_has_source_and_no_free_copy(text):
    doc, items = imported(operands() + expression('P', text, 'point') + point('P', 1., 2.))
    assert items['P']['category'] != 'editable'
    assert items['P']['reason'] == 'formula_unsupported'
    assert text in items['P']['detail']
    assert not items['P']['native_ids']


def test_vector_coordinate_argument_is_owned_by_rotation():
    body = (operands() + command('Rotate', ['Vector[(a, 0)]', '90°', 'O'], ['u'])
            + element('vector', 'u', extra='<coords x="0" y="2" z="0"/>'))
    doc, items = imported(body)
    assert items['u']['category'] == 'editable', items['u']
    rotate = producer(doc, eid(items, 'u'))
    helper = rotate['args']['obj']['elementId']
    assert producer(doc, helper)['op'] == 'vector.expression'
    assert_helper(doc, helper, rotate['id'])
    changed = native.evaluate(doc, inputs={eid(items, 'a'): {'kind': 'number', 'value': -3.}})
    assert changed.elements[eid(items, 'u')]['value']['b'] == pytest.approx([0., -3.])
    from animageo.native.edit import delete
    deleted = delete(doc, [eid(items, 'u')])
    assert helper not in deleted.document.elements


def test_constant_point_keeps_old_registry_and_saved_value():
    doc, items = imported(expression('P', '(sqrt(2), 0)', 'point') + point('P', math.sqrt(2), 0.))
    assert items['P']['category'] == 'editable'
    assert producer(doc, eid(items, 'P'))['op'] == 'point.free'
    assert doc['operationRegistryVersion'] == '1.0'


def test_vector_function_argument_survives_a_missing_classic_command():
    body = (operands() + command('Translate', ['A', 'Vector[(a, f(a))]'], ['T']) + point('T', 3., 10.)
            + command('Midpoint', ['A', 'T'], ['M']) + point('M', 2., 6.))
    doc, items = imported(body)
    assert all(e['category'] == 'editable' for e in items.values()), items
    moved = native.evaluate(doc, inputs={eid(items, 'a'): {'kind': 'number', 'value': 3.}})
    assert moved.elements[eid(items, 'T')]['value'] == dict(x=4., y=29.)
    assert moved.elements[eid(items, 'M')]['value'] == dict(x=2.5, y=15.5)


def test_recovered_vector_and_angle_arithmetic_keep_both_dependencies():
    body = (operands() + command('Rotate', ['Vector[(a, f(a))]', '-α', 'O'], ['u'])
            + element('vector', 'u', extra=f'<coords x="{1 + 4 * math.sqrt(3)}" '
                                           f'y="{4 - math.sqrt(3)}" z="0"/>'))
    doc, items = imported(body)
    assert items['u']['category'] == 'editable', items['u']
    rotate = producer(doc, eid(items, 'u'))
    angle = rotate['args']['angle']['elementId']
    assert producer(doc, angle)['op'] == 'number.expression'
    assert_helper(doc, angle, rotate['id'])
    changed = native.evaluate(doc, inputs={eid(items, 'α'): {'kind': 'angle', 'value': 0.},
                                          eid(items, 'a'): {'kind': 'number', 'value': 3.}})
    assert changed.elements[eid(items, 'u')]['value']['b'] == pytest.approx([3., 27.])


def test_xml_type_determines_point_output_of_a_vector_operand():
    doc, items = imported(operands() + expression('P', '-v', 'point') + point('P', -3., 1.))
    assert items['P']['category'] == 'editable', items['P']
    assert doc['elements'][eid(items, 'P')]['type'] == 'point'
    assert producer(doc, eid(items, 'P'))['op'] == 'point.expression'


def test_numeric_expression_cannot_define_a_vector():
    _, items = imported(operands() + expression('w', '2a', 'vector')
                        + element('vector', 'w', extra='<coords x="4" y="0" z="0"/>'))
    assert items['w']['reason'] == 'formula_unsupported'
    assert '2a' in items['w']['detail']
    assert not items['w']['native_ids']


@pytest.mark.parametrize('formula', ['a * Vector[P,Q]', 'a * (Vector(Q) - Vector[P])'])
def test_nested_vector_follows_both_points_and_factor(formula):
    body = (point('P', 1., 2.) + point('Q', 1., 2.)
            + element('numeric', 'a', extra='<value val="1"/>')
            + expression('u', formula, 'vector')
            + element('vector', 'u', extra='<coords x="0" y="0" z="0"/>'))
    doc, items = imported(body)
    assert items['u']['category'] == 'editable', items['u']
    uid = eid(items, 'u')
    assert producer(doc, uid)['op'] == 'vector.expression'
    assert native.evaluate(doc).elements[uid]['value']['b'] == [0., 0.]

    q = native.drag(doc, {}, eid(items, 'Q'), (4., 0.))
    assert q['status'] == 'ok'
    p = native.drag(doc, q['inputs'], eid(items, 'P'), (3., -1.))
    assert p['status'] == 'ok'
    edits = [(q['inputs'], [3., -2.]), (p['inputs'], [1., 1.])]
    edits += [({**p['inputs'], eid(items, 'a'): {'kind': 'number', 'value': factor}}, [factor, factor])
              for factor in (0., -2.)]
    for inputs, value in edits:
        assert native.evaluate(doc, inputs=inputs).elements[uid]['value']['b'] == value


@pytest.mark.parametrize('formula, saved, moved', [
    ('Vector[P] - Vector[Q]', (-3., 2.), (-1., -1.)),
    ('Vector[P,Q] + Vector[Q,P]', (0., 0.), (0., 0.)),
    ('Vector(P,Q) + 2 * Vector(Q,P)', (-3., 2.), (-1., -1.)),
])
@pytest.mark.parametrize('grouped', [False, True])
def test_vector_formula_starting_with_a_call_keeps_the_whole_expression(formula, saved, moved, grouped):
    if grouped:
        formula = '(' + formula + ')'
    body = (point('P', 1., 2.) + point('Q', 4., 0.) + expression('u', formula, 'vector')
            + element('vector', 'u', extra=f'<coords x="{saved[0]}" y="{saved[1]}" z="0"/>'))
    doc, items = imported(body)
    assert items['u']['category'] == 'editable', items['u']
    uid = eid(items, 'u')
    op = producer(doc, uid)
    assert op['op'] == 'vector.expression'
    assert {ref['elementId'] for ref in op['args']['refs']['items']} == {eid(items, 'P'), eid(items, 'Q')}
    inputs = native.drag(doc, {}, eid(items, 'P'), (3., -1.))['inputs']
    assert native.evaluate(doc, inputs=inputs).elements[uid]['value']['b'] == list(moved)


@pytest.mark.parametrize('definition', [command('Vector', ['P', 'Q'], ['u']),
                                        expression('u', 'Vector[P,Q]', 'vector')])
def test_standalone_two_point_vector_keeps_the_existing_lowering(definition):
    body = (point('P', 1., 2.) + point('Q', 4., 0.) + definition
            + element('vector', 'u', extra='<coords x="3" y="-2" z="0"/>'))
    doc, items = imported(body)
    assert items['u']['category'] == 'editable', items['u']
    assert producer(doc, eid(items, 'u'))['op'] == 'vector.by_points'
