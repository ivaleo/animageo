"""Verify an imported locus and its gliders against saved source evidence."""
import math

import pytest

from animageo import native
from tests.native.ggb_synth import command, element, point
from tests.native.test_native_ggb_inline import eid, imported


def locus_body():
    return (point('A', 0., 0.) + point('B', 4., 0.) + point('C', 0., 2.)
            + command('Segment', ['A', 'B'], ['s']) + element('segment', 's')
            + command('Point', ['s'], ['P']) + point('P', 1., 0.)
            + command('Midpoint', ['P', 'C'], ['T']) + point('T', .5, 1.)
            + command('Locus', ['T', 'P'], ['g']) + element('locus', 'g'))


def locus_scene():
    return (locus_body() + command('Point', ['g'], ['Q']) + point('Q', .75, 1.)
            + command('Segment', ['C', 'Q'], ['h']) + element('segment', 'h'))


def test_point_on_locus_and_its_dependent_segment_are_editable():
    doc, items = imported(locus_scene())
    assert all(e['category'] == 'editable' for e in items.values()), items
    assert items['g']['value_check'] == 'passed'
    assert 'ggb_value' not in items['g'] and 'native_value' not in items['g'] and 'delta' not in items['g']
    q = eid(items, 'Q')
    assert items['Q']['value_check'] == 'passed'
    assert doc['inputs'][q] == pytest.approx({'kind': 'pathParameter', 'value': .375})
    assert doc['operationRegistryVersion'] == '1.10'
    moved = native.evaluate(doc, inputs={eid(items, 'B'): {'kind': 'point', 'value': [8., 0.]}})
    assert moved.elements[q]['value'] == pytest.approx({'x': 1.5, 'y': 1})
    assert moved.elements[eid(items, 'h')]['value']['b'] == pytest.approx([1.5, 1])


@pytest.mark.parametrize(('original', 'replacement', 'unverified', 'status'), [
    (point('T', .5, 1.), point('T', .5, 1.1), 'T', 'failed'),
    (point('T', .5, 1.), element('point', 'T'), 'T', 'passed'),  # classic fallback is not XML evidence
    (point('P', 1., 0.), point('P', 1., .1), 'P', 'failed'),
    (element('segment', 's'), element('segment', 's', extra='<coords x="0" y="1" z="1"/>'), 's', 'failed'),
])
def test_locus_requires_verified_source_inputs(original, replacement, unverified, status):
    doc, items = imported(locus_body().replace(original, replacement))
    assert items[unverified]['value_check'] == status
    assert native.evaluate(doc).elements[eid(items, 'g')]['state'] == 'defined'
    assert items['g']['category'] == 'differs'
    assert items['g']['reason'] == 'value_unchecked'


def test_stationary_trace_is_unchecked_even_with_verified_inputs():
    body = circle_locus_body().replace(
        command('Midpoint', ['P', 'A'], ['T']) + point('T', 1., 0.),
        command('Mirror', ['P', 'A'], ['R']) + point('R', -2., 0.)
        + command('Midpoint', ['P', 'R'], ['T']) + point('T', 0., 0.))
    doc, items = imported(body)
    assert all(items[name]['value_check'] == 'passed' for name in ('c', 'P', 'T'))
    assert native.evaluate(doc).elements[eid(items, 'g')]['state'] == 'defined'
    assert items['g']['reason'] == 'value_unchecked'


def circle_locus_body():
    return (point('A', 0., 0.) + point('B', 2., 0.)
            + command('Circle', ['A', 'B'], ['c'])
            + element('conic', 'c', extra='<matrix A0="1" A1="1" A2="-4" A3="0" A4="0" A5="0"/>')
            + command('Point', ['c'], ['P']) + point('P', 2., 0.)
            + command('Midpoint', ['P', 'A'], ['T']) + point('T', 1., 0.)
            + command('Locus', ['T', 'P'], ['g']) + element('locus', 'g'))


