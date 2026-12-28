"""Structure and saved-value evidence for one family of implicit curves."""
import math

import pytest

from animageo import native
from tests.native.conftest import point_input
from tests.native.ggb_synth import command, element, expression, ggb_bytes, point
from tests.native.test_native_ggb_inline import eid
from tests.native.test_native_ggb_product_kernel import QUAD, phase
from tests.native.test_native_l5_ggb import _by_name, _import


def square(p):
    return f'((x - x({p}))^2 + (y({p}) - y)^2)'


def formula():
    return f'L := {square("A")} * {square("C")} = {square("B")} * {square("D")}'


def body(text=None, quad=QUAD, *, saved=(-4.67194424648797, -5.07267816746665), args=('L',),
         anchor_last=False, use_type='implicitpoly'):
    anchors = [point(n, *p) for n, p in zip('ABCD', quad)]
    curve = expression('L', text if text is not None else formula(), use_type) + element(
        use_type, 'L', label_shown=False, extra='<lineStyle thickness="4" type="0" opacity="245"/>')
    glider = command('Point', args, ['P']) + (point('P', *saved) if saved is not None else element('point', 'P'))
    if anchor_last:
        return ''.join(anchors[:3]) + curve + glider + anchors[3]
    return ''.join(anchors) + curve + glider


def record(doc, rows, name):
    return doc['operations'][doc['elements'][eid(rows, name)]['producer']['operationId']]


@pytest.mark.parametrize('text', [formula(), formula().replace('L := ', '').replace('^2', '²'),
                                   formula().replace('*', '·'), formula().replace(' * ', ' ')])
@pytest.mark.parametrize('late', [False, True])
def test_structure_and_saved_phase_survive_reordering_editing_and_round_trip(text, late):
    data = ggb_bytes(body(text, anchor_last=late))
    doc, report = _import(data)
    rows = _by_name(report)
    assert {k: v['category'] for k, v in rows.items()} == dict.fromkeys('ABCDLP', 'editable')
    assert {k for k in rows['L']['depends_on']} == set('ABCD')
    assert rows['P']['depends_on'] == ['L']
    assert rows['L']['value_check'] == rows['P']['value_check'] == 'passed'
    op = record(doc, rows, 'L')
    assert op['op'] == 'locus.distance_product_ggb'
    assert {k: a['elementId'] for k, a in op['args'].items()} == {n.lower(): eid(rows, n) for n in 'ABCD'}
    p = eid(rows, 'P')
    assert record(doc, rows, 'P')['op'] == 'point.on_ggb_product'
    assert record(doc, rows, 'P')['args']['component']['value'] == 0
    assert doc['inputs'][p] == pytest.approx({'kind': 'pathParameter', 'value': 1.234})
    assert [w.get('ggb_name') for w in report['warnings'] if w['code'] == 'implicit_curve_parameter_changed'] == ['P']
    assert doc == native.dump(native.load(native.dumps(doc)))
    assert doc == _import(data)[0]
    moved = QUAD[:3] + [[3., -4.]]
    inp = {eid(rows, 'D'): point_input(*moved[-1])}
    ev = native.evaluate(doc, inputs=inp).elements
    v = ev[p]['value']
    assert phase(moved, complex(v['x'], v['y'])) == pytest.approx(complex(math.cos(1.234), math.sin(1.234)))
    bad = native.evaluate(doc, inputs={eid(rows, 'D'): point_input(*QUAD[0])}).elements
    assert bad[eid(rows, 'L')]['reason'] == 'degenerate_locus'
    assert bad[p]['reason'] == 'upstream'
    assert native.evaluate(doc).elements[p]['value'] == pytest.approx({'x': -4.67194424648797,
                                                                       'y': -5.07267816746665})


def test_oval_and_open_branch_share_the_same_curve_even_at_the_pole():
    data = body() + command('Point', ['L'], ['R']) + point('R', 15., 0.)
    doc, report = _import(ggb_bytes(data))
    rows = _by_name(report)
    assert rows['R']['category'] == 'editable'
    assert record(doc, rows, 'R')['args']['component']['value'] == 1
    assert doc['inputs'][eid(rows, 'R')]['value'] % math.tau == pytest.approx(0., abs=1e-12)
    assert {w.get('ggb_name') for w in report['warnings'] if w['code'] == 'implicit_curve_parameter_changed'} == {'P', 'R'}


@pytest.mark.parametrize('bad', [
    formula().replace('L :=', 'M :='), formula().replace('y(C)', 'y(A)'), formula().replace('x(A)', 'y(A)'),
    formula().replace('^2', '^3', 1), formula().replace('^2', '', 1), formula().replace(' + ', ' - ', 1),
    formula().replace(' * ', ' / ', 1), formula().replace('(D)', '(B)'), formula().replace('(A)', '(Z)'),
    formula() + ' + 0', formula() + ' = 1', 'x²+y²=25', 'Execute("ignored")', '(' * 1200 + formula(),
    formula().replace('^2', '²' * 500, 1),
])
def test_similar_or_unbounded_expressions_cannot_claim_the_special_profile(bad):
    doc, report = _import(ggb_bytes(body(bad)))
    rows = _by_name(report)
    assert not rows['L']['native_ids'] and not rows['P']['native_ids']
    assert all(op['op'] != 'locus.distance_product_ggb' for op in doc['operations'].values())
    assert not any(w['code'] == 'implicit_curve_parameter_changed' for w in report['warnings'])


@pytest.mark.parametrize('last', [QUAD[0], [-3., -4.], [0., -4.], [-4., 3.]])
def test_invalid_or_singular_initial_anchors_are_not_a_certified_two_sheet_profile(last):
    # The last point either coincides, makes the diagonals equal, leaves
    # the circumcircle, or breaks the cyclic order.
    doc, report = _import(ggb_bytes(body(quad=QUAD[:3]+[last])))
    rows = _by_name(report)
    assert not rows['L']['native_ids'] and not rows['P']['native_ids']


@pytest.mark.parametrize('kwargs', [dict(saved=(7., 6.)), dict(saved=QUAD[1]), dict(saved=None),
                                    dict(args=('L', '0.2'))])
def test_unproved_glider_does_not_hide_the_valid_parent_curve(kwargs):
    _, report = _import(ggb_bytes(body(**kwargs)))
    rows = _by_name(report)
    assert rows['L']['category'] == 'editable'
    assert not rows['P']['native_ids']
    assert not any(w['code'] == 'implicit_curve_parameter_changed' for w in report['warnings'])
