"""GGB triangle centers use existing editable point operations."""
import pytest

from animageo import native
from tests.native.ggb_synth import command, element, point
from tests.native.test_native_ggb_inline import eid, imported


VERTICES = point('A', 0., 0.) + point('B', 6., 0.) + point('C', 0., 8.)


def producer(doc, eid):
    return doc['operations'][doc['elements'][eid]['producer']['operationId']]


@pytest.mark.parametrize('index, op, xy, moved_xy', [
    (1, 'triangle.incenter', (2., 2.), (1.5, 1.5)),
    (2, 'triangle.centroid', (2., 8/3), (2., 1.5)),
    (3, 'triangle.circumcenter', (3., 4.), (3., 2.25)),
    (4, 'triangle.orthocenter', (0., 0.), (2., 16/9)),
])
def test_triangle_center_is_live(index, op, xy, moved_xy):
    # XML attribute order is independent of positional order.
    center = (f'<command name="TriangleCenter"><input a3="{index}" a1="B" a2="C" a0="A"/>'
              '<output a0="X"/></command>')
    doc, items = imported(VERTICES + center + point('X', *xy))
    x = eid(items, 'X')
    assert items['X']['category'] == 'editable' and items['X']['value_check'] == 'passed'
    assert producer(doc, x)['op'] == op
    assert [producer(doc, x)['args'][slot]['elementId'] for slot in ('a', 'b', 'c')] == [
        eid(items, n) for n in ('A', 'B', 'C')]
    c = [2. if index == 4 else 0., 4.5]
    moved = native.evaluate(doc, inputs={eid(items, 'C'): {'kind': 'point', 'value': c}})
    assert moved.elements[x]['value'] == {'x': pytest.approx(moved_xy[0]), 'y': pytest.approx(moved_xy[1])}


def test_triangle_center_keeps_dependents_and_checks_saved_coordinates():
    center = command('TriangleCenter', ['A', 'B', 'C', '3'], ['O'])
    dependents = (command('Circle', ['O', 'A'], ['c'])
                  + element('conic', 'c', extra='<matrix A0="1" A1="1" A2="0" A3="0" A4="-3" A5="-4"/>')
                  + command('Line', ['O', 'A'], ['g'])
                  + element('line', 'g', extra='<coords x="4" y="-3" z="0"/>'))
    _, items = imported(VERTICES + center + point('O', 3., 4.) + dependents)
    assert all(items[n]['category'] == 'editable' for n in ('O', 'c', 'g'))
    _, stale = imported(VERTICES + center + point('O', 3., 5.))
    assert stale['O']['category'] == 'differs' and stale['O']['value_check'] == 'failed'


@pytest.mark.parametrize('index', ['n', '1+2', '5', '3.2'])
def test_triangle_center_refuses_nonliteral_or_unknown_index(index):
    _, items = imported(VERTICES + element('numeric', 'n', extra='<value val="3"/>')
                        + command('TriangleCenter', ['A', 'B', 'C', index], ['O']) + point('O', 3., 4.))
    assert items['O']['category'] == 'picture' and items['O']['native_ids'] == []

