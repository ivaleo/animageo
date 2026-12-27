"""Imported checkbox values are held until the key, in the sampler and player."""
import math

import pytest

from animageo import native
from animageo.easing import EASING_FUNCTIONS
from tests.native.ggb_synth import element
from tests.native.test_native_ggb_inline import eid
from tests.native.test_native_ggb_live_visibility import checkbox, governed, live
from tests.native.test_native_l3a4_timeline import _classic_at


def series(easing='smooth'):
    body = (checkbox(value=True) + governed('P', 'gate', show=True)
            + element('numeric', 'n', extra='<value val="1"/><slider min="0" max="1" step="1"/>'))
    doc, _, rows = live(body)
    gate, n, p = [eid(rows, name) for name in ('gate', 'n', 'P')]
    timeline = {'version': 2, 'keyframes': [
        {'t': 0, 'values': {n: 1.}},
        {'t': 1, 'values': {gate: 0., n: 0.}, 'easing': easing},
        {'t': 2, 'values': {n: 1.}},
        {'t': 3, 'values': {gate: 1.}, 'easing': easing}]}
    return doc, timeline, gate, n, p


@pytest.mark.parametrize('easing', ['linear', 'smooth', 'in', 'out', 'ease_out_back'])
@pytest.mark.parametrize('t, expected', [
    (0., 1.), (.5, 1.), (math.nextafter(1., 0.), 1.), (1., 0.), (1.5, 0.),
    (2., 0.), (2.75, 0.), (math.nextafter(3., 2.), 0.), (3., 1.), (4., 1.)])
def test_key_boundaries_are_discrete_without_affecting_numeric_sliders(easing, t, expected):
    from animageo.style.resolver import resolve
    doc, tm, gate, n, p = series(easing)
    sample = native.sample_timeline(doc, tm, t)
    assert sample['inputs'][gate] == {'kind': 'number', 'value': expected}
    assert sample['visible'][p] is bool(expected)
    ev = native.evaluate(doc, timeline=tm, t=t)
    assert ev.elements[p]['visible'] is bool(expected)
    if t == .5:
        assert sample['inputs'][n]['value'] == pytest.approx(1. - EASING_FUNCTIONS[easing](.5))
    classic, names = _classic_at(doc, native.timeline_to_bridge(doc, tm), t)
    assert classic.var(names.by_id[gate]).data == expected
    assert resolve(None, classic.element(names.by_id[p]), 'visible') is bool(expected)
    assert classic.var(names.by_id[n]).data == pytest.approx(sample['inputs'][n]['value'])


@pytest.mark.manim
def test_seek_renders_the_first_frame_on_each_side_of_the_key(tmp_path):
    pytest.importorskip('manim')
    doc, tm, _, _, p = series()
    for t, expected in [(.99, True), (1., False), (2.99, False), (3., True)]:
        report = native.render(doc, fmt='svg', out=tmp_path / f'frame-{t}.svg', timeline=tm, t=t).report
        assert report['visible'][p] is report['elements'][p]['visible'] is expected
