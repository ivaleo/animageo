"""Only equal, nonzero literal trilinear weights have a native lowering."""
import pytest

from animageo import native
from tests.native.ggb_synth import command, element, point
from tests.native.test_native_ggb_centers import VERTICES, producer
from tests.native.test_native_ggb_inline import eid, imported


@pytest.mark.parametrize('coefficients', [('1', '1', '1'), ('-2', '-2.0', '-2E0')])
def test_equal_literal_trilinears_are_live(coefficients):
    doc, items = imported(VERTICES + command('Trilinear', ['A', 'B', 'C', *coefficients], ['T'])
                          + point('T', 2., 2.))
    t = eid(items, 'T')
    assert items['T']['category'] == 'editable' and items['T']['value_check'] == 'passed'
    assert producer(doc, t)['op'] == 'triangle.incenter'
    moved = native.evaluate(doc, inputs={eid(items, 'C'): {'kind': 'point', 'value': [0., 4.5]}})
    assert moved.elements[t]['value'] == {'x': pytest.approx(1.5), 'y': pytest.approx(1.5)}


@pytest.mark.parametrize('coefficients', [('0',)*3, ('n',)*3, ('1+0',)*3, ('1', '1', '2')])
def test_trilinear_refuses_zero_live_or_unequal_ratios(coefficients):
    _, items = imported(VERTICES + element('numeric', 'n', extra='<value val="1"/>')
                        + command('Trilinear', ['A', 'B', 'C', *coefficients], ['T']) + point('T', 2., 2.))
    assert items['T']['category'] == 'picture' and items['T']['native_ids'] == []
