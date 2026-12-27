"""Geometry, ownership and budgets for a PNG anchored by two points."""
import json
import random

import pytest

from animageo import native
from animageo.native import parity
from animageo.native._fixture_compare import same_fixture
from tests.native.conftest import NATIVE_DIR, DocBuilder, num, point_input, ref
from tests.native.png_synth import chunk, encoded, png
from tests.native.test_native_bridge import bridge_values, same_as_evaluate


def image_doc(w=2, h=2, *, copies=1, blob=None):
    b = DocBuilder('ggb_image', bounds=(-2., -2., 2., 2.), registry_version='1.17')
    b.free('A', -1., -1.).free('B', 1., -1.)
    b.doc['appearance'] = {'A': {'visible': False}, 'B': {'visible': False}}
    payload = encoded(png(w, h)) if blob is None else blob
    for i in range(copies):
        key = 'I' if not i else f'I{i}'
        b.op('op_' + key, 'image.by_corners', {'a': ref('A'), 'b': ref('B'),
                                               'widthPx': num(w), 'heightPx': num(h)},
             [('image', key, 'image')])
        b.doc['appearance'][key] = {'png': payload, 'label': {'mode': 'none'}}
    return b.doc


def test_geometry_round_trip_preserves_a_single_payload_and_responds_to_anchors():
    doc = image_doc(8, 3)
    raw = native.dumps(doc)
    assert raw.count(doc['appearance']['I']['png']) == 1
    loaded = native.load(raw)
    assert native.validate(loaded) == []
    assert native.min_registry_version(loaded) == '1.17'
    assert 'image' in native.registry().types
    assert any(i.code == 'needs_newer_registry' for i in native.validate(dict(doc, operationRegistryVersion='1.16')))
    for p in [(1., -1.), (-1., 1.), (-2., 1.), (.125, -.25)]:
        inp = {'B': point_input(*p)}
        state = native.evaluate(loaded, inputs=inp).elements['I']
        assert state['value'] == {'a': [-1., -1.], 'b': list(p), 'widthPx': 8, 'heightPx': 3}
        c, names, _ = bridge_values(doc, inp)
        same_as_evaluate(c, names, doc, inp)
    assert native.evaluate(loaded, inputs={'B': point_input(-1., -1.)}).elements['I']['reason'] == 'zero_length'
    assert native.evaluate(loaded).elements['I']['state'] == 'defined'
    assert any(i.code == 'unprintable_operation' for i in native.print_commands(doc).issues)
    assert native.dump(loaded) == doc


@pytest.mark.parametrize('w,h', [(0, 1), (-1, 1), (1.5, 2), (4097, 1), (4096, 1025), (1, False)])
def test_kernel_rejects_non_integral_or_oversized_pixel_dimensions(w, h):
    from animageo.native.kernel.numeric import tolerances
    from animageo.native.kernel.ops import IMPLEMENTATIONS, OpContext
    from animageo.native.kernel.values import Input
    result = IMPLEMENTATIONS['image.by_corners']({
        'a': Input('point', {'x': 0., 'y': 0.}), 'b': Input('point', {'x': 1., 'y': 1.}),
        'widthPx': w, 'heightPx': h}, OpContext(tolerances(5.)))
    assert result['image'].reason == 'invalid_parameter'


@pytest.mark.parametrize('bad', ['omit', 'remove', 'empty', 'foreign', 'wrong_size', 'metadata', 'link', 'truncated'])
def test_one_png_is_required_on_its_own_image_and_must_match_the_operation(bad):
    doc = image_doc()
    entry = doc['appearance']['I']
    if bad == 'omit':
        del doc['appearance']
    elif bad == 'remove':
        del entry['png']
    elif bad == 'empty':
        entry['png'] = ''
    elif bad == 'foreign':
        doc['appearance']['A']['png'] = encoded()
    elif bad == 'wrong_size':
        doc['operations']['op_I']['args']['heightPx'] = num(3)
    elif bad == 'metadata':
        entry['png'] = encoded(png(before=chunk(b'tEXt')))
    elif bad == 'link':
        entry['png'] = 'data:image/png;base64,' + encoded()
    else:
        entry['png'] = entry['png'][:-4]
    assert any(i.code == 'schema' and i.path.endswith('/png') for i in native.validate(doc))
    with pytest.raises(native.LoadError):
        native.load(doc)


def test_complete_document_budget_counts_even_duplicate_images():
    assert native.validate(image_doc(4096, 1024, copies=2)) == []
    assert any(i.path == '/appearance/I2/png' for i in native.validate(image_doc(4096, 1024, copies=3)))
    rng = random.Random(7)
    data = png(400, 300, rows=b''.join(b'\x00'+rng.randbytes(1600) for _ in range(300)))
    assert 384*1024 < len(data) < 768*1024
    assert native.validate(image_doc(400, 300, blob=encoded(data))) == []
    two = image_doc(400, 300, blob=encoded(data), copies=2)
    assert any(i.path == '/appearance/I1/png' for i in native.validate(two))


def test_deletion_and_redefinition_remove_the_asset_under_the_original_id():
    doc = image_doc()
    changed = native.redefine(doc, 'op_I', {'op': 'segment.by_points', 'args': {'a': ref('A'), 'b': ref('B')}},
                              slot_map={'image': 'segment'})
    assert changed.effects['removed']['png'] == ['I']
    assert 'png' not in changed.document.data['appearance']['I']
    assert native.validate(changed.document) == []
    assert 'I' not in native.delete(doc, ['A']).document.data.get('appearance', {})
    assert doc['appearance']['I']['png'] == encoded()


def test_image_follows_an_undefined_anchor_on_the_timeline_and_recovers():
    doc = image_doc()
    doc['operations']['op_B'].update(op='intersect.line_line', args={'first': ref('l'), 'second': ref('m')})
    del doc['inputs']['B']
    b = DocBuilder()
    b.free('C', 1., 0.).free('D', 0., 1.).free('E', 2., 2.).line('l', 'A', 'C').line('m', 'D', 'E')
    for section in ('inputs', 'operations', 'elements'):
        doc[section].update(b.doc[section])
    assert native.validate(doc) == []
    timeline = {'version': 2, 'keyframes': [
        {'t': 0., 'values': {'E': [1., -1.]}}, {'t': 1., 'values': {'E': [2., 2.]}},
        {'t': 2., 'values': {'E': [1., -1.]}},
    ]}
    states = [native.evaluate(doc, timeline=timeline, t=t).elements['I'] for t in (0., 1., 2.)]
    assert states[1]['reason'] == 'upstream'
    assert states[0]['state'] == 'defined' and states[2] == states[0]


def image_scene():
    return {'format': 'animageo-parity/v1', 'id': 'ggb_image', 'document': image_doc(4, 2), 'cases': [
        {'name': 'saved'}, {'name': 'vertical', 'inputs': {'B': point_input(-1., 1.)}},
        {'name': 'oblique', 'inputs': {'B': point_input(.3, 1.)}},
        {'name': 'zero', 'inputs': {'B': point_input(-1., -1.)}},
        {'name': 'restore', 'inputs': {'B': point_input(1., -1.)}},
    ]}


def test_image_fixture():
    saved = json.loads((NATIVE_DIR / 'parity/v1/ggb/ggb_image.json').read_text(encoding='utf-8'))
    assert same_fixture(saved, parity.generate_scene(image_scene()))
    assert parity.verify_fixture(saved) == []
