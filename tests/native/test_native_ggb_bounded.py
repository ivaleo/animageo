"""A free slider may depend on a later numeric or angular bound."""
import math

import pytest

from animageo import native
from tests.native.ggb_synth import command, element, expression, ggb_bytes, point
from tests.native.test_native_bridge import bridge_values, same_as_evaluate
from tests.native.test_native_ggb_inline import eid, imported
from tests.native.test_native_l5_ggb import NS, _by_name, _check
from tests.native.test_native_tangency_import import producer


def slider(name='n', value=1.25, attrs='min="0" max="theta"', kind='numeric'):
    return element(kind, name, extra=f'<value val="{value}"/><slider {attrs}/><animation step="0.1"/>')


def bound_body(kind='numeric'):
    return (slider(kind=kind) + point('A', 1., 0.) + point('O', 0., 0.) + point('B', 0., 1.)
            + command('Angle', ['A', 'O', 'B'], ['theta'])
            + element('angle', 'theta', extra=f'<value val="{math.pi/2}"/>')
            + (command('Circle', ['O', 'n'], ['c'])
               + element('conic', 'c', extra='<matrix A0="1" A1="1" A2="-1.5625" A3="0" A4="0" A5="0"/>')
               if kind == 'numeric' else ''))


def numeric_body():
    return (slider(attrs='min="lo" max="hi"')
            + element('numeric', 'lo', extra='<value val="-1"/>')
            + expression('hi', 'a + 1', 'numeric') + element('numeric', 'hi', extra='<value val="3"/>')
            + element('numeric', 'a', extra='<value val="2"/>'))


def num(v):
    return {'kind': 'number', 'value': v}


def xy(x, y):
    return {'kind': 'point', 'value': [x, y]}


@pytest.mark.parametrize('kind,operation,unit', [
    ('numeric', 'number.bounded', 'scalar'), ('angle', 'number.bounded_angle', 'angle')])
def test_forward_angle_bound_is_live_in_radians_and_not_quantized(kind, operation, unit):
    doc, report = native.from_ggb(ggb_bytes(bound_body(kind)), id_namespace=NS)
    _check(doc, report)
    rows = _by_name(report)
    assert rows['n']['category'] == 'editable' and eid(rows, 'n') in doc['inputs']
    assert rows['n']['depends_on'] == ['theta']
    assert not any(w['code'] == 'slider_range_dropped' for w in report['warnings'])
    op = producer(doc, rows, 'n')
    assert op['op'] == operation
    assert op['args']['step'] == num(.1)
    assert op['args']['min'] == num(0.)
    helper = op['args']['max']['elementId']
    assert doc['appearance'][helper]['visible'] is False
    assert doc['elements'][helper]['origin']['source'] == op['id']
    assert doc['operations'][doc['elements'][helper]['producer']['operationId']]['op'] == 'measure.angle'
    n, b = (eid(rows, name) for name in ('n', 'B'))
    restored = native.load(native.dumps(doc))
    assert native.min_registry_version(restored) == '1.17'
    assert native.bounded_inputs(restored) == {}
    narrow = {b: xy(1., 1.)}
    moved = native.evaluate(restored, inputs=narrow)
    assert moved.elements[n]['value'] == {'value': pytest.approx(math.pi/4), 'unit': unit}
    if kind == 'numeric':
        assert moved.elements[eid(rows, 'c')]['value']['r'] == pytest.approx(math.pi/4)
    assert native.evaluate(restored).elements[n]['value']['value'] == 1.25
    committed = native.bounded_inputs(restored, inputs=narrow)
    assert committed == {n: {'kind': 'number' if kind == 'numeric' else 'angle', 'value': pytest.approx(math.pi/4)}}
    assert native.evaluate(restored, inputs=committed).elements[n]['value']['value'] == pytest.approx(math.pi/4)
    assert native.bounded_inputs(restored, inputs={**narrow, **committed}) == {}
    assert native.dump(restored) == doc
    vanished = {b: xy(0., 0.)}
    assert native.evaluate(restored, inputs=vanished).elements[n]['value'] == {'value': 1.25, 'unit': unit}
    assert native.bounded_inputs(restored, inputs=vanished) == {}
    assert bridge_values(doc, narrow)[2][n]['value'] == pytest.approx(math.pi/4)


