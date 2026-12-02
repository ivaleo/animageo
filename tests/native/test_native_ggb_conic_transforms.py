"""Conic transform import is checked against synthetic, analytic XML matrices."""
import math

import pytest

from animageo import native
from tests.native.conftest import number_input, point_input
from tests.native.ggb_synth import command, element, point
from tests.native.test_native_ggb_conics import conic_body, matrix
from tests.native.test_native_ggb_inline import eid, imported
from tests.native.test_native_ggb_rotate_angle import producer


def translate_body(saved=(-4, -9, 36 - 4*9 - 9*16, 0, 12, -36)):
    body = (conic_body().replace('"T"', '"Through"') + point('A', 2., 1.) + point('B', 5., -3.)
            + command('Vector', ['A', 'B'], ['v']) + element('vector', 'v', extra='<coords x="3" y="-4" z="0"/>')
            + command('Translate', ['q', 'v'], ['T']))
    return body + (matrix('T', saved) if saved is not None else element('conic', 'T'))


def test_translate_saved_matrix_and_glider_remain_live():
    body = (translate_body() + command('Center', ['T'], ['O']) + point('O', 3., -4.)
            + command('Point', ['q'], ['S']) + point('S', 3., 0.)
            + command('Point', ['T'], ['P']) + point('P', 3., -2.)
            + point('D', -10., -4.) + point('E', 10., -4.)
            + command('Line', ['D', 'E'], ['d']) + element('line', 'd', extra='<coords x="0" y="1" z="4"/>')
            + command('Intersect', ['T', 'd'], ['I', 'J']) + point('I', 0., -4.) + point('J', 6., -4.))
    doc, items = imported(body)
    assert all(items[n]['category'] == 'editable' and items[n]['value_check'] == 'passed'
               for n in ('T', 'P', 'I', 'J', 'O')), items
    assert items['T']['signature'] == 'translate_Kv'
    t = producer(doc, eid(items, 'T'))
    assert t['op'] == 'transform.translate'
    assert t['outputs'] == [{'slot': 'image', 'elementId': eid(items, 'T')}]
    assert doc['operationRegistryVersion'] == '1.15'
    assert doc['inputs'][eid(items, 'P')] != doc['inputs'][eid(items, 'S')]
    moved = native.evaluate(doc, inputs={eid(items, 'B'): point_input(2, 1),
                                         eid(items, 'D'): point_input(-10, 0), eid(items, 'E'): point_input(10, 0)})
    for n, xy in {'O': (0, 0), 'P': (0, 2), 'I': (-3, 0), 'J': (3, 0)}.items():
        assert moved.elements[eid(items, n)]['value'] == pytest.approx(dict(zip('xy', xy)), abs=1e-9)


@pytest.mark.parametrize('saved,status', [
    ((4, 9, -36, 0, 0, 0), 'failed'), (None, 'not_checked'),
    ((4, 9, 'bad', 0, 0, 0), 'not_checked'),
    (('NaN',)*6, 'failed'),
])
def test_saved_matrix_is_not_replaced_by_classic_value(saved, status):
    _doc, items = imported(translate_body(saved))
    assert items['T']['value_check'] == status


