"""Invalid point payloads must not abort translation of an unrelated graph."""
import json
import math

import pytest

from animageo import native
from animageo.geo.lib_elements import Element, Point
from tests.native.ggb_synth import command, element, ggb_bytes, point
from tests.native.test_native_l5_convert import _constr
from tests.native.test_native_l5_ggb import NS, _by_name, _check


@pytest.mark.parametrize('attrs', [
    'x="3" z="1"', 'y="3" z="1"', 'z="1"', '', 'x="3" z="1" other="2"',
    'x="3" z="1" y="NaN"', 'x="3" y="2" z="0"', 'x="1e308" y="3" z="1e-308"',
])
def test_broken_saved_point_is_reported_and_its_unrelated_neighbours_survive(attrs, recwarn):
    body = (point('A', 0., 1.) + element('point', 'P', extra=f'<coords {attrs}/>')
            + command('Line', ['A', 'P'], ['g']) + element('line', 'g') + point('B', 4., 3.))
    doc, report = native.from_ggb(ggb_bytes(body), id_namespace=NS, style_input=True)
    _check(doc, report)
    assert not [w for w in recwarn if issubclass(w.category, RuntimeWarning)]
    rows = _by_name(report)
    assert rows['P']['category'] == 'unsupported' and rows['P']['native_ids'] == []
    assert rows['P']['reason'] in ('parse_error', 'no_registry_op')
    assert rows['P']['ggb_value'] == {'kind': 'point', 'value': None}
    assert ('undefined_source_point', 'P') in [(w['code'], w.get('ggb_name')) for w in report['warnings']]
    assert rows['g']['native_ids'] == [] and rows['g']['category'] in ('unsupported', 'closure')
    assert rows['A']['category'] == rows['B']['category'] == 'editable'
    assert len(doc['elements']) == 2
    json.dumps(report, allow_nan=False)


@pytest.mark.parametrize('attrs', ['x="3" y="4"', 'z="2" x="6" y="8"'])
def test_two_valid_named_coordinates_take_precedence_over_classic_array_order(attrs):
    body = element('point', 'A', extra=f'<coords {attrs}/>')
    doc, report = native.from_ggb(ggb_bytes(body), id_namespace=NS)
    _check(doc, report)
    key = _by_name(report)['A']['native_ids'][0]
    assert doc['inputs'][key] == {'kind': 'point', 'value': [3., 4.]}


@pytest.mark.parametrize('source', ['free', 'literal', 'path'])
@pytest.mark.parametrize('coords', [[], [3.], 2., [[1.], [2.]], [math.inf, 2.]])
def test_bad_classic_coordinates_never_supply_a_free_input(source, coords):
    code = 'A = Point(2, 1)\nB = Point(5, 3)'
    if source == 'path':
        code += '\ns = Segment(A, B)\nP = Point(s)'
    elif source == 'literal':
        code += '\nP = Point(1, 2)'
    c = _constr(code)
    if source == 'free':
        c.add(Element('P', Point(coords)))
    else:
        c.element('P').data = Point(coords)
    doc, report = native.from_construction(c, id_namespace=NS, mode='partial')
    assert native.validate(doc) == []
    rows = {r['name']: r for r in report['elements']}
    assert rows['A']['category'] == rows['B']['category'] == 'editable'
    if source == 'path':
        assert {'code': 'path_parameter_default', 'name': 'P'} in report['warnings']
        key = rows['P']['native_ids'][0]
        assert doc['inputs'][key]['kind'] == 'pathParameter'
        assert math.isfinite(doc['inputs'][key]['value'])
    else:
        assert rows['P']['category'] == 'unsupported' and rows['P']['reason'] == 'no_registry_op'
        assert rows['P']['native_ids'] == []
        with pytest.raises(native.ConvertError):
            native.from_construction(c, id_namespace=NS, mode='strict')
    json.dumps(report, allow_nan=False)
