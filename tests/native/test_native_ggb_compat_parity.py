"""Cross-kernel fixtures for the GeoGebra-specific registry extensions."""
import json

import pytest

from animageo.native import parity
from animageo.native._fixture_compare import same_fixture
from tests.native.conftest import NATIVE_DIR, DocBuilder, num, ref
from tests.native.ggb_synth import command, point
from tests.native.test_native_ggb_angle_slider import slider_body as angle_slider_body
from tests.native.test_native_ggb_at_parameter import parameter_body
from tests.native.test_native_ggb_bounded import bound_body, numeric_body
from tests.native.test_native_ggb_conic_parameter import five_body, glider_body, swap, vertical
from tests.native.test_native_ggb_degenerate import coords
from tests.native.test_native_ggb_dilate_graph import dilation_document
from tests.native.test_native_ggb_graph_call import X, Y, double, graph_call_body, graph_doc
from tests.native.test_native_ggb_graph_intersection import graph_line_body, pair_body
from tests.native.test_native_ggb_inline import eid, imported
from tests.native.test_native_ggb_intersection_frame import intersection_body
from tests.native.test_native_ggb_known_intersection import cc_body, lc_body
from tests.native.test_native_ggb_line_parameter import bisector_body, on_line, tangent_body
from tests.native.test_native_ggb_live_visibility import live, live_body
from tests.native.test_native_ggb_small_geometry import indexed_pair_body


def nested_body():
    return (point('A', 0., 0.) + point('B', 4., 0.) + point('Q', 1., 2.)
            + command('Segment', ['A', 'B'], ['s']) + coords('segment', 's', 0., 4., 0.)
            + command('OrthogonalLine', ['Q', 's'], ['f']) + coords('line', 'f', -4., 0., 4.)
            + command('Line', ['Q', 'f'], ['g']) + coords('line', 'g', -4., 0., 4.)
            + on_line(x=1., y=4.))


def glider_cases(kind):
    return {
        'negative-dot': {n: ('point', v) for n, v in swap(kind).items()},
        'zero-dot': {n: ('point', v) for n, v in vertical(kind).items()},
        'drag': {**{n: ('point', v) for n, v in swap(kind).items()}, 'P': ('pathParameter', .5)},
    }


