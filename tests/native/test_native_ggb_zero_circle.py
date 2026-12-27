"""A three-point GeoGebra circle can collapse to its common defining point."""
import json
import math

import pytest

from animageo import native
from animageo.native import parity
from animageo.native._fixture_compare import same_fixture
from tests.native.conftest import NATIVE_DIR, DocBuilder, num, point_input, ref, ref_list
from tests.native.test_native_bridge import bridge_values, same_as_evaluate


def circle_doc(*, ordinary=False, downstream=False):
    b = DocBuilder('ggb_zero_circle', registry_version='1.17')
    for key in 'ABC':
        b.free(key, 1., 1.)
    b.op('op_c', 'circle.three_points' if ordinary else 'circle.three_points_ggb',
         {s: ref(s.upper()) for s in 'abc'}, [('circle', 'c', 'circle'), ('center', 'O', 'point')])
    b.on_path('P', 'c', .72)
    if not downstream:
        return b.doc
    b.free('D', 3., 1.).free('E', 1., 3.)
    b.line('h', 'A', 'D').line_circle('X', 'Y', 'h', 'c')
    b.circle('k', 'D', 'A').circle_circle('U', 'V', 'k', 'c')
    b.op('op_H', 'point.center', {'of': ref('c')}, [('center', 'H', 'point')])
    b.op('op_F', 'point.closest', {'path': ref('c'), 'point': ref('D')}, [('foot', 'F', 'point')])
    for key, measure in [('r', 'radius'), ('a', 'area'), ('p', 'perimeter')]:
        b.op('op_' + key, 'measure.' + measure, {'of': ref('c')}, [('number', key, 'number')])
    b.op('op_t', 'line.tangent_at', {'point': ref('A'), 'circle': ref('c')}, [('line', 't', 'line')])
    for key in ('A', 'D'):
        b.op('op_t' + key, 'line.tangents_from_point', {'point': ref(key), 'circle': ref('c')},
             [(kind + '.' + str(i), key + kind + str(i), type_)
              for kind, type_ in [('tangent', 'line'), ('touch', 'point')] for i in (1, 2)])
    b.op('op_i', 'transform.reflect_point', {'obj': ref('c'), 'point': ref('D')}, [('image', 'i', 'circle')])
    b.op('op_j', 'transform.dilate', {'obj': ref('c'), 'factor': num(-2.), 'center': ref('D')},
         [('image', 'j', 'circle')])
    b.op('op_th', 'line.common_tangents', {'first': ref('c'), 'second': ref('k'),
                                            'kind': {'kind': 'string', 'value': 'external'}, 'index': num(0)},
         [('line', 'th', 'line')])
    b.op('op_z', 'conic.from_circle', {'circle': ref('c')}, [('conic', 'z', 'conic')])
    b.op('op_K', 'conic.from_circle', {'circle': ref('k')}, [('conic', 'K', 'conic')])
    for first, second in [('c', 'K'), ('K', 'c')]:
        b.op('op_m' + first, 'intersect.conic_conic', {'first': ref(first), 'second': ref(second)},
             [(slot, 'm' + first + str(i), 'point') for i, slot in enumerate(('first', 'second', 'third', 'fourth'))])
    b.op('op_f', 'function.expr', {'expr': {'kind': 'expr', 'ast': {'num': 1.}}, 'refs': ref_list()},
         [('function', 'f', 'function')])
    b.op('op_g', 'intersect.function_conic', {'function': ref('f'), 'conic': ref('c'), 'count': num(3)},
         [('point.' + str(i), 'g' + str(i), 'point') for i in range(1, 4)])
    return b.doc


def test_identical_coordinates_only_and_independent_ordinary_semantics():
    doc = circle_doc()
    assert native.validate(doc) == []
    assert native.min_registry_version(doc) == '1.17'
    checked = native.load(native.dumps(doc))
    ev = native.evaluate(checked).elements
    assert ev['c']['value'] == {'c': [1., 1.], 'r': 0.}
    assert ev['P']['value'] == ev['O']['value'] == {'x': 1., 'y': 1.}
    assert native.check(checked).results['op_c:through_all'] == 'passed'
    for changes in [{'C': point_input(1., 1. + 1e-13)}, {'C': point_input(2., 1.)},
                    {'B': point_input(2., 1.), 'C': point_input(3., 1.)}]:
        values = native.evaluate(checked, inputs=changes).elements
        assert values['c']['reason'] == values['O']['reason'] == 'collinear_points'
        assert values['P']['reason'] == 'upstream'
    ordinary = circle_doc(ordinary=True)
    assert native.evaluate(ordinary).elements['c']['reason'] == 'collinear_points'
    separated = {'B': point_input(3., 1.), 'C': point_input(1., 3.)}
    assert native.evaluate(checked, inputs=separated).elements == native.evaluate(ordinary, inputs=separated).elements
    assert native.evaluate(checked).elements == ev


