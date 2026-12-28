"""Angle sliders accept finite degree literals at the XML boundary."""
import math

import pytest

from animageo import native
from animageo.native.kernel.bridge import from_classic
from tests.native.ggb_synth import element, ggb_bytes
from tests.native.test_native_l3a4_timeline import _classic_at
from tests.native.test_native_l5_ggb import NS, _check


def slider_body(lo='-90°', hi='90°', step='1°', *, legacy='', kind='angle', value=.43):
    anim = '' if step is None else f'<animation step="{step}"/>'
    return element(kind, 'a', extra=f'<value val="{value}"/><slider min="{lo}" max="{hi}" {legacy}/>{anim}')


def imported(body):
    doc, report = native.from_ggb(ggb_bytes(body), id_namespace=NS, live_controls=True)
    _check(doc, report)
    doc = native.load(native.dumps(doc)).data
    row = report['elements'][0]
    key = row['native_ids'][0]
    op = doc['operations'][doc['elements'][key]['producer']['operationId']]
    dropped = any(w['code'] == 'slider_range_dropped' for w in report['warnings'])
    return doc, key, op, row, dropped


@pytest.mark.parametrize('lo,hi,step,legacy,expected', [
    ('0', str(math.pi), '0.1°', '', (0., math.pi, math.radians(.1))),
    (str(-math.pi), str(math.pi), '0.1°', 'step="1"', (-math.pi, math.pi, math.radians(.1))),
    ('-90°', '90°', '1°', '', (-math.pi/2, math.pi/2, math.pi/180)),
    (' −9e1° ', '+90.°', None, 'step=".1°"', (-math.pi/2, math.pi/2, math.radians(.1))),
    ('-1', '1', '0.125', '', (-1., 1., .125)),
])
def test_angle_slider_converts_only_degree_literals(lo, hi, step, legacy, expected):
    doc, key, op, row, dropped = imported(slider_body(lo, hi, step, legacy=legacy))
    assert not dropped and row['category'] == 'editable'
    assert op['op'] == 'number.angle'
    for slot, value in zip(('min', 'max', 'step'), expected):
        assert op['args'][slot] == {'kind': 'number', 'value': pytest.approx(value)}
    assert doc['inputs'][key] == {'kind': 'angle', 'value': .43}
    assert native.evaluate(doc).elements[key]['value'] == {'unit': 'angle', 'value': .43}


@pytest.mark.parametrize('changes', [
    {'kind': 'numeric', 'lo': '0', 'hi': '2'}, {'kind': 'numeric', 'step': '1'},
    {'lo': '1+2°'}, {'lo': '−π°'}, {'hi': '1_0°'}, {'hi': '1e309°'}, {'hi': 'NaN°'},
    {'hi': 'inf°'}, {'hi': '0x10°'}, {'hi': '1°+2'}, {'lo': '9°', 'hi': '-9°'},
    {'step': '°'}, {'step': '1°°'}, {'step': '-1°'}, {'step': '0°'}, {'step': '2/3°'},
    {'step': '1°; SetValue[a,2]'}, {'step': '0°', 'legacy': 'step="1°"'},
])
def test_invalid_degree_input_keeps_the_saved_value_without_a_partial_range(changes):
    doc, key, op, row, dropped = imported(slider_body(**changes))
    assert dropped and op['args'] == {} and row['category'] == 'editable'
    assert doc['inputs'][key]['value'] == .43


def test_an_angle_bound_can_mix_a_live_reference_and_a_degree_literal():
    body = slider_body(hi='limit') + element('numeric', 'limit', extra='<value val="1"/>')
    doc, key, op, row, dropped = imported(body)
    assert not dropped and row['category'] == 'editable' and op['op'] == 'number.bounded_angle'
    assert op['args']['min']['value'] == pytest.approx(-math.pi / 2)
    ref = op['args']['max']['elementId']
    value = native.evaluate(doc, inputs={ref: {'kind': 'number', 'value': .13}})
    assert value.elements[key]['value'] == {'unit': 'angle', 'value': .13}


def test_out_of_range_input_and_tracks_keep_raw_radians_while_evaluation_clamps():
    doc, key, op, row, dropped = imported(slider_body(value=2.))
    assert not dropped and row['category'] == 'differs' and row['reason'] == 'value_mismatch'
    assert doc['inputs'][key] == {'kind': 'angle', 'value': 2.}
    assert native.evaluate(doc).elements[key]['value']['value'] == pytest.approx(math.pi/2)
    tm = {'version': 2, 'defaults': {'easing': 'linear'},
          'keyframes': [{'t': 0., 'values': {key: -2.}}, {'t': 1., 'values': {key: 2.}}]}
    bridge = native.timeline_to_bridge(doc, tm)
    for t in (0., .2, .5, .75, 1., .625):
        raw = 4*t - 2.
        value = {'unit': 'angle', 'value': pytest.approx(max(-math.pi/2, min(math.pi/2, raw)))}
        assert native.sample_timeline(doc, tm, t)['inputs'][key] == {'kind': 'angle', 'value': pytest.approx(raw)}
        assert native.evaluate(doc, timeline=tm, t=t).elements[key]['value'] == value
        classic, names = _classic_at(doc, bridge, t)
        assert from_classic('number', classic.objectByName(names.by_id[key]).data) == value
    assert doc['inputs'][key]['value'] == 2.
