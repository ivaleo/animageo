"""A side of an imported polygon needs only its endpoints."""
import pytest

from animageo import native
from tests.native.ggb_synth import command, element, expression, point
from tests.native.test_native_ggb_inline import eid, imported


def triangle(*, sparse=False, unsupported=False):
    c = command('UnknownPoint', ['n'], ['C']) if unsupported else expression('C', '(1, sqrt(n))', 'point')
    outputs = '<output a0="p" a1="AB" a3="CA"/>' if sparse else '<output a0="p" a1="AB" a2="BC" a3="CA"/>'
    return (point('A', 0., 0.) + point('B', 4., 0.)
            + element('numeric', 'n', extra='<value val="1"/>') + c + point('C', 1., 1.)
            + '<command name="Polygon"><input a0="A" a1="B" a2="C"/>' + outputs + '</command>'
            + element('polygon', 'p') + element('segment', 'AB', extra='<coords x="0" y="4" z="0"/>')
            + ('' if sparse else element('segment', 'BC', extra='<coords x="-1" y="-3" z="4"/>'))
            + element('segment', 'CA', extra='<coords x="1" y="-1" z="0"/>')
            + command('Midpoint', ['AB'], ['M']) + point('M', 2., 0.))


@pytest.mark.parametrize('sparse', [False, True])
def test_side_and_its_midpoint_survive_an_unrelated_undefined_vertex(sparse):
    doc, rows = imported(triangle(sparse=sparse))
    assert all(e['category'] == 'editable' for e in rows.values())
    assert rows['AB']['depends_on'] == ['A', 'B']
    assert rows['CA']['depends_on'] == ['C', 'A']
    doc = native.load(native.dumps(doc))
    for n in (1., -1., 4.):
        result = native.evaluate(doc, inputs={eid(rows, 'n'): {'kind': 'number', 'value': n},
                                             eid(rows, 'B'): {'kind': 'point', 'value': [6., 0.]}}).elements
        assert result[eid(rows, 'AB')]['value']['length'] == 6
        assert result[eid(rows, 'M')]['value'] == {'x': 3., 'y': 0.}
        if n < 0:
            for name in ('C', 'p', 'CA', *(() if sparse else ('BC',))):
                assert result[eid(rows, name)]['state'] == 'undefined'
        else:
            assert result[eid(rows, 'p')]['value']['area'] == pytest.approx(3 * n**.5)
            assert result[eid(rows, 'CA')]['value']['a'] == [1., n**.5]


def test_untranslatable_vertex_does_not_remove_an_independent_side():
    doc, rows = imported(triangle(unsupported=True))
    assert not rows['C']['native_ids'] and not rows['p']['native_ids']
    assert rows['AB']['category'] == rows['M']['category'] == 'editable'
    assert native.evaluate(doc).elements[eid(rows, 'AB')]['value']['length'] == 4


def test_split_sides_keep_the_polygon_boundary_layer_but_other_segments_do_not():
    body = triangle() + command('Segment', ['A', 'B'], ['copy']) + element('segment', 'copy')
    doc, rows = imported(body)
    side = eid(rows, 'AB')
    copy = eid(rows, 'copy')
    assert doc['appearance'][side]['polygonSide'] is True
    assert 'polygonSide' not in doc['appearance'].get(copy, {})
    assert native.min_registry_version(doc) == doc['operationRegistryVersion'] == '1.17'
    restored = native.load(native.dumps(doc))
    style = {'rendering': {'polygon_boundary_layer': 'top'}}
    paint = native.resolve_paint(restored, style)['elements']
    assert paint[side]['stroke']['z'] == pytest.approx(10., abs=1e-4)
    assert paint[copy]['stroke']['z'] < 10.
    assert native.resolve_paint(restored)['elements'][side]['stroke']['z'] < 10.
    doc['operationRegistryVersion'] = '1.16'
    assert any(i.code == 'needs_newer_registry' and i.elementId == side for i in native.validate(doc))


@pytest.mark.parametrize('target,flag', [('p', True), ('AB', 1), ('AB', 'yes'), ('AB', False), (None, True)])
def test_polygon_side_metadata_is_checked_on_load(target, flag):
    doc, rows = imported(triangle())
    key = 'absent' if target is None else eid(rows, target)
    doc.setdefault('appearance', {}).setdefault(key, {})['polygonSide'] = flag
    with pytest.raises(native.LoadError):
        native.load(doc)


def test_redefining_a_split_side_as_a_line_drops_the_layer_hint():
    doc, rows = imported(triangle())
    side = eid(rows, 'CA')
    op_id = doc['elements'][side]['producer']['operationId']
    op = doc['operations'][op_id]
    original = native.load(doc)
    result = native.redefine(original, op_id, {'op': 'line.by_points', 'args': op['args']},
                             slot_map={'segment': 'line'})
    assert original.data['appearance'][side]['polygonSide'] is True
    assert 'polygonSide' not in result.document.data['appearance'].get(side, {})
    assert result.document.elements[side]['type'] == 'line'