CASES = {
    'ggb_graph_meet': (pair_body, {
        'between-nodes': {'a': ('number', .37)},
        'contact': {'a': ('number', 0.)},
        'missing': {'a': ('number', -1.)},
    }),
    'ggb_graph_line': (graph_line_body, {
        'vertical': {'A': ('point', [-.75, 0.]), 'B': ('point', [-.75, 5.])},
        'horizontal': {'A': ('point', [-1., .37]), 'B': ('point', [1., .37])},
        'contact': {'A': ('point', [-1., 0.]), 'B': ('point', [1., 0.])},
        'collapsed': {'B': ('point', [2., 0.])},
    }),
    'ggb_graph_call': (graph_call_body, {
        'move-source': {'A': ('point', [1.25, 4.])},
        'move-both': {'a': ('number', 1.), 'b': ('number', -2.)},
    }),
    'ggb_ellipse_axis': (glider_body, glider_cases('Ellipse')),
    'ggb_hyperbola_axis': (lambda: glider_body('Hyperbola'), glider_cases('Hyperbola')),
    'ggb_five_points_axis': (five_body, {
        'change-kind': {'E': ('point', [5., 1.])},
        'move': {'E': ('point', [2., 1.5])},
    }),
    'ggb_shared_circle_point': (cc_body, {
        'reverse': {'T': ('point', [0., -1.])},
        'contact': {'T': ('point', [-1., 0.])},
        'coincident': {'T': ('point', [1., 0.])},
    }),
    'ggb_shared_line_point': (lc_body, {
        'contact': {'B': ('point', [2., 1.])},
        'reverse': {'B': ('point', [4., 1.])},
        'collapse': {'B': ('point', [2., 0.])},
    }),
    'ggb_ray_arc': (indexed_pair_body, {
        'from-below': {'D': ('point', [0., -3.]), 'E': ('point', [0., -1.])},
        'from-above': {'D': ('point', [0., 3.]), 'E': ('point', [0., 1.])},
        'tangent': {'D': ('point', [-3., 2.]), 'E': ('point', [3., 2.])},
        'outside-arc': {'D': ('point', [-3., -1.]), 'E': ('point', [3., -1.])},
        'behind-ray': {'D': ('point', [3., 1.]), 'E': ('point', [4., 1.])},
        'miss': {'D': ('point', [-3., 3.]), 'E': ('point', [3., 3.])},
        'collapsed-ray': {'D': ('point', [3., 1.])},
    }),
    'ggb_intersection_parameter': (intersection_body, {
        'move': {'D': ('point', [3., 3.])},
        'parallel': {'D': ('point', [3., -1.])},
        'reverse': {'D': ('point', [1., -3.])},
    }),
    'ggb_live_visibility': (live_body, {
        'show': {'gate': ('number', 1.)},
        'step': {'gate': ('number', 1.), 'n': ('number', 1.)},
        'boundary': {'P': ('point', [3., 0.])},
    }),
    'ggb_normalized_parameter': (parameter_body, {
        'move': {'t': ('number', .25), 'A': ('point', [4., 0.])},
        'start': {'t': ('number', -.5)},
        'end': {'t': ('number', 2.)},
        'coincident': {'A': ('point', [0., 0.])},
    }),
    'ggb_numeric_bounds': (numeric_body, {
        'lower': {'lo': ('number', 2.)},
        'upper': {'a': ('number', -.5)},
        'invalid': {'lo': ('number', 4.)},
    }),
    'ggb_geometric_bound': (bound_body, {
        'narrow': {'B': ('point', [1., 1.])},
        'undefined': {'B': ('point', [0., 0.])},
        'input': {'n': ('number', .4)},
    }),
    'ggb_angle_degrees': (angle_slider_body, {
        'lower': {'a': ('angle', -2.)},
        'between-steps': {'a': ('angle', .173)},
        'upper': {'a': ('angle', 2.)},
    }),
    'ggb_angle_bound': (lambda: bound_body('angle'), {
        'undefined': {'B': ('point', [0., 0.])},
        'narrow': {'B': ('point', [1., 1.])},
        'input': {'n': ('angle', 4.)},
    }),
    'ggb_bisector_parameter': (bisector_body, {
        'stretch': {'B': ('point', [8., 0.])},
        'tilt': {'B': ('point', [4., 2.])},
        'coincident': {'B': ('point', [0., 0.])},
        'reverse': {'B': ('point', [-4., 0.])},
        'drag': {'P': ('pathParameter', -1.5)},
    }),
    'ggb_parallel_parameter': (nested_body, {
        'rotate': {'B': ('point', [0., 8.]), 'Q': ('point', [-2., 3.])},
        'coincident': {'B': ('point', [0., 0.])},
    }),
    'ggb_tangent_parameter': (tangent_body, {
        'move': {'r': ('number', 3.), 'A': ('point', [2., 1.]), 'B': ('point', [2., 11.])},
        'zero': {'r': ('number', 0.)},
    }),
}


def invalid_parameters():
    """Hand-authored operations must reject unsupported paths and bounds."""
    name = 'ggb_invalid_parameters'
    b = DocBuilder(name, registry_version='1.17')
    b.free('A', 0., 0.).free('B', 2., 0.).line('f', 'A', 'B')
    b.op('op_P', 'point.on_ggb_line', {'path': ref('f')}, [('point', 'P', 'point')])
    b.doc['inputs']['P'] = {'kind': 'pathParameter', 'value': .25}
    b.op('op_Q', 'point.at_parameter', {'path': ref('f'), 'parameter': num(.5)}, [('point', 'Q', 'point')])
    b.free('T', 1., 2.)
    b.op('op_E', 'conic.ellipse_foci_point', {'f1': ref('A'), 'f2': ref('B'), 'through': ref('T')},
         [('conic', 'E', 'conic')])
    b.op('op_R', 'point.on_ggb_conic', {'path': ref('E'), 'axisX': num(0.), 'axisY': num(0.)},
         [('point', 'R', 'point')])
    b.doc['inputs']['R'] = {'kind': 'pathParameter', 'value': .25, 'pathKind': 'ellipse'}
    b.op('op_S', 'polygon.regular_ggb', {'a': ref('A'), 'b': ref('B'), 'n': num(2)},
         [('polygon', 'S', 'polygon')])
    for op, kind in [('number.bounded', 'number'), ('number.bounded_angle', 'angle')]:
        b.op('op_' + kind, op, {'min': num(2.), 'max': num(1.)}, [('number', kind, 'number')])
        b.doc['inputs'][kind] = {'kind': kind, 'value': 1.}
    return {'format': 'animageo-parity/v1', 'id': name, 'document': b.doc, 'cases': [{'name': 'invalid'}]}