def similarity_body():
    return (conic_body() + point('C', 2., 1.) + point('U', 0., 0.) + point('V', 1., 1.)
            + command('Segment', ['U', 'V'], ['s']) + element('segment', 's')
            + command('Line', ['U', 'V'], ['g']) + element('line', 'g', extra='<coords x="-1" y="1" z="0"/>')
            + element('numeric', 'k', extra='<value val="-2"/>')
            + element('angle', 'theta', extra=f'<value val="{math.pi/2}"/>')
            + command('Rotate', ['q', 'theta', 'C'], ['R']) + matrix('R', (9, 4, 49, 0, -27, 4))
            + command('Rotate', ['q', '(theta / 1)'], ['R0']) + matrix('R0', (9, 4, -36, 0, 0, 0))
            + command('Rotate', ['q', f'{math.pi/2}'], ['RN']) + matrix('RN', (9, 4, -36, 0, 0, 0))
            + point('Z', -1., 1.) + command('Angle', ['V', 'U', 'Z'], ['beta'])
            + element('angle', 'beta', extra=f'<value val="{math.pi/2}"/>')
            + command('Rotate', ['q', 'beta'], ['RA']) + matrix('RA', (9, 4, -36, 0, 0, 0))
            + command('Mirror', ['q', 'C'], ['M']) + matrix('M', (4, 9, 64, 0, -16, -18))
            + command('Mirror', ['q', 's'], ['S']) + matrix('S', (9, 4, -36, 0, 0, 0))
            + command('Reflect', ['S', 'g'], ['RR']) + matrix('RR', (4, 9, -36, 0, 0, 0))
            + command('Dilate', ['q', 'k', 'C'], ['D']) + matrix('D', (4, 9, 81, 0, -24, -27))
            + command('Dilate', ['q', '(k * 1)'], ['D0']) + matrix('D0', (4, 9, -144, 0, 0, 0))
            + command('Dilate', ['q', '2'], ['DN']) + matrix('DN', (4, 9, -144, 0, 0, 0))
            + point('K2', 0., 2.) + command('Distance', ['U', 'K2'], ['m'])
            + element('numeric', 'm', extra='<value val="2"/>')
            + command('Dilate', ['q', 'm'], ['DM']) + matrix('DM', (4, 9, -144, 0, 0, 0)))


def test_overloads_saved_images_origins_and_live_numeric_arguments():
    doc, items = imported(similarity_body())
    for name in ('R', 'R0', 'RN', 'RA', 'M', 'S', 'RR', 'D', 'D0', 'DN', 'DM'):
        assert items[name]['category'] == 'editable' and items[name]['value_check'] == 'passed', items[name]
    for name in ('R0', 'RN', 'RA', 'D0', 'DN', 'DM'):
        op = producer(doc, eid(items, name))
        origin = op['args']['center']['elementId']
        assert origin not in doc['inputs']
        assert doc['appearance'][origin]['visible'] is False
        assert doc['appearance'][origin]['locked'] is True
        assert native.evaluate(doc).elements[origin]['value'] == {'x': 0, 'y': 0}
    assert producer(doc, eid(items, 'M'))['op'] == 'transform.reflect_point'
    assert producer(doc, eid(items, 'S'))['op'] == producer(doc, eid(items, 'RR'))['op'] == 'transform.reflect_line'
    assert producer(doc, producer(doc, eid(items, 'RA'))['args']['angle']['elementId'])['op'] == 'measure.angle'
    assert items['DM']['signature'] == 'dilate_Km'
    moved = native.evaluate(doc, inputs={eid(items, 'theta'): {'kind': 'angle', 'value': math.pi},
                                         eid(items, 'k'): number_input(3)})
    assert moved.elements[eid(items, 'R0')]['value']['axis'] == pytest.approx([-1, 0], abs=1e-12)
    assert moved.elements[eid(items, 'D0')]['value']['a'] == pytest.approx(9)


def test_undefined_circle_does_not_enter_the_conic_transform_path():
    body = (point('O', 0., 0.) + point('A', 1., 0.)
            + command('Circle', ['O', '0'], ['c']) + matrix('c', (1, 1, 0, 0, 0, 0))
            + command('Vector', ['O', 'A'], ['v']) + element('vector', 'v', extra='<coords x="1" y="0" z="0"/>')
            + command('Translate', ['c', 'v'], ['d']) + matrix('d', (1, 1, 1, 0, -1, 0)))
    doc, items = imported(body)
    assert doc['elements'][eid(items, 'c')]['type'] == 'circle'
    assert items['d']['reason'] == 'no_registry_op' and items['d']['native_ids'] == []
