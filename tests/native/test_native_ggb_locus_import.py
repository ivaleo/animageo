"""Verify adaptive locus coordinates against independent synthetic constructions."""
import cmath
import math

import pytest

from animageo import native
from tests.native.ggb_synth import command, element, ggb_bytes, ggb_xml, point
from tests.native.test_native_ggb_inline import eid
from tests.native.test_native_l5_ggb import NS, _check
from tests.native.test_native_tangency_import import producer
from tests.native.test_native_ggb_locus_proofs import _line, _locus, _matrix, circular_locus_scene


def read(body, *, scale='scale="20" yscale="31"'):
    xml = ggb_xml(body).replace(b'scale="50" yscale="50"', scale.encode('ascii'))
    doc, report = native.from_ggb(ggb_bytes(xml=xml), id_namespace=NS)
    _check(doc, report)
    assert native.validate(doc) == []
    assert native.dump(native.load(native.dumps(doc))) == doc
    return doc, {e['ggb_name']: e for e in report['elements']}, report['warnings']


def xy(z):
    return z.real, z.imag


def double_trace(t):
    anchors = [-1+0j, 1+1j, 2-1j]
    normals = [cmath.exp(1j*(t+(k+.5)*math.tau/3)) for k in range(3)]
    return sum((2/3)*u*(u.conjugate()*p).real for u, p in zip(normals, anchors))


def double_scene(*, offset=0., radius=0., repeated=False):
    # Both scales keep the entire circular trace below the pixel limit.
    # After 23 doublings the step is capped, so link 30 is known directly.
    t = -math.pi + 2**23*1e-8 + 7*math.tau/128
    p = (double_trace(t) + double_trace(t + math.tau/128))/2 + offset
    body = circular_locus_scene(gliders=False)
    for label in 'MNO':
        body += command('Point', ['loc'], [label]) + point(label, *xy(p))
    body += (command('Circle', list('MNO' if not repeated else 'MNM'), ['zero'])
             + element('conic', 'zero', extra=_matrix(xy(p), radius))
             + command('Center', ['zero'], ['H']) + point('H', *xy(p))
             + command('Point', ['zero'], ['Q']) + point('Q', *xy(p)))
    return body


def test_adaptive_locus_chord_and_coincident_defining_points_share_the_verified_profile():
    doc, items, warnings = read(double_scene())
    for key in 'MNO':
        glider = producer(doc, items, key)
        assert glider['op'] == 'point.on_ggb_locus'
        assert [glider['args'][k]['value'] for k in ('turns', 'scaleX', 'scaleY')] == [2., 20., 31.]
        assert doc['inputs'][eid(items, key)]['value'] == pytest.approx(30.5, abs=1e-10)
    assert producer(doc, items, 'zero')['op'] == 'circle.three_points_ggb'
    assert not any(w['code'] in ('locus_parameter_reprojected', 'path_parameter_default') for w in warnings)
    for name in ('loc', 'M', 'N', 'O', 'zero', 'H', 'Q'):
        assert items[name]['category'] == 'editable'
        assert items[name]['value_check'] == 'passed'
    ev = native.evaluate(doc).elements
    assert ev[eid(items, 'zero')]['value']['r'] == 0.
    assert ev[eid(items, 'Q')]['value'] == ev[eid(items, 'M')]['value']
    p = eid(items, 'M')
    moved = native.drag(doc, {}, p, (1., 1.))['inputs']
    assert native.evaluate(doc, inputs=moved).elements[eid(items, 'zero')]['reason'] == 'collinear_points'
    moved.update(native.drag(doc, moved, eid(items, 'N'), (0., -1.))['inputs'])
    assert native.evaluate(doc, inputs=moved).elements[eid(items, 'zero')]['value']['r'] > 0.
    assert native.evaluate(doc).elements == ev


@pytest.mark.parametrize('kwargs', [{'radius': .2}, {'repeated': True}])
def test_singleton_needs_three_distinct_sources_and_a_saved_zero_radius(kwargs):
    doc, items, _ = read(double_scene(**kwargs))
    assert producer(doc, items, 'zero')['op'] == 'circle.three_points'
    assert items['zero']['category'] == 'differs'


@pytest.mark.parametrize('scale,offset', [('', 0.), ('scale="10" yscale="0"', 0.),
                                          ('scale="1e10"', 0.), ('scale="20"', .015)])
