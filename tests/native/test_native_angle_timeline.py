"""Radian-valued numeric sliders travel the requested signed number of turns."""
import math

import pytest

from animageo import native
from animageo.easing import EASING_FUNCTIONS
from animageo.native.kernel.bridge import from_classic
from tests.native.conftest import DocBuilder, num, ref
from tests.native.test_native_ggb_bounded import bound_body
from tests.native.test_native_ggb_inline import eid, imported
from tests.native.test_native_l3a4_timeline import _classic_at


def angle_scene():
    b = DocBuilder('angles', registry_version='1.17')
    b.free('A', 1., 0.).free('O', 0., 0.)
    b.op('op_u', 'number.angle', {}, [('number', 'u', 'number')])
    b.op('op_v', 'number.angle', {'min': num(-1.), 'max': num(2.)}, [('number', 'v', 'number')])
    b.op('op_w', 'number.bounded_angle', {'min': num(-2.), 'max': ref('v')}, [('number', 'w', 'number')])
    for key in 'uvw':
        b.doc['inputs'][key] = {'kind': 'angle', 'value': .5}
    b.op('op_P', 'transform.rotate', {'obj': ref('A'), 'center': ref('O'), 'angle': ref('u')},
         [('image', 'P', 'point')])
    return b.doc


def angle_track(easing='linear'):
    return {'version': 2, 'keyframes': [
        {'t': 0., 'values': {'u': -math.tau, 'v': -3.}},
        {'t': 2., 'values': {'u': 2*math.tau, 'v': 3., 'w': 1.5}, 'easing': easing},
        {'t': 4., 'values': {'u': 0., 'v': 0.}, 'easing': 'linear'},
    ]}


@pytest.mark.parametrize('easing', ['linear', 'smooth', 'in', 'out'])
def test_radian_keys_interpolate_without_wrapping_and_clamp_after_sampling(easing):
    doc = angle_scene()
    assert native.validate(doc) == []
    before = native.dumps(doc)
    tm = angle_track(easing)
    bridge = native.timeline_to_bridge(doc, tm)
    assert bridge['keyframes'][0]['values'] == {'input_e_u': -math.tau, 'input_e_v': -3.}
    for t in (0., .5, 1., 1.25, 2., 3., 4.):
        e = EASING_FUNCTIONS[easing](t/2) if t <= 2. else (4.-t)/2
        u = math.tau * (3*e-1 if t <= 2. else 2*e)
        v = 6*e-3 if t <= 2. else 3*e
        w = .5+e if t <= 2. else 1.5
        sample = native.sample_timeline(doc, tm, t)
        for key, raw in zip('uvw', [u, v, w]):
            assert sample['inputs'][key] == {'kind': 'angle', 'value': pytest.approx(raw)}
        result = native.evaluate(doc, timeline=tm, t=t).elements
        classic, names = _classic_at(doc, bridge, t)
        limit = min(2., max(-1., v))
        for key, expected in zip('uvw', [u, limit, min(w, limit)]):
            angle = from_classic('number', classic.objectByName(names.by_id[key]).data)
            assert result[key]['value'] == {'unit': 'angle', 'value': pytest.approx(expected)}
            assert angle == {'unit': 'angle', 'value': pytest.approx(expected)}
        position = {'x': math.cos(u), 'y': math.sin(u)}
        assert result['P']['value'] == pytest.approx(position)
        assert from_classic('point', classic.objectByName(names.by_id['P']).data) == pytest.approx(position)
    assert native.dumps(doc) == before
    assert native.has('timeline.angle')


def test_imported_live_angle_bound_can_disappear_and_return_during_playback():
    doc, items = imported(bound_body('angle'))
    b, n = (eid(items, name) for name in ('B', 'n'))
    tm = {'version': 2, 'defaults': {'easing': 'linear'}, 'keyframes': [
        {'t': 0., 'values': {b: [1., 1.], n: 1.}},
        {'t': 1., 'values': {b: [0., 0.], n: 2.}},
        {'t': 2., 'values': {b: [0., 1.], n: 3.}},
    ]}
    for t, expected in [(0., math.pi/4), (.5, math.pi/4), (1., 2.), (1.5, math.pi/2), (2., math.pi/2)]:
        classic, names = _classic_at(doc, native.timeline_to_bridge(doc, tm), t)
        actual = from_classic('number', classic.objectByName(names.by_id[n]).data)
        assert actual == {'unit': 'angle', 'value': pytest.approx(expected)}
        assert native.evaluate(doc, timeline=tm, t=t).elements[n]['value'] == pytest.approx(actual)


def test_direction_input_of_segment_is_still_not_a_numeric_slider():
    b = DocBuilder(registry_version='1.17')
    b.free('A', 0., 0.).op('op_s', 'segment.from_point_length', {'start': ref('A'), 'length': num(1.)},
                           [('segment', 's', 'segment'), ('end', 'B', 'point')])
    assert native.validate(b.doc) == []
    tm = {'keyframes': [{'t': 0., 'values': {'s': math.pi}}]}
    with pytest.raises(ValueError, match='not animatable'):
        native.sample_timeline(b.doc, tm, 0.)
    with pytest.raises(ValueError, match='not animatable'):
        native.timeline_to_bridge(b.doc, tm)