def test_projection_and_downstream_operations_on_the_singleton():
    doc = circle_doc(downstream=True)
    assert native.validate(doc) == []
    ev = native.evaluate(doc).elements
    assert native.project(doc, 'P', (1., 1.)) == 0.
    assert native.project(doc, 'P', (1., 2.)) == pytest.approx(math.pi/2)
    for key in ('P', 'H', 'F', 'X', 'Y', 'U', 'V', 'Dtouch1', 'Dtouch2',
                'mc0', 'mc1', 'mK0', 'mK1', 'g1', 'g2'):
        assert ev[key]['value'] == {'x': 1., 'y': 1.}, key
    for key in ('X', 'Y', 'U', 'V', 'mc0', 'mc1', 'mK0', 'mK1', 'g1', 'g2'):
        assert ev[key]['detail'] == {'multiplicity': 2}
    for key in ('mc2', 'mK3', 'g3'):
        assert ev[key]['reason'] == 'branch_absent'
    for key in ('r', 'p', 'a'):
        assert ev[key]['value']['value'] == 0.
    assert ev['i']['value'] == {'c': [5., 1.], 'r': 0.}
    assert ev['j']['value'] == {'c': [7., 1.], 'r': 0.}
    assert ev['th']['detail'] == {'multiplicity': 2}
    assert ev['z']['reason'] == 'degenerate_conic'
    for key in ('t', 'Atangent1', 'Atangent2', 'Atouch1', 'Atouch2'):
        assert ev[key]['reason'] == 'nonpositive_radius'
    assert ev['Dtangent1']['value'] == ev['Dtangent2']['value']
    assert 'failed' not in native.check(doc).results.values()
    c, names, _ = bridge_values(doc)
    same_as_evaluate(c, names, doc, {})
    away = {key: point_input(1., 2.) for key in 'ABC'}
    moved = native.evaluate(doc, inputs=away).elements
    assert moved['g1']['reason'] == 'no_intersection'
    doc['operations']['op_f']['args']['min'] = num(1.5)
    doc['operations']['op_K']['args']['circle'] = ref('i')
    filtered = native.evaluate(doc).elements
    assert filtered['g1']['reason'] == 'no_intersection'
    assert filtered['mK0']['reason'] == 'upstream'
    doc['operations']['op_K']['args']['circle'] = ref('k')
    doc['operations']['op_k']['args']['through'] = ref('E')
    disjoint = native.evaluate(doc).elements
    assert disjoint['mc0']['reason'] == disjoint['mK0']['reason'] == 'no_intersection'


@pytest.mark.manim
def test_render_singleton_circle_and_restore_its_radius(tmp_path):
    pytest.importorskip('manim')
    doc = circle_doc()
    doc['appearance'] = {e: {'visible': e == 'c', 'label': {'mode': 'none'}} for e in doc['elements']}
    drawn = []
    for i, inputs in enumerate([{}, {'B': point_input(3., 1.), 'C': point_input(1., 3.)}, {}]):
        target = tmp_path / f'frame{i}.svg'
        result = native.render(doc, out=target, inputs=inputs)
        data = target.read_bytes().lower()
        assert b'<svg' in data and b'nan' not in data and b'infinity' not in data
        box = result.report['elements']['c']['box']
        drawn.append(box[2] - box[0])
    assert drawn[0] == drawn[2] < drawn[1]


def circle_scene():
    return {'format': 'animageo-parity/v1', 'id': 'ggb_zero_circle',
            'document': circle_doc(downstream=True), 'cases': [
                {'name': 'singleton'},
                {'name': 'separated', 'inputs': {'B': point_input(3., 1.), 'C': point_input(1., 3.)}},
                {'name': 'pair', 'inputs': {'B': point_input(3., 1.)}},
                {'name': 'collinear', 'inputs': {'B': point_input(3., 1.), 'C': point_input(4., 1.)}},
                {'name': 'return', 'inputs': {k: point_input(1., 2.) for k in 'ABC'}},
            ]}


def test_singleton_circle_fixture():
    saved = json.loads((NATIVE_DIR / 'parity/v1/ggb/ggb_zero_circle.json').read_text(encoding='utf-8'))
    assert same_fixture(saved, parity.generate_scene(circle_scene()))
    assert parity.verify_fixture(saved) == []
