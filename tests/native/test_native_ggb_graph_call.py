"""A GeoGebra graph call keeps its definition, domain and reference identity."""
import math

import pytest

from animageo import native
from animageo.native.kernel.function import evaluator
from tests.native.conftest import DocBuilder, num, ref
from tests.native.ggb_synth import point
from tests.native.test_native_bridge import bridge_values, same_as_evaluate
from tests.native.test_native_ggb_functions import (
    coordinate_graph, function_source, function_value, number, operation,
)
from tests.native.test_native_ggb_inline import eid, imported


def binary(op, left, right):
    return {'op': op, 'args': [left, right]}


X, Y, R = {'var': 'x'}, {'var': 'y'}, {'ref': 0}
INNER = binary('+', X, R)
OUTER = binary('+', binary('*', Y, Y), R)


def graph_doc(base=INNER, expression=OUTER, *, bounds=(-2., 3.), domain=(None, None)):
    b = DocBuilder('ggb-graph', registry_version='1.17')
    b.number('a', 2.).number('b', -1.)
    for name, op, tree, slots, ends in (
            ('g', 'function.expr', base, ['a'], bounds),
            ('f', 'function.from_graph', expression, ['b'], domain)):
        args = {'refs': {'kind': 'list', 'items': [ref(k) for k in slots]},
                'expr': {'kind': 'expr', 'ast': tree}}
        if name == 'f':
            args['base'] = ref('g')
        args.update({key: num(x) for key, x in zip(('min', 'max'), ends) if x is not None})
        b.op('op_' + name, op, args, [('function', name, 'function')])
    return b.doc


def result(doc):
    return native.evaluate(doc).elements['f']


@pytest.mark.parametrize('lo,hi', [(-2., 3.), (-2., None), (None, 3.), (None, None)])
def test_repeated_calls_share_refs_and_preserve_closed_bounds(lo, hi):
    doc = graph_doc(bounds=(lo, hi))
    assert native.min_registry_version(doc) == '1.17'
    doc = native.load(native.dumps(doc))
    assert not native.validate(doc)
    state = result(doc)
    assert state['state'] == 'defined'
    assert state['value']['refs'] == [2., -1.]
    assert state['value']['domain'] == [None, None]
    f = evaluator(state['value'])
    for x in (-3., -2., -1.123, 0., 2.5, 3., 4.):
        outside = lo is not None and x < lo or hi is not None and x > hi
        assert f(x) == (None if outside else (x + 2.)**2 - 1.)
    g = native.evaluate(doc, inputs={'a': num(1.), 'b': num(3.)}).elements['f']['value']
    assert evaluator(g)(.25) == 4.5625 and f(.25) == 4.0625
    assert evaluator(g)(2.) == 12. and f(2.) == 15.


def test_conditional_call_outside_the_base_domain_stays_lazy_and_respects_outer_bounds():
    body = {'if': [{'cmp': '<', 'args': [X, {'num': 0.}]}, R, Y]}
    doc = graph_doc(expression=body, bounds=(0., 1.), domain=(-2., 4.))
    f = evaluator(result(doc)['value'])
    assert [f(x) for x in (-3., -2., -1., 0., 1., 2., 5.)] == [None, -1., -1., 2., 3., None, None]
    doc['operations']['op_g']['args']['min'] = num(1.)
    assert result(doc)['reason'] == 'upstream'
    doc['operations']['op_g']['args']['min'] = num(0.)
    doc['operations']['op_f']['args']['max'] = num(-2.)
    assert result(doc)['reason'] == 'empty_range'


def double(node, depth):
    for _ in range(depth):
        node = binary('+', node, node)
    return node


def nesting(node, depth):
    for _ in range(depth):
        node = {'op': 'neg', 'args': [node]}
    return node


@pytest.mark.parametrize('base,outer', [
    (double(X, 7), binary('+', Y, Y)),
    (double(X, 7), double(Y, 7)),
    (nesting(X, 15), nesting(Y, 17)),
    ({'num': 65}, binary('^', X, Y)),
])
def test_expansion_cannot_bypass_node_depth_or_literal_power_limits(base, outer):
    doc = graph_doc(base, outer, bounds=(None, None))
    assert native.validate(doc) == []
    assert result(doc)['reason'] == 'invalid_parameter'


