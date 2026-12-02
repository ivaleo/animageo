"""Conic similarities retain their directed local frame and their output slot."""
import hashlib
import json
import math

import pytest

from animageo import native
from animageo.native.kernel.checks import _QuietContext, _image_error
from animageo.native.kernel.numeric import tolerances
from animageo.native.kernel.ops import IMPLEMENTATIONS
from animageo.native.kernel.values import Input, Undefined
from animageo.native.registry import signature_hash
from tests.native.conftest import DocBuilder, num, number_input, point_input, ref


def ellipse(c=(1, -2), axis=(0.6, 0.8), a=4, b=2):
    return dict(kind='ellipse', c=list(c), axis=list(axis), a=a, b=b)


def parabola(vertex=(1, 2), axis=(0, 1), p=2):
    return dict(kind='parabola', vertex=list(vertex), axis=list(axis), p=p)


def obj(type_, **value):
    return Input(type_, value)


def center(x, y):
    return obj('point', x=x, y=y)


def number(value):
    return obj('number', value=value)


def build_doc():
    b = DocBuilder('conic-similarity', registry_version='1.15')
    b.free('F', 1, 3).free('A', 0, 1).free('B', 2, 1).segment('s', 'A', 'B')
    b.op('parabola', 'conic.parabola_focus_directrix', {'focus': ref('F'), 'directrix': ref('s')},
         [('conic', 'q', 'conic')])
    b.free('C', 2, 1).number('k', -2)
    b.op('dilate', 'transform.dilate', {'obj': ref('q'), 'factor': ref('k'), 'center': ref('C')},
         [('image', 'image', 'conic')])
    b.op('mirror', 'transform.reflect_line', {'obj': ref('q'), 'line': ref('s')},
         [('image', 'mirror', 'conic')])
    return b.doc


def test_registry_gate_freezes_all_114_operations():
    reg = native.registry()
    assert reg.version == '1.15'
    assert reg.family_since['transformable'] == {'conic': '1.15'}
    frozen = {k: v for k, v in reg.ops.items() if tuple(map(int, v['since'].split('.'))) <= (1, 14)}
    hashes = {k: signature_hash(v) for k, v in frozen.items()}
    assert hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest() == '36b08783b9659de38db9b2a72888e2666eca78db149c47e74c31738065b2fa2d'
    assert hashes == {k: v['signatureHash'] for k, v in frozen.items()}
    doc = build_doc()
    assert native.min_registry_version(doc) == '1.15'
    assert native.validate(doc) == []
    doc['operationRegistryVersion'] = '1.14'
    assert native.validate(doc)
    old = DocBuilder('circle', registry_version='1.4').free('C', 0, 0).circle_radius('c', 'C', 1)
    old.op('move', 'transform.rotate', {'obj': ref('c'), 'center': ref('C'), 'angle': num(1)},
           [('image', 'image', 'circle')])
    assert native.min_registry_version(old.doc) == '1.4'
    assert native.validate(old.doc) == []