@pytest.mark.parametrize('raw', [False, '0°', math.inf, math.nan, {'tparam': .5}, [1., 2.]])
def test_angle_key_requires_a_finite_number(raw):
    with pytest.raises(ValueError, match='finite number'):
        native.sample_timeline(angle_scene(), {'keyframes': [{'t': 0., 'values': {'u': raw}}]}, 0.)


@pytest.mark.manim
def test_seeking_half_a_turn_changes_the_rendered_point(tmp_path):
    pytest.importorskip('manim')
    doc = angle_scene()
    doc['appearance'] = {k: {'visible': k == 'P', 'label': {'mode': 'none'}} for k in doc['elements']}
    boxes = []
    for i in (0, 1, 2):
        report = native.render(doc, fmt='svg', out=tmp_path / f'frame{i}.svg', timeline=angle_track(), t=i).report
        boxes.append(report['elements']['P']['box'])
    assert boxes[0] == boxes[2] and boxes[1][2] < boxes[0][0]


def test_bounded_number_with_two_literals_clamps_the_interpolated_raw_value():
    b = DocBuilder(registry_version='1.17')
    b.op('op_k', 'number.bounded', {'min': num(-2.), 'max': num(5.)}, [('number', 'k', 'number')])
    b.doc['inputs']['k'] = num(2.)
    assert native.validate(b.doc) == []
    tm = {'version': 2, 'defaults': {'easing': 'linear'},
          'keyframes': [{'t': 0., 'values': {'k': -3.2}}, {'t': 1., 'values': {'k': 3.2}}]}
    bridge = native.timeline_to_bridge(b.doc, tm)
    assert bridge['keyframes'][0]['values'] == {'input_e_k': -3.2}
    for t, value in [(0., -2.), (.125, -2.), (.25, -1.6), (.5, 0.), (1., 3.2)]:
        classic, names = _classic_at(b.doc, bridge, t)
        assert classic.objectByName(names.by_id['k']).data == pytest.approx(value)
        assert native.evaluate(b.doc, timeline=tm, t=t).elements['k']['value']['value'] == pytest.approx(value)


def _override_scene(op):
    doc = angle_scene()
    kind = 'number' if op == 'number.bounded' else 'angle'
    doc['operations']['op_u'].update(op=op, args={'min': num(-math.pi), 'max': num(math.pi)})
    doc['inputs']['u'] = {'kind': kind, 'value': 0.}
    doc['appearance'] = {key: {'visible': key == 'P', 'label': {'mode': 'none'}} for key in doc['elements']}
    timeline = {'version': 2, 'keyframes': [
        {'t': 0., 'values': {'u': 0., 'v': .25}},
        {'t': 1., 'values': {'u': math.pi, 'v': .75}, 'easing': 'linear'},
    ]}
    return doc, timeline, {'u': {'kind': kind, 'value': math.pi/2}}


@pytest.mark.parametrize('op', ['number.angle', 'number.bounded_angle', 'number.bounded'])
def test_an_explicit_input_suppresses_only_its_raw_slider_track(op):
    from animageo.native.rendering import _bridged_timeline

    doc, timeline, fixed = _override_scene(op)
    assert native.validate(doc) == []
    assert native.evaluate(doc, timeline=timeline, inputs=fixed, t=.25).elements['P']['value'] == pytest.approx(
        {'x': 0., 'y': 1.})
    bridge = _bridged_timeline(doc, timeline, fixed)
    assert [key['values'] for key in bridge['keyframes']] == [{'input_e_v': .25}, {'input_e_v': .75}]
    assert 'u' in timeline['keyframes'][0]['values']


@pytest.mark.manim
@pytest.mark.parametrize('op', ['number.angle', 'number.bounded_angle', 'number.bounded'])
def test_explicit_slider_in_svg_and_video_matches_the_static_position(tmp_path, op):
    pytest.importorskip('manim')
    from tests.native.test_native_frame_equals_video import _psnr, _video_frames

    doc, timeline, fixed = _override_scene(op)
    still = native.render(doc, fmt='svg', out=tmp_path / 'static.svg', inputs=fixed).report
    seek = native.render(doc, fmt='svg', out=tmp_path / 'seek.svg', timeline=timeline, t=.25, inputs=fixed).report
    assert seek['elements']['P']['box'] == still['elements']['P']['box']
    assert still['elements']['P']['box'] is not None
    frames, _, _ = _video_frames(doc, timeline, {0, 3, 7}, inputs=fixed)
    reference, _, _ = _video_frames(doc, {'version': 2, 'keyframes': [{'t': 0.}, {'t': 1.}]}, {0}, inputs=fixed)
    assert set(frames) == {0, 3, 7}
    assert all(_psnr(frame, reference[0]) >= 60 for frame in frames.values())
