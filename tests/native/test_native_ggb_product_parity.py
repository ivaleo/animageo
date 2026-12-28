"""Cross-kernel cases for the two sheets of the distance-product locus."""
import json
import math

import pytest

from animageo.native import parity
from animageo.native._fixture_compare import same_fixture
from tests.native.conftest import NATIVE_DIR, num, path_input, point_input, ref
from tests.native.test_native_ggb_locus_grid import locus_doc
from tests.native.test_native_ggb_product import product_doc
from tests.native.test_native_ggb_product_kernel import QUAD


def _add_glider(doc, name, component, t):
    oid = 'op_' + name
    doc['operations'][oid] = {
        'id': oid, 'op': 'point.on_ggb_product', 'args': {'path': ref('L'), 'component': num(component)},
        'outputs': [{'elementId': name, 'slot': 'point'}],
    }
    doc['elements'][name] = dict(doc['elements']['Q'], id=name, displayName=name,
                                 producer={'operationId': oid, 'slot': 'point'})
    doc['inputs'][name] = path_input(t)


def scene(name):
    if name == 'ggb_product_other_locus':
        doc = locus_doc()
        _add_glider(doc, 'other', 0., 1.)
        cases = [{'name': 'ordinary-locus'}]
    else:
        doc = product_doc(bounds=(-1., -1., 1., 1.))
        _add_glider(doc, 'oval', 1., 0.)
        _add_glider(doc, 'invalid', .5, 1.)
        cases = [
            {'name': 'saved'},
            {'name': 'pole', 'inputs': {'Q': path_input(math.tau)}},
            {'name': 'wrap', 'inputs': {'Q': path_input(-.025), 'oval': path_input(7.)}},
            {'name': 'noncyclic', 'inputs': {'D': point_input(0., -4.)}},
            {'name': 'coincident', 'inputs': {'D': point_input(*QUAD[0])}},
            {'name': 'equal-diagonals', 'inputs': {'D': point_input(-3., -4.)}},
            {'name': 'longer-bd', 'inputs': {n: point_input(*p) for n, p in zip('ABCD', QUAD[1:]+QUAD[:1])}},
            {'name': 'clip-oval', 'inputs': {n: point_input(x-14.5, y) for n, (x, y) in zip('ABCD', QUAD)}},
            {'name': 'out-of-view', 'inputs': {n: point_input(x+500., y) for n, (x, y) in zip('ABCD', QUAD)}},
            {'name': 'near-pole-overflow', 'inputs': {
                **{n: point_input(x*1e300, y*1e300) for n, (x, y) in zip('ABCD', QUAD)},
                'Q': path_input(2e-10),
                # At t=0 scaling magnifies cancellation in the oval's y coordinate (exactly zero).
                'oval': path_input(1.),
            }},
            {'name': 'restore'},
        ]
    doc['documentId'] = name
    return {'format': 'animageo-parity/v1', 'id': name, 'document': doc, 'cases': cases}


@pytest.mark.parametrize('name', ['ggb_product', 'ggb_product_other_locus'])
def test_product_fixture(name):
    path = NATIVE_DIR / 'parity/v1/ggb' / (name + '.json')
    saved = json.loads(path.read_text(encoding='utf-8'))
    assert same_fixture(saved, parity.generate_scene(scene(name)))
    assert parity.verify_fixture(saved) == []