GRAPH_SCENES = ('ggb_graph_empty', 'ggb_graph_bounded', 'ggb_graph_edited', 'ggb_graph_limit',
                'ggb_dilate_bounded', 'ggb_dilate_open', 'ggb_dilate_limit')


def graph_scene(name):
    if name.startswith('ggb_dilate_'):
        if name == 'ggb_dilate_limit':
            doc = dilation_document(double(X, 5))
        else:
            doc = dilation_document(domain=(None if name.endswith('open') else -2., 4.))
        doc['documentId'] = name
        cases = [
            {'name': 'saved'},
            {'name': 'negative', 'inputs': {
                'k': num(-2.), 'a': num(1.), 'C': {'kind': 'point', 'value': [-1., 2.]}}},
            {'name': 'zero', 'inputs': {'k': num(0.)}},
            {'name': 'tiny', 'inputs': {'k': num(1e-18)}},
        ]
        if name == 'ggb_dilate_bounded':
            cases.append({'name': 'overflow', 'inputs': {'k': num(1.e308)}})
        return {'format': 'animageo-parity/v1', 'id': name, 'document': doc, 'cases': cases}
    if name == 'ggb_graph_limit':
        doc = graph_doc(double(X, 7), double(Y, 7), bounds=(None, None))
    elif name == 'ggb_graph_empty':
        doc = graph_doc(domain=(1., -2.))
    elif name == 'ggb_graph_edited':
        doc = graph_doc(base={'op': '-', 'args': [{'ref': 0}, X]})
    else:
        doc = graph_doc()
    doc['documentId'] = name
    return {'format': 'animageo-parity/v1', 'id': name, 'document': doc,
            'cases': [{'name': 'saved'}, {'name': 'change', 'inputs': {'a': num(4.), 'b': num(-2.)}}]}


def scene(name):
    if name in GRAPH_SCENES:
        return graph_scene(name)
    if name == 'ggb_invalid_parameters':
        return invalid_parameters()
    body, changes = CASES[name]
    if body is live_body:
        doc, _, items = live(body())
    else:
        doc, items = imported(body())
    assert all(row['category'] == 'editable' for row in items.values())
    doc['documentId'] = name
    cases = [{'name': 'saved'}] + [
        {'name': label, 'inputs': {eid(items, key): {'kind': kind, 'value': value}
                                   for key, (kind, value) in change.items()}}
        for label, change in changes.items()]
    if name in ('ggb_ellipse_axis', 'ggb_hyperbola_axis'):
        entry = cases[-1]['inputs'][eid(items, 'P')]
        entry['pathKind'] = doc['inputs'][eid(items, 'P')]['pathKind']
        if entry['pathKind'] == 'hyperbola':
            entry['branch'] = 1
    return {'format': 'animageo-parity/v1', 'id': name, 'document': doc, 'cases': cases}


@pytest.mark.parametrize('name', [*CASES, *GRAPH_SCENES, 'ggb_invalid_parameters'])
def test_registry_extension_fixture(name):
    path = NATIVE_DIR / 'parity/v1/ggb' / (name + '.json')
    fixture = json.loads(path.read_text(encoding='utf-8'))
    assert same_fixture(fixture, parity.generate_scene(scene(name)))
    assert parity.verify_fixture(fixture) == []


def test_import_only_operations_cannot_be_parsed_as_native_commands():
    from animageo import native
    from animageo.native.commands.lexicon import Lexicon, deferred_op
    from tests.native.test_native_ggb_degenerate import collapsed_polygon_body

    lexicon = Lexicon()
    special = {name for name, op in native.registry().ops.items() if op['since'] == '1.17'}
    assert special
    for name in special:
        assert deferred_op(name) and lexicon.lookup(name) == []
    for body in (collapsed_polygon_body, bisector_body, indexed_pair_body, glider_body, parameter_body, bound_body, lambda: bound_body('angle')):
        doc, _ = imported(body())
        printed = native.print_commands(doc)
        unsupported = [i for i in printed.issues if i.code == 'unprintable_operation']
        assert unsupported and all('GeoGebra' in i.message for i in unsupported)
        assert native.describe(doc, values=True)


def test_parity_verification_compares_visibility_as_well_as_geometry():
    fixture = parity.generate_scene(scene('ggb_live_visibility'))
    state = next(record for record in fixture['cases'][0]['expect'].values() if 'visible' in record)
    state['visible'] = not state['visible']
    assert any('.visible:' in message for message in parity.verify_fixture(fixture))