def circle_locus_scene(chord_steps=.8, *, explicit=False):
    """Keep Q at the middle of a known chord of the unit-circle trace."""
    step = math.tau / 256
    # The coarser 64-vertex chord starts at angle zero. Shorter chords
    # lie symmetrically over the middle of a native chord.
    angle = step * (2 if chord_steps == 4 else .5)
    radius = math.cos(chord_steps * step / 2)
    x, y = radius * math.cos(angle), radius * math.sin(angle)
    args = ['g', str(.5 / 256)] if explicit else ['g']
    return (circle_locus_body() + command('Point', args, ['Q']) + point('Q', x, y)
            + command('Midpoint', ['Q', 'A'], ['Z']) + point('Z', x / 2, y / 2))


@pytest.mark.parametrize('chord_steps', [1., .8])
def test_saved_glider_on_a_native_or_finer_chord_passes(chord_steps):
    doc, items = imported(circle_locus_scene(chord_steps))
    assert all(items[name]['category'] == 'editable' for name in ('g', 'Q', 'Z')), items
    assert doc['inputs'][eid(items, 'Q')] == pytest.approx({'kind': 'pathParameter', 'value': .5 / 256})
    if chord_steps < 1:
        q, z = (math.dist(items[name]['ggb_value']['value'], items[name]['native_value']['value'])
                for name in ('Q', 'Z'))
        assert 1.6e-5 < q < 1 - math.cos(math.pi / 256)
        assert z == pytest.approx(q / 2)


def test_saved_glider_on_a_coarser_chord_differs():
    _, items = imported(circle_locus_scene(4))
    assert items['g']['category'] == 'editable'
    assert all(items[name]['reason'] == 'value_mismatch' for name in ('Q', 'Z'))
    assert items['Q']['delta'] > 1 - math.cos(math.pi / 256)


def test_explicit_locus_parameter_does_not_get_a_chord_allowance():
    _, items = imported(circle_locus_scene(explicit=True))
    assert items['Q']['reason'] == 'value_mismatch'
    assert items['Z']['category'] == 'editable'


def test_unchecked_locus_does_not_give_its_glider_a_chord_allowance():
    body = circle_locus_scene().replace(point('T', 1., 0.), element('point', 'T'))
    _, items = imported(body)
    assert items['g']['reason'] == 'value_unchecked'
    assert items['Q']['reason'] == 'value_mismatch'


@pytest.mark.parametrize('parameter,x', [('0.375', .75), ('-2', 0), ('2', 2)])
def test_point_on_locus_with_an_explicit_parameter(parameter, x):
    doc, items = imported(locus_body() + command('Point', ['g', parameter], ['Q']) + point('Q', x, 1.))
    assert items['Q']['category'] == 'editable', items['Q']
    assert items['Q']['value_check'] == 'passed'
    assert native.evaluate(doc).elements[eid(items, 'Q')]['value'] == pytest.approx({'x': x, 'y': 1})


def test_point_on_locus_parameter_keeps_a_number_dependency():
    body = (locus_body() + element('numeric', 't', extra='<value val="0.375"/>')
            + command('Point', ['g', 't'], ['Q']) + point('Q', .75, 1.))
    doc, items = imported(body)
    assert items['Q']['category'] == 'editable', items['Q']
    assert 't' in items['Q']['depends_on']
    moved = native.evaluate(doc, inputs={eid(items, 't'): {'kind': 'number', 'value': .625}})
    assert moved.elements[eid(items, 'Q')]['value'] == pytest.approx({'x': 1.25, 'y': 1})


def test_describe_names_the_locus_and_its_explicit_parameter():
    body = (locus_body() + element('numeric', 't', extra='<value val="0.375"/>')
            + command('Point', ['g', 't'], ['Q']) + point('Q', .75, 1.))
    doc, _items = imported(body)
    assert 'Отмечаем точку Q на g с параметром t' in native.describe(doc)[-1]


@pytest.mark.parametrize('parameter,xy', [(None, (.75, 2)), ('0.375', (1.25, 1))])
def test_saved_point_off_the_locus_or_at_another_parameter_differs(parameter, xy):
    args = ['g'] + ([parameter] if parameter else [])
    doc, items = imported(locus_body() + command('Point', args, ['Q']) + point('Q', *xy))
    assert items['Q']['category'] == 'differs' and items['Q']['reason'] == 'value_mismatch', items['Q']
