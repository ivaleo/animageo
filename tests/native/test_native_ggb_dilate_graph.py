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


def dilation_body(factor='k', center='C', *, graph='a*x²+1', initial=2.):
    from tests.native.ggb_synth import command, element, point
    from tests.native.test_native_ggb_functions import function_source, number

    args = ['f', factor] + ([] if center is None else [center])
    return (number('a', 2.) + number('k', initial) + point('C', 1., 3.)
            + function_source(graph) + command('Dilate', args, ['g']) + element('function', 'g'))


@pytest.mark.parametrize('factor,center,k', [
    ('k', 'C', 2.), ('-2', 'C', -2.), ('k+1', 'C', 3.), ('k', None, 2.), ('k/2', None, 1.),
])
def test_import_verifies_each_operand_with_live_refs_and_origin(factor, center, k):
    from tests.native.test_native_ggb_functions import function_value, operation
    from tests.native.test_native_ggb_inline import eid, imported

    doc, rows = imported(dilation_body(factor, center))
    assert all(row['category'] == 'editable' for row in rows.values())
    assert rows['g']['value_check'] == 'passed'
    op = operation(doc, rows, 'g')
    assert op['op'] == 'function.dilate_ggb'
    assert op['args']['base'] == ref(eid(rows, 'f'))
    if center:
        assert op['args']['center'] == ref(eid(rows, 'C'))
    if factor == 'k':
        assert op['args']['factor'] == ref(eid(rows, 'k'))
    x0, y0 = (1., 3.) if center else (0., 0.)
    f = evaluator(function_value(doc, rows, 'g'))
    assert f(4.) == pytest.approx(y0+k*(2*(x0+(4.-x0)/k)**2+1-y0))
    changes = {eid(rows, 'k'): num(-4.), eid(rows, 'a'): num(3.), eid(rows, 'C'): point_input(-1., 4.)}
    x0, y0 = (-1., 4.) if center else (0., 0.)
    k = {'k': -4., '-2': -2., 'k+1': -3., 'k/2': -2.}[factor]
    g = evaluator(function_value(doc, rows, 'g', inputs=changes))
    assert g(-5.) == pytest.approx(y0+k*(3*(x0+(-5.-x0)/k)**2+1-y0))
    assert native.dump(native.load(native.dumps(doc))) == doc


def test_imported_graph_point_and_recovery_from_a_saved_zero_factor():
    from tests.native.ggb_synth import command, point
    from tests.native.test_native_ggb_inline import eid, imported

    doc, rows = imported(dilation_body(initial=0.))
    assert rows['g']['category'] == 'editable'
    assert native.evaluate(doc).elements[eid(rows, 'g')]['reason'] == 'invalid_parameter'
    moved = native.evaluate(doc, inputs={eid(rows, 'k'): num(-2.)})
    assert evaluator(moved.elements[eid(rows, 'g')]['value'])(1.) == 3.
    doc, rows = imported(dilation_body() + command('Point', ['g'], ['P']) + point('P', 3., 15.))
    assert rows['P']['category'] == 'editable'
    ev = native.evaluate(doc, inputs={eid(rows, 'k'): num(0.)})
    assert ev.elements[eid(rows, 'P')]['reason'] == 'upstream'


@pytest.mark.parametrize('factor,center', [('C', 'C'), ('missing', 'C'), ('k', 'a'), ('1/0', 'C')])
def test_bad_dilation_operands_never_become_a_free_graph(factor, center):
    from tests.native.test_native_ggb_inline import imported

    doc, rows = imported(dilation_body(factor, center))
    assert rows['g']['category'] != 'editable'
    assert rows['f']['category'] == 'editable'


def test_source_verification_rejects_equal_valued_wrong_factor_or_changed_helper(monkeypatch):
    from animageo.native.convert import ggb_dilation
    from tests.native.test_native_ggb_inline import imported

    build = ggb_dilation.build_dilation

    def wrong(builder, plan, rec):
        build(builder, plan, rec)
        op = builder.doc['operations'][rec.op_id]
        if 'ref' in plan.factor:
            op['args']['factor'] = ref(builder.element_of['a'])
        else:
            eid = op['args']['factor']['elementId']
            oid = builder.doc['elements'][eid]['producer']['operationId']
            builder.doc['operations'][oid]['args']['expr']['ast'] = {'num': 3.}

    monkeypatch.setattr(ggb_dilation, 'build_dilation', wrong)
    for factor in ('k', 'k+1'):
        _, rows = imported(dilation_body(factor))
        assert rows['g']['category'] == 'differs'
        assert rows['g']['reason'] == 'value_mismatch'


def test_dilation_feeds_number_calls_root_analysis_and_another_dilation():
    from tests.native.ggb_synth import command, element, expression, point
    from tests.native.test_native_ggb_functions import function_value, number
    from tests.native.test_native_ggb_inline import eid, imported

    body = (dilation_body(graph='x+1') + expression('u', 'g(3)') + number('u', 3.)
            + command('Root', ['g'], ['P']) + point('P', 0., 0.)
            + command('Dilate', ['g', '-1', 'C'], ['h']) + element('function', 'h'))
    doc, rows = imported(body)
    assert all(row['category'] == 'editable' for row in rows.values())
    assert evaluator(function_value(doc, rows, 'h'))(1.) == 5.
    inputs = {eid(rows, 'k'): num(3.)}
    states = native.evaluate(doc, inputs=inputs).elements
    assert states[eid(rows, 'u')]['value']['value'] == pytest.approx(2.)
    assert states[eid(rows, 'P')]['value']['x'] == pytest.approx(1.)
