"""Linear GGB commands preserve saved branches and guarded angle sectors."""
import math

import pytest

from animageo import native
from tests.native.ggb_synth import command, element, point
from tests.native.test_native_ggb_inline import eid, imported
from tests.native.test_native_ggb_texts import text


def linear(cmd, args, label, coeffs):
    a, b, c = coeffs
    return command(cmd, args, [label]) + element('line' if cmd == 'Line' else 'segment', label,
                                              extra=f'<coords x="{a}" y="{b}" z="{c}"/>')


def carriers():
    return (point('A', 1., 2.) + point('B', 4., 2.) + point('C', 1., 6.) + point('D', 1., -1.)
            + linear('Segment', ['A', 'B'], 's', (0, 3, -6))
            + linear('Line', ['A', 'C'], 'g', (-4, 0, 4))
            + linear('Segment', ['A', 'C'], 't', (-4, 0, 4))
            + linear('Segment', ['A', 'D'], 'u', (3, 0, -3)))


@pytest.mark.parametrize('args', [('s', 'g'), ('g', 's')])
def test_mixed_bisectors_bind_by_saved_geometry(args):
    body = (carriers() + command('AngularBisector', args, ['down', 'up'])
            + element('line', 'down', extra='<coords x="1" y="1" z="-3"/>')
            + element('line', 'up', extra='<coords x="-1" y="1" z="-1"/>'))
    doc, items = imported(body)
    assert all(items[n]['category'] == 'editable' and items[n]['value_check'] == 'passed' for n in ('up', 'down'))
    slots = [doc['elements'][eid(items, n)]['producer'] for n in ('down', 'up')]
    assert [p['slot'] for p in slots] == ['external', 'internal']
    assert slots[0]['operationId'] == slots[1]['operationId']
    op = doc['operations'][slots[0]['operationId']]
    assert op['op'] == 'line.angle_bisectors_of_lines'
    assert [op['args'][slot]['elementId'] for slot in ('first', 'second')] == [eid(items, n) for n in args]


@pytest.mark.parametrize('second', ['g', 't'])
def test_linear_angle_preserves_saved_value_and_sector(second):
    doc, items = imported(carriers() + command('Angle', ['s', second], ['w'])
                          + element('angle', 'w', extra=f'<value val="{math.pi/2}"/><angleStyle val="1"/>'))
    assert items['w']['category'] == 'editable' and items['w']['value_check'] == 'passed'
    w = eid(items, 'w')
    op = doc['operations'][doc['elements'][w]['producer']['operationId']]
    assert op['op'] == 'angle.between_lines'
    value = native.evaluate(doc).elements[w]['value']
    assert value['vertex'] == pytest.approx([1., 2.])
    assert [value['a0'], value['a1'], value['size']] == pytest.approx([0., math.pi/2, math.pi/2])


@pytest.mark.parametrize('second, size, style', [
    ('u', 3*math.pi/2, 0), ('t', math.pi/2, 2), ('u', math.pi/2, 1),
])
def test_segment_angle_refuses_unmatched_raw_value_or_sector(second, size, style):
    _, items = imported(carriers() + command('Angle', ['s', second], ['w'])
                        + element('angle', 'w', extra=f'<value val="{size}"/><angleStyle val="{style}"/>'))
    assert items['w']['category'] == 'unsupported' and items['w']['native_ids'] == []


