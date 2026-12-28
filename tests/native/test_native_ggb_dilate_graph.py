"""Dilation of a function retains the live graph and its closed domain."""
import math

import pytest

from animageo import native
from animageo.native.kernel.function import evaluator
from tests.native.conftest import DocBuilder, num, point_input, ref
from tests.native.test_native_bridge import bridge_values, same_as_evaluate
from tests.native.test_native_ggb_graph_call import X, binary, double, nesting

R = {'ref': 0}
BODY = {'if': [{'cmp': '<', 'args': [X, R]},
               binary('+', binary('^', X, {'num': 2}), R), binary('-', R, X)]}


def dilation_document(body=BODY, domain=(-2., 4.)):
    b = DocBuilder('dilation', registry_version='1.17')
    b.free('C', 1., 3.).number('a', 2.).number('k', 2.)
    args = {'expr': {'kind': 'expr', 'ast': body},
            'refs': {'kind': 'list', 'items': [ref('a')]}}
    args.update({key: num(v) for key, v in zip(('min', 'max'), domain) if v is not None})
    b.op('op_f', 'function.expr', args, [('function', 'f', 'function')])
    b.op('op_g', 'function.dilate_ggb', {'base': ref('f'), 'factor': ref('k'), 'center': ref('C')},
         [('function', 'g', 'function')])
    return b.doc


@pytest.mark.parametrize('domain', [(-2., 4.), (-2., None), (None, 4.), (None, None)])
def test_nonzero_scale_follows_an_edited_center_piecewise_base_and_factor(domain):
    doc = dilation_document(domain=domain)
    assert native.validate(doc) == []
    assert native.min_registry_version(doc) == '1.17'
    assert doc == native.dump(native.load(native.dumps(doc)))
    for cx, cy, k, a in [(1., 3., 2., 2.), (4., -1., -3., 1.), (0., -1., -.5, 1.), (1., 1., 1., -1.)]:
        inputs = {'C': point_input(cx, cy), 'k': num(k), 'a': num(a)}
        states = native.evaluate(doc, inputs=inputs).elements
        assert states['g']['state'] == 'defined'
        value = states['g']['value']
        ends = [cx+k*(t-cx) if t is not None else None for t in domain]
        assert value['domain'] == (ends if k > 0 else ends[::-1])
        assert value['refs'] == [a]
        f, g = evaluator(states['f']['value']), evaluator(value)
        for x in (-5., -2., -1., 0., 1., 2., 3., 4., 5.):
            y = f(x)
            assert g(cx+k*(x-cx)) == (None if y is None else cy+k*(y-cy))
        construction, names, _ = bridge_values(doc, inputs)
        same_as_evaluate(construction, names, doc, inputs)


def test_zero_and_empty_range_and_recovery_including_literal_factor():
    doc = dilation_document()
    for k in (0., -0.):
        assert native.evaluate(doc, inputs={'k': num(k)}).elements['g']['reason'] == 'invalid_parameter'
    assert native.evaluate(doc, inputs={'k': num(1e-18)}).elements['g']['reason'] == 'empty_range'
    assert native.evaluate(doc, inputs={'k': num(1e308)}).elements['g']['reason'] == 'non_finite'
    doc['operations']['op_g']['args']['factor'] = num(-2.)
    assert native.evaluate(doc).elements['g']['value']['domain'] == [-5., 7.]
    doc['operations']['op_f']['args']['min'] = num(4.)
    assert native.evaluate(doc).elements['g']['reason'] == 'upstream'


def test_dilation_keeps_the_exact_expression_and_does_not_mutate_the_source():
    doc = dilation_document(X, (None, None))
    states = native.evaluate(doc).elements
    c, d, k = {'num': 1.}, {'num': 3.}, {'num': 2.}
    inverse = binary('+', c, binary('/', binary('-', X, c), k))
    assert states['g']['value']['expr'] == binary('+', d, binary('*', k, binary('-', inverse, d)))
    assert states['f']['value']['expr'] == X
    assert any(i.code == 'unprintable_operation' for i in native.print_commands(doc).issues)
    assert math.isfinite(evaluator(native.evaluate(doc, inputs={'k': num(1e-18)}).elements['g']['value'])(3.))


@pytest.mark.parametrize('body', [double(X, 5), nesting(X, 26)])
def test_reject_expansion_past_node_or_depth_budget(body):
    doc = dilation_document(body)
    states = native.evaluate(doc).elements
    assert states['f']['state'] == 'defined'
    assert states['g']['reason'] == 'invalid_parameter'