def test_reversed_interval_is_undefined_then_recovers_and_commits_both_bounds():
    doc, rows = imported(numeric_body())
    assert all(r['category'] == 'editable' for r in rows.values())
    n, a, lo = (eid(rows, name) for name in ('n', 'a', 'lo'))
    assert producer(doc, rows, 'n')['op'] == 'number.bounded'
    assert native.evaluate(doc, inputs={lo: num(4.)}).elements[n]['reason'] == 'invalid_parameter'
    assert native.bounded_inputs(doc, inputs={lo: num(4.)}) == {}
    assert native.bounded_inputs(doc, inputs={a: num(0.)}) == {n: num(1.)}
    assert native.bounded_inputs(doc, inputs={n: num(-4.), lo: num(2.)}) == {n: num(2.)}
    assert native.bounded_inputs(doc, inputs={a: num(0.), n: num(.4)}) == {}
    assert native.bounded_inputs(doc, inputs={lo: num(3.)}) == {n: num(3.)}
    tm = {'version': 2, 'keyframes': [
        {'t': 0, 'values': {a: 2., n: 1.25}},
        {'t': 1, 'values': {a: -.5, n: 1.25}, 'easing': 'linear'}]}
    assert native.evaluate(doc, timeline=tm, t=1.).elements[n]['value']['value'] == .5
    assert native.evaluate(doc, timeline=tm, t=0.).elements[n]['value']['value'] == 1.25
    classic, names, _ = bridge_values(doc)
    exported = native.timeline_to_bridge(doc, tm)
    for k in (1, 0):
        for name, value in exported['keyframes'][k]['values'].items():
            classic.update(name, value)
        classic.rebuild()
        same_as_evaluate(classic, names, doc, native.sample_timeline(doc, tm, float(k))['inputs'])


@pytest.mark.parametrize('slot,limit', [('min', 3.), ('max', -3.)])
def test_single_bound_and_invalid_step(slot, limit):
    body = slider(attrs=f'{slot}="m"') + element('numeric', 'm', extra='<value val="1.25"/>')
    doc, rows = imported(body)
    n, m = eid(rows, 'n'), eid(rows, 'm')
    assert native.bounded_inputs(doc, inputs={m: num(limit)}) == {n: num(limit)}
    op = producer(doc, rows, 'n')
    op['args']['step'] = num(0.)
    assert native.evaluate(doc).elements[n]['reason'] == 'invalid_parameter'
    assert native.bounded_inputs(doc, inputs={m: num(limit)}) == {}
    del op['args'][slot]
    assert any(i.code == 'missing_slot' for i in native.validate(doc))


def test_bounds_cannot_circularly_depend_on_their_slider():
    body = (slider(attrs='max="m"') + expression('m', 'n + 1', 'numeric')
            + element('numeric', 'm', extra='<value val="2.25"/>') + point('A', 0., 0.))
    doc, report = native.from_ggb(ggb_bytes(body), id_namespace=NS)
    _check(doc, report)
    rows = _by_name(report)
    assert rows['A']['category'] == 'editable'
    assert all(not rows[n]['native_ids'] for n in ('m', 'n'))
    assert {w['ggb_name'] for w in report['warnings'] if w['code'] == 'dependency_cycle'} == {'n', 'm'}


def test_literal_slider_preserves_its_original_operation_and_input():
    doc, rows = imported(slider(attrs='min="0" max="2"'))
    n = eid(rows, 'n')
    assert producer(doc, rows, 'n')['op'] == 'number.free'
    assert doc['operationRegistryVersion'] == '1.2'
    assert native.bounded_inputs(doc, inputs={n: num(9.)}) == {}
    assert native.evaluate(doc, inputs={n: num(9.)}).elements[n]['value']['value'] == 2.
    with pytest.raises(ValueError):
        native.bounded_inputs(doc, inputs={'missing': num(1.)})


def test_chained_sliders_commit_together_and_keep_bad_saved_values_visible():
    body = (slider('r', .75, 'max="n"') + slider('n', 1.5, 'max="m"')
            + element('numeric', 'm', extra='<value val="1"/>'))
    doc, rows = imported(body)
    assert rows['n']['category'] == 'differs' and rows['n']['reason'] == 'value_mismatch'
    r, n, m = (eid(rows, name) for name in ('r', 'n', 'm'))
    assert native.bounded_inputs(doc) == {n: num(1.)}
    assert native.bounded_inputs(doc, inputs={m: num(.125)}) == {r: num(.125), n: num(.125)}


def test_bounded_number_locus_samples_the_current_limits():
    from tests.native.conftest import DocBuilder, ref
    b = DocBuilder('range', registry_version='1.17').free('A', 0., 0.).number('limit', 3.)
    b.op('op_n', 'number.bounded', {'min': num(.5), 'max': ref('limit')}, [('number', 'n', 'number')])
    b.doc['inputs']['n'] = num(1.)
    b.op('op_s', 'segment.from_point_length', {'start': ref('A'), 'length': ref('n')},
         [('segment', 's', 'segment'), ('end', 'B', 'point')])
    b.op('op_locus', 'locus.of_point', {'trace': ref('B'), 'mover': ref('n')}, [('locus', 'l', 'locus')])
    assert native.validate(b.doc) == []
    for end in (3., 8., 3.):
        ev = native.evaluate(b.doc, inputs={'limit': num(end)})
        locus = ev.elements['l']['value']
        assert locus['range'] == [.5, end]
        assert locus['points'][0] == [.5, 0.] and locus['points'][-1] == [end, 0.]