@pytest.mark.parametrize('name,value,inputs,expected', [
    ('translate', ellipse(), {'vector': obj('vector', a=[2, 1], b=[5, -3])}, ellipse(c=(4, -6))),
    ('rotate', {'kind': 'hyperbola', 'c': [1, -2], 'axis': [1, 0], 'a': 3, 'b': 2},
     {'angle': number(math.pi / 2), 'center': center(2, 1)},
     {'kind': 'hyperbola', 'c': [5, 0], 'axis': [0, 1], 'a': 3, 'b': 2}),
    ('rotate', ellipse(c=(2, 0), axis=(1, 0), a=2, b=2),
     {'angle': number(math.pi / 2), 'center': center(0, 0)}, ellipse(c=(0, 2), axis=(1, 0), a=2, b=2)),
    ('reflect_point', ellipse(), {'point': center(2, 1)}, ellipse(c=(3, 4), axis=(-.6, -.8))),
    ('reflect_line', parabola(), {'line': obj('segment', a=[-3, -3], b=[3, 3])},
     parabola(vertex=(2, 1), axis=(1, 0))),
    ('dilate', parabola(), {'factor': number(-2), 'center': center(2, 1)},
     parabola(vertex=(4, -1), axis=(0, -1), p=4)),
    ('dilate', parabola(), {'factor': number(2), 'center': center(2, 1)},
     parabola(vertex=(0, 3), p=4)),
    ('translate', ellipse(c=(0, 0), a=.125, b=.0625),
     {'vector': obj('vector', a=[0, 0], b=[1e16, -1e16])}, ellipse(c=(1e16, -1e16), a=.125, b=.0625)),
])
def test_local_frames_and_independent_image_check(name, value, inputs, expected):
    name = 'transform.' + name
    args = {'obj': Input('conic', value), **inputs}
    tol = tolerances(20)
    result = IMPLEMENTATIONS[name](args, _QuietContext(tol))
    actual = result['image']
    assert set(result) == {'image'}
    for key, v in expected.items():
        assert actual[key] == (v if key == 'kind' else pytest.approx(v, abs=1e-12))
    assert _image_error(name, args, result, tol) <= tol.check_passed
    for key, v in actual.items():
        if isinstance(v, list):
            assert _image_error(name, args, {'image': {**actual, key: [v[0], v[1] + 8]}}, tol) >= tol.check_failed
        elif key != 'kind':
            assert _image_error(name, args, {'image': {**actual, key: v * 1.1}}, tol) >= tol.check_failed


def test_direct_numeric_limits():
    tol = tolerances(20)
    run = IMPLEMENTATIONS['transform.dilate']
    args = {'obj': Input('conic', parabola(p=math.ulp(0.0))), 'center': center(0, 0)}
    assert run({**args, 'factor': number(0.1)}, _QuietContext(tol))['image'] == Undefined('non_finite')
    for k in (-tol.decide_scalar, 0, tol.decide_scalar):
        assert run({**args, 'factor': number(k)}, _QuietContext(tol))['image'] == Undefined('invalid_parameter')


def test_transform_recovery_keeps_ids_and_reasons():
    doc = build_doc()

    def evaluate(**inputs):
        return native.evaluate(doc, inputs=inputs).elements

    first = evaluate()
    assert first['image']['value'] == parabola(vertex=(4, -1), axis=(0, -1), p=4)
    assert evaluate(k=number_input(0))['image']['reason'] == 'invalid_parameter'
    assert evaluate(k=number_input(1e308))['image']['reason'] == 'non_finite'
    assert evaluate(B=point_input(0, 1))['mirror']['reason'] == 'upstream'
    assert evaluate(F=point_input(1, 1))['image']['reason'] == 'upstream'
    assert evaluate() == first

    args = {'obj': Input('conic', parabola()), 'line': obj('segment', a=[1, 1], b=[1, 1])}
    assert IMPLEMENTATIONS['transform.reflect_line'](args, _QuietContext(tolerances(20))) == {
        'image': Undefined('zero_length')}


def test_image_check_keeps_small_frame_at_a_distant_mirror():
    args = {'obj': Input('conic', ellipse(c=(1e16, -1e16))),
            'line': obj('segment', a=[0., 0.], b=[3., 4.])}
    tol = tolerances(20)
    name = 'transform.reflect_line'
    result = IMPLEMENTATIONS[name](args, _QuietContext(tol))
    actual = result['image']
    assert actual['c'] == pytest.approx([-1.24e16, 6.8e15], rel=1e-15)
    assert _image_error(name, args, result, tol) <= tol.check_passed
    wrong = {'image': {**actual, 'c': [actual['c'][0] + 100, actual['c'][1]]}}
    assert _image_error(name, args, wrong, tol) >= tol.check_failed