@pytest.mark.parametrize('collapsed', [False, True])
def test_mixed_bisectors_keep_saved_parallel_or_undefined_slots(collapsed):
    body = (point('A', 1., 2.) + point('B', 4., 2.) + point('C', 1., 4.) + point('D', 4., 4.)
            + linear('Line', ['C', 'D'], 'g', (0, 3, -12))
            + linear('Segment', ['A', 'A' if collapsed else 'B'], 's', (0, 0, 0) if collapsed else (0, 3, -6))
            + command('AngularBisector', ['s', 'g'], ['absent', 'mid'])
            + element('line', 'absent', extra='<coords x="NaN" y="NaN" z="NaN"/>')
            + element('line', 'mid', extra='<coords x="NaN" y="NaN" z="NaN"/>' if collapsed
                      else '<coords x="0" y="1" z="-3"/>'))
    doc, items = imported(body)
    assert all(items[n]['category'] == 'editable' and items[n]['value_check'] == 'passed'
               for n in ('mid', 'absent'))
    states = native.evaluate(doc).elements
    assert states[eid(items, 'absent')]['state'] == 'undefined'
    assert states[eid(items, 'mid')]['state'] == ('undefined' if collapsed else 'defined')


def test_segment_angle_refuses_a_shifted_saved_sector_vertex():
    body = carriers().replace('<coords x="-4" y="0" z="4"/></element>',
                              '<coords x="-4" y="0" z="8"/></element>')
    body += (command('Angle', ['s', 't'], ['w'])
             + element('angle', 'w', extra=f'<value val="{math.pi/2}"/><angleStyle val="1"/>'))
    _, items = imported(body)
    assert items['w']['category'] == 'unsupported' and items['w']['native_ids'] == []


def test_minor_segment_angle_keeps_raw_source_and_live_numeric_value():
    body = (carriers() + point('K', 2., 2.)
            + command('Angle', ['s', 'u'], ['w'])
            + element('angle', 'w', extra=f'<value val="{3 * math.pi/2}"/><angleStyle val="1"/>')
            + command('Rotate', ['K', 'w', 'A'], ['Q']) + point('Q', 1., 3.)
            + text('size', '"Angle = " + w', latex=False))
    doc, items = imported(body)
    assert all(items[n]['category'] == 'editable' for n in ('w', 'Q', 'size'))
    assert items['w']['ggb_value']['value'] == pytest.approx(3 * math.pi/2)
    assert items['w']['native_value']['value'] == pytest.approx(math.pi/2)
    w, q = eid(items, 'w'), eid(items, 'Q')
    for target, sides in [((4., -1.), (7 * math.pi/4, 2 * math.pi)), ((4., 5.), (0., math.pi/4))]:
        inputs = native.drag(doc, {}, eid(items, 'D'), target)['inputs']
        states = native.evaluate(doc, inputs=inputs).elements
        a = states[w]['value']
        assert [a['a0'], a['a1'], a['size']] == pytest.approx([*sides, math.pi/4])
        assert states[q]['value'] == pytest.approx(dict(x=1 + math.sqrt(.5), y=2 + math.sqrt(.5)))
        assert states[eid(items, 'size')]['value']['text'] == 'Angle = 45°'


@pytest.mark.parametrize('second, raw', [('t', math.pi/2), ('u', 3*math.pi/2)])
@pytest.mark.parametrize('style', [None, 0, 1, 2, 3, 1.5])
def test_only_explicit_minor_range_is_supported_in_both_orientations(second, raw, style):
    mode = '' if style is None else f'<angleStyle val="{style}"/>'
    body = (carriers() + command('Angle', ['s', second], ['w'])
            + element('angle', 'w', extra=mode + f'<value val="{raw}"/>'))
    doc, items = imported(body)
    angle = items['w']
    if style == 1:
        assert angle['category'] == 'editable' and angle['value_check'] == 'passed'
        assert angle['ggb_value']['value'] == raw and angle['native_value']['value'] == math.pi/2
        moved = 'C' if second == 't' else 'D'
        target = (4., -1.) if second == 't' else (4., 5.)
        inputs = native.drag(doc, {}, eid(items, moved), target)['inputs']
        value = native.evaluate(doc, inputs=inputs).elements[eid(items, 'w')]['value']
        assert value['size'] == pytest.approx(math.pi/4)
    else:
        assert angle['category'] == 'unsupported' and angle['native_ids'] == []
        assert angle['reason'] == 'unsupported_signature'