@pytest.mark.parametrize('kind', ['numeric', 'angle'])
@pytest.mark.parametrize('attrs,low,high', [
    ('min="0" max="theta"', 0., 1.1),
    ('min="theta" max="1"', -.4, 1.),
    ('min="theta" max="theta"', -.4, 1.1),
    ('min="theta"', -.4, 1.1),
    ('max="theta"', -.4, 1.1),
])
def test_a_temporarily_undefined_bound_leaves_only_its_own_side_open(kind, attrs, low, high):
    from animageo.geo.lib_elements import Point
    body = bound_body(kind).replace('min="0" max="theta"', attrs)
    doc, rows = imported(body)
    n, b = eid(rows, 'n'), eid(rows, 'B')
    input_kind = 'number' if kind == 'numeric' else 'angle'
    for raw, expected in [(-.4, low), (1.1, high)]:
        value = {'kind': input_kind, 'value': raw}
        changes = {b: xy(0., 0.), n: value}
        ev = native.evaluate(doc, inputs=changes)
        assert ev.elements[eid(rows, 'theta')]['state'] == 'undefined'
        assert ev.elements[n]['value']['value'] == expected
        assert native.bounded_inputs(doc, inputs=changes) == (
            {} if expected == raw else {n: {'kind': input_kind, 'value': expected}})
        classic, names, exported = bridge_values(doc, changes)
        assert exported[n]['value'] == expected
        for x, y in [(1., 1.), (0., 0.), (1., 1.)]:
            classic.update(names.by_id[b], Point([x, y]))
            classic.rebuild()
            same_as_evaluate(classic, names, doc, {b: xy(x, y), n: value})


def test_damaged_boundary_or_its_operation_is_still_an_error():
    doc, rows = imported(bound_body())
    n = eid(rows, 'n')
    bound = producer(doc, rows, 'n')['args']['max']
    helper = doc['elements'][bound['elementId']]['producer']['operationId']
    doc['operations'][helper]['op'] = 'unknown.future_operation'
    assert native.evaluate(doc).elements[n]['state'] == 'unsupported'
    assert bridge_values(doc)[2][n] is None
    bound['elementId'] = 'missing'
    state = native.evaluate(doc).elements[n]
    assert state['state'] == 'error' and state['reason'] == 'dangling_ref'


def test_locus_samples_open_an_undefined_limit_at_one_parameter():
    from tests.native.conftest import DocBuilder, ref
    b = DocBuilder('linked-locus', registry_version='1.17').free('A', 0., 0.)
    b.number('m', .5, min=0., max=1.)
    expr = {'op': '/', 'args': [{'num': 1.}, {'ref': 0}]}
    b.op('op_hi', 'number.expression', {'expr': {'kind': 'expr', 'ast': expr},
         'refs': {'kind': 'list', 'items': [ref('m')]}}, [('number', 'hi', 'number')])
    b.op('op_n', 'number.bounded', {'max': ref('hi')}, [('number', 'n', 'number')])
    b.doc['inputs']['n'] = num(3.)
    b.op('op_s', 'segment.from_point_length', {'start': ref('A'), 'length': ref('n')},
         [('segment', 's', 'segment'), ('end', 'B', 'point')])
    b.op('op_locus', 'locus.of_point', {'trace': ref('B'), 'mover': ref('m')}, [('locus', 'l', 'locus')])
    assert native.validate(b.doc) == []
    ev = native.evaluate(b.doc)
    samples = ev.elements['l']['value']['points']
    assert samples[0] == [3., 0.] and samples[-1] == [1., 0.]


def test_seeking_a_frame_with_missing_angle_preserves_the_slider_key():
    doc, rows = imported(bound_body())
    n, b = eid(rows, 'n'), eid(rows, 'B')
    timeline = {'version': 2, 'keyframes': [
        {'t': 0., 'values': {n: 2., b: [1., 1.]}},
        {'t': 1., 'values': {n: 2., b: [0., 0.]}},
        {'t': 2., 'values': {n: 2., b: [0., 1.]}}]}
    for t, expected in [(1., 2.), (2., math.pi/2), (0., math.pi/4), (1., 2.)]:
        ev = native.evaluate(doc, timeline=timeline, t=t)
        assert ev.elements[n]['value']['value'] == pytest.approx(expected)
        assert ev.elements[eid(rows, 'c')]['value']['r'] == pytest.approx(expected)
    assert doc['inputs'][n] == num(1.25)