def test_absent_scale_budget_or_lack_of_a_matching_chord_retains_ordinary_gliders(scale, offset):
    doc, items, warnings = read(double_scene(offset=offset), scale=scale)
    assert producer(doc, items, 'M')['op'] == 'point.on_path'
    assert producer(doc, items, 'zero')['op'] == 'circle.three_points'
    assert not any(w['code'] == 'locus_parameter_reprojected' for w in warnings)


def diameter_scene(*, other_end=False, offset=0.):
    a, b, c, d = -3-.5j, 1+2j, 4-1j, -2-2j
    center = (a+b)/2
    x = center + abs(a-center)*cmath.exp(.91j)
    u = (x-a)/abs(x-a)
    v = 1j*u
    y = b + v*((c-b)*v.conjugate()).real
    z = c + u*((d-c)*u.conjugate()).real
    w = d + v*((a-d)*v.conjugate()).real
    t = (y+w)/2
    body = ''.join(point(k, *xy(p)) for k, p in zip('ABCD', (a, b, c, d)))
    for i, (start, end, through) in enumerate(((a, b, 'B'), (b, c, 'B'), (c, d, 'C'))):
        mid = (start+end)/2
        body += (command('Midpoint', list('ABCD'[i:i+2]), [f'H{i}']) + point(f'H{i}', *xy(mid))
                 + command('Circle', [f'H{i}', through], [f'c{i}'])
                 + element('conic', f'c{i}', extra=_matrix(xy(mid), abs(end-start)/2)))
    body += (command('Point', ['c0'], ['X']) + point('X', *xy(x))
             + _line('l0', ['X', 'B'], xy(x), xy(b-x))
             + command('Intersect', ['c1', 'l0', '2'], ['Y']) + point('Y', *xy(y))
             + _line('l1', ['Y', 'C'], xy(y), xy(c-y))
             + command('Intersect', ['c2', 'l1', '2'], ['Z']) + point('Z', *xy(z))
             + _line('l2', ['Z', 'D'], xy(z), xy(d-z))
             + _line('l3', ['X', 'A'], xy(x), xy(a-x))
             + command('Intersect', ['l2', 'l3'], ['W']) + point('W', *xy(w))
             + command('Midpoint', ['Z' if other_end else 'Y', 'W'], ['T'])
             + point('T', *xy(((z if other_end else y)+w)/2))
             + _locus('T', 'X', color=(30, 40, 50))
             + command('Point', ['loc'], ['Q']) + point('Q', *xy(t+offset)))
    return body


def test_diameter_chain_locus_reprojects_a_true_circle_point_with_an_explicit_warning():
    doc, items, warnings = read(diameter_scene())
    glider = producer(doc, items, 'Q')
    assert glider['op'] == 'point.on_ggb_locus'
    assert glider['args']['turns']['value'] == 1
    saved = items['Q']['ggb_value']['value']
    actual = items['Q']['native_value']['value']
    assert math.dist(saved, actual) > 1e-5
    assert items['Q']['category'] == items['loc']['category'] == 'editable'
    assert items['Q']['value_check'] == items['loc']['value_check'] == 'passed'
    assert [w['ggb_name'] for w in warnings if w['code'] == 'locus_parameter_reprojected'] == ['Q']
    index = native.project(doc, eid(items, 'Q'), saved)
    assert index == pytest.approx(23 + (.91 + math.pi - 2**23*1e-8)/(math.tau/128), abs=.001)
    assert doc['inputs'][eid(items, 'Q')]['value'] == index


@pytest.mark.parametrize('kwargs', [{'other_end': True}, {'offset': .1}])
def test_matching_a_different_trace_or_an_off_curve_point_is_refused(kwargs):
    doc, items, warnings = read(diameter_scene(**kwargs))
    assert producer(doc, items, 'Q')['op'] == 'point.on_path'
    assert items['Q']['category'] == 'differs'
    assert not any(w['code'] == 'locus_parameter_reprojected' for w in warnings)


def test_edit_breaking_the_diameter_profile_invalidates_only_its_frame_until_recovery():
    doc, items, _ = read(diameter_scene())
    q = eid(items, 'Q')
    original = native.evaluate(doc).elements[q]
    # A diameter parallel to the x axis puts the moving point exactly
    # on an endpoint at a sample and makes the line through it undefined.
    broken = {eid(items, 'B'): {'kind': 'point', 'value': [1., -.5]}}
    ev = native.evaluate(doc, inputs=broken).elements
    assert ev[eid(items, 'loc')]['state'] == 'defined'
    assert None in ev[eid(items, 'loc')]['value']['points']
    assert ev[q]['reason'] == 'invalid_parameter'
    assert native.evaluate(doc).elements[q] == original