def test_largest_valid_compositions_are_not_rejected():
    count = graph_doc(double(X, 7), {'op': 'neg', 'args': [Y]}, bounds=(None, None))
    depth = graph_doc(nesting(X, 15), nesting(Y, 16), bounds=(None, None))
    assert evaluator(result(count)['value'])(.5) == -64.
    assert evaluator(result(depth)['value'])(.5) == -.5


def graph_call_body():
    return (coordinate_graph() + number('b', 4.)
            + function_source('f(t) = g(t) + b*(t - x(A)) + g[t]', 'f'))


def test_import_checks_base_identity_and_repeated_coordinate_bindings():
    doc, items = imported(graph_call_body())
    assert items['f']['category'] == 'editable' and items['f']['value_check'] == 'passed'
    assert items['f']['depends_on'] == ['g', 'b', 'A']
    op = operation(doc, items, 'f')
    assert op['op'] == 'function.from_graph' and op['args']['base'] == ref(eid(items, 'g'))
    assert len(op['args']['refs']['items']) == 2
    assert native.min_registry_version(doc) == '1.17'
    c, names, _ = bridge_values(doc)
    same_as_evaluate(c, names, doc, {})
    restored = native.load(native.dumps(doc))
    for x_a, y_a in [(-2., 3.), (1.25, 4.), (-2., 3.)]:
        inputs = {eid(items, 'A'): {'kind': 'point', 'value': [x_a, y_a]}}
        f = evaluator(function_value(restored, items, 'f', inputs=inputs))
        for x in (-5., -2., -1.99991, 0., .734, 1.25, math.pi):
            g = y_a if x < x_a else 2*x + x_a + y_a
            assert f(x) == pytest.approx(2*g + 4*(x - x_a))


def test_nested_graph_call_recomputes_after_a_definition_edit_and_cascades_on_deletion():
    doc, items = imported(graph_call_body() + function_source('h(x) = f(x) - y(A)', 'h'))
    assert items['h']['category'] == 'editable'
    assert operation(doc, items, 'h')['args']['base'] == ref(eid(items, 'f'))
    operation(doc, items, 'g')['args']['expr']['ast'] = {'num': 7.}
    assert evaluator(function_value(doc, items, 'h'))(1.) == 23.
    remaining = native.delete(doc, [eid(items, 'g')]).document
    assert all(eid(items, k) not in remaining.elements for k in 'gfh')
    assert eid(items, 'A') in remaining.elements


def test_unrepresentable_multi_graph_call_remains_an_explicit_snapshot():
    doc, items = imported(coordinate_graph() + point('B', .5, 3.) + function_source('h(x)=x+y(B)', 'h')
                          + function_source('f(x)=g(x)+h(x)', 'f'))
    assert operation(doc, items, 'f')['op'] == 'function.expr'
    assert items['f']['category'] == 'differs' and items['f']['value_check'] == 'not_checked'
    assert items['f']['reason'] == 'value_unchecked'


def test_expanded_reference_vector_is_also_bounded():
    doc = graph_doc()
    doc['operations']['op_g']['args']['refs']['items'] = [ref('a') for _ in range(255)]
    assert result(doc)['state'] == 'defined'
    doc['operations']['op_g']['args']['refs']['items'].append(ref('a'))
    assert result(doc)['reason'] == 'invalid_parameter'


def test_equal_values_do_not_validate_a_different_callee_or_lost_ref():
    from animageo.native.convert.ggb_function import FunctionSpec, GraphCall, verify_function

    spec = FunctionSpec(binary('+', R, R), ['a'], inlined_calls=['g'],
                        call=GraphCall('g', binary('+', Y, R), ['a'], ['a', 'a']))
    value = {'expr': binary('+', R, {'ref': 1}), 'refs': [2., 2.], 'domain': [None, None]}
    ids = ['g', 'a']
    assert verify_function(spec, value, ids, ids, [2.], 1.) == ('passed', 0.)
    assert verify_function(spec, value, ['h', 'a'], ids, [2.], 1.)[0] == 'failed'
    assert verify_function(spec, value, ['g', 'b'], ids, [2.], 1.)[0] == 'failed'
    assert verify_function(spec, dict(value, refs=[2., 3.]), ids, ids, [2.], 1.)[0] == 'failed'
    assert verify_function(spec, value, ids, ids, [None], 1.)[0] == 'not_checked'