@pytest.mark.parametrize('problem,state', [('unknown', 'unsupported'), ('bad_slot', 'error'), ('cycle', 'error')])
@pytest.mark.parametrize('kind', ['number', 'angle'])
def test_an_expression_cannot_turn_a_broken_dependency_into_an_open_limit(problem, state, kind):
    doc, rows = imported(numeric_body())
    n, hi, a, lo = (eid(rows, name) for name in ('n', 'hi', 'a', 'lo'))
    if kind == 'angle':
        producer(doc, rows, 'n')['op'] = 'number.bounded_angle'
        doc['inputs'][n]['kind'] = 'angle'
    op = producer(doc, rows, 'a')
    if problem == 'unknown':
        op['op'] = 'unknown.future_operation'
    elif problem == 'bad_slot':
        op['args']['unexpected'] = num(3.)
    else:
        op['op'] = 'number.expression'
        op['args'] = {'expr': {'kind': 'expr', 'ast': {'ref': 0}},
                      'refs': {'kind': 'list', 'items': [{'kind': 'ref', 'elementId': hi}]}}
    ev = native.evaluate(doc).elements
    assert ev[n]['state'] == ev[hi]['state'] == state
    assert ev[lo]['state'] == 'defined'
    classic, names, values = bridge_values(doc)
    assert values[n] is values[hi] is None
    classic.update(names.by_id[lo], -2.)
    classic.rebuild()
    same_as_evaluate(classic, names, doc, {lo: num(-2.)})


def test_unsupported_locus_cannot_open_a_bound_through_a_point_and_a_distance():
    from tests.native.conftest import DocBuilder, ref
    b = DocBuilder('unsupported-limit', registry_version='1.17')
    b.free('F', 1., 1.).free('A', 0., 0.).midpoint('N', 'A', 'F')
    b.op('op_L', 'locus.of_point', {'trace': ref('N'), 'mover': ref('F')}, [('locus', 'L', 'locus')])
    b.op('op_P', 'point.on_locus', {'locus': ref('L'), 'parameter': num(.2)}, [('point', 'P', 'point')])
    b.op('op_hi', 'measure.distance', {'point': ref('P'), 'to': ref('A')}, [('number', 'hi', 'number')])
    b.op('op_n', 'number.bounded', {'max': ref('hi')}, [('number', 'n', 'number')])
    b.doc['inputs']['n'] = num(3.)
    assert native.validate(b.doc) == []
    ev = native.evaluate(b.doc).elements
    assert ev['L']['reason'] == 'unsupported_signature'
    assert ev['n']['state'] == 'unsupported'
    assert bridge_values(b.doc)[2]['n'] is None


def test_internal_failure_is_not_an_open_limit_and_retry_clears_the_error(monkeypatch):
    from animageo.native.kernel.ops import IMPLEMENTATIONS

    doc, rows = imported(numeric_body())
    n, a = eid(rows, 'n'), eid(rows, 'a')
    real = IMPLEMENTATIONS['number.expression']

    def formula(args, context):
        if args['refs'][0].value['value'] == 0.:
            raise ValueError('synthetic failure')
        return real(args, context)

    monkeypatch.setitem(IMPLEMENTATIONS, 'number.expression', formula)
    classic, names, _ = bridge_values(doc)
    for raw, expected in [(0., 'error'), (-.75, 'defined'), (0., 'error'), (2., 'defined')]:
        inputs = {a: num(raw)}
        assert native.evaluate(doc, inputs=inputs).elements[n]['state'] == expected
        classic.update(names.by_id[a], raw)
        classic.rebuild()
        same_as_evaluate(classic, names, doc, inputs)


@pytest.mark.parametrize('attrs,others', [
    ('max="n"', []), ('min="n" max="n"', []), ('min="lo" max="n"', ['lo']),
])
@pytest.mark.parametrize('kind', ['numeric', 'angle'])
def test_a_slider_with_its_own_bound_reports_the_cycle_and_keeps_unrelated_geometry(attrs, others, kind):
    body = (slider(attrs=attrs, kind=kind) + element('numeric', 'lo', extra='<value val="0"/>')
            + point('A', 2., 3.))
    doc, report = native.from_ggb(ggb_bytes(body), id_namespace=NS)
    _check(doc, report)
    rows = _by_name(report)
    assert rows['n']['depends_on'] == others
    assert rows['n']['reason'] == 'parse_error' and not rows['n']['native_ids']
    assert rows['A']['category'] == rows['lo']['category'] == 'editable'
    assert [w['ggb_name'] for w in report['warnings'] if w['code'] == 'dependency_cycle'] == ['n']
    assert native.evaluate(doc).elements[eid(rows, 'A')]['value'] == {'x': 2., 'y': 3.}
