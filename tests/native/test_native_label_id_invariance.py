"""Automatic placements follow the labelled objects, not their transport IDs."""
import json
import random

import pytest

from animageo import native
from animageo.native.labels import build_document_label_task, solve_label_task
from tests.native.conftest import DocBuilder


CROWD = {'distance_px': 3, 'w_label': 100, 'w_geom': 0}
FULL = dict(CROWD, repair_iterations=2, consistent_placement=True, cluster_consistency=True,
            declutter_labels=True, compact_labels=True, label_overflow='leader',
            leader_coincident_px=1, viewport_clamp=True, angle_marker_obstacle=True, w_fill=1)


def _points():
    return DocBuilder('tie', bounds=(-4, -3, 4, 3)).free('A', 0, 0).free('B', 0, 0).doc


def _rename(doc, ids, operations=None):
    """Replace all element references in these synthetic graphs, not their names."""
    operations = operations or {}

    def walk(node):
        if isinstance(node, dict):
            return {k: (ids[v] if k == 'elementId' else
                        operations.get(v, v) if k == 'operationId' else walk(v))
                    for k, v in node.items()}
        if isinstance(node, list):
            return [walk(value) for value in node]
        return node

    out = walk(doc)
    for field in ('elements', 'inputs', 'appearance'):
        if field in out:
            out[field] = {ids[eid]: value for eid, value in reversed(list(out[field].items()))}
    for eid, el in out['elements'].items():
        el['id'] = eid
    out['operations'] = {operations.get(oid, oid): {**op, 'id': operations.get(oid, oid)}
                         for oid, op in reversed(list(out['operations'].items()))}
    return out


def _style(config):
    overlay = {'label_placement': config}
    if config is FULL:
        overlay['per_type'] = {'point': {'label_hint_px': [3, 8]}}
    return {'overlay': overlay}


def _boxes(doc, config=CROWD, **kwargs):
    return {eid: (row['box'], row['leader']) for eid, row in
            native.layout_labels(doc, place=True, style_config=_style(config), **kwargs).items()}


def _trace(doc, config=CROWD, **kwargs):
    task = build_document_label_task(doc, style_config=_style(config), **kwargs)
    return task, solve_label_task(json.loads(json.dumps(task)), checkpoints=True)


def _assert_same_scene(base, renamed, ids, config=CROWD, **kwargs):
    before = _boxes(base, config, **kwargs)
    after = _boxes(renamed, config, **kwargs)
    assert {ids[eid]: row for eid, row in before.items()} == after
    task, trace = _trace(base, config, **kwargs)
    other, renamed_trace = _trace(renamed, config, **kwargs)
    assert [{**row, 'id': ids[row['id']]} for row in task['labels']] == other['labels']
    assert task['obstacles'] == other['obstacles']
    assert task['figureGeometry'] == other['figureGeometry']
    for original, new in zip(trace['checkpoints'], renamed_trace['checkpoints'], strict=True):
        assert [ids[eid] for eid in original['order']] == new['order']
        assert {ids[eid]: row for eid, row in original['labels'].items()} == new['labels']
    for eid, row in trace['placements'].items():
        assert {**row, 'name': ids[eid]} == renamed_trace['placements'][ids[eid]]


@pytest.mark.parametrize('export', [None, {'content': {'source': 'rendered_bounds'}},
                                    {'content': {'source': 'rendered_bounds',
                                                 'world_per_style_px': 0.06}}])
def test_web_coincident_points(export):
    doc = _points()
    ids = {'A': 'a', 'B': 'z'}
    swapped = {'a': 'z', 'z': 'a'}
    _assert_same_scene(_rename(doc, ids), _rename(_rename(doc, ids), swapped), swapped,
                       export_layout=export)


def _mixed():
    b = DocBuilder('mixed', registry_version='1.3', bounds=(-4, -3, 4, 3))
    b.free('P', -3.94, 2.92).free('Q', -3.94, 2.92).free('R', -3.94, 2)
    b.free('S', 0, 0).free('T', 1, 0).free('U', 0, 1)
    b.segment('line1', 'S', 'T').segment('line2', 'S', 'U')
    b.angle('corner', 'T', 'S', 'U').circle('circle1', 'S', 'T').circle('circle2', 'S', 'U')
    b.polygon('face', 'S', 'T', 'U')
    b.doc['appearance'] = {name: {'label': {'mode': 'name'}} for name in
                           ('line1', 'line2', 'corner', 'circle1', 'circle2')}
    b.doc['appearance']['face'] = {'overrides': {'fill_opacity': 0.8, 'fill': '#445566'}}
    return b.doc


@pytest.mark.parametrize('builder', [_points, _mixed])
def test_random_bijective_renames(builder):
    doc = builder()
    if builder is _mixed:
        task, _ = _trace(doc, FULL)
        assert any(row['hintPx'] is not None for row in task['labels'])
        assert all(task['figureGeometry'].values())
    rng = random.Random(73)
    for _ in range(5):
        ids = {eid: f'obj-{rng.getrandbits(64):016x}' for eid in doc['elements']}
        operations = {oid: f'op-{rng.getrandbits(64):016x}' for oid in doc['operations']}
        _assert_same_scene(doc, _rename(doc, ids, operations), ids, FULL)


def test_sort_key_uses_unicode_code_points_and_paint_rank():
    doc = _points()
    a, b = doc['elements'].values()
    a['displayName'], b['displayName'] = '\U00010000', '\ue000'
    a['paintOrder'], b['paintOrder'] = 0, 1
    task, trace = _trace(doc)
    assert [row['id'] for row in task['labels']] == ['B', 'A']
    assert trace['checkpoints'][1]['order'] == ['B', 'A']
    assert all(isinstance(row['sortKey'], str) for row in task['labels'])
    a['displayName'] = b['displayName'] = 'P'
    a['paintOrder'], b['paintOrder'] = 20, 2
    assert _trace(doc)[1]['checkpoints'][1]['order'] == ['B', 'A']
    del b['paintOrder']
    assert _trace(doc)[1]['checkpoints'][1]['order'] == ['A', 'B']


def test_identical_rows_keep_construction_order_and_the_same_boxes():
    doc = _points()
    doc['elements']['A']['displayName'] = doc['elements']['B']['displayName'] = 'P'
    doc['inputs']['B']['value'][0] = -0.0
    task, _ = _trace(doc, FULL)
    assert task['labels'][0]['sortKey'] == task['labels'][1]['sortKey']
    assert _boxes(doc)['A'] != _boxes(doc)['B']
    ids = {'A': 'B', 'B': 'A'}
    _assert_same_scene(doc, _rename(doc, ids), ids, FULL)
    renamed_ops = {'op_A': 'op_B', 'op_B': 'op_A'}
    assert sorted(_boxes(doc, FULL).values()) == sorted(
        _boxes(_rename(doc, ids, renamed_ops), FULL).values())


@pytest.mark.parametrize(('field', 'values'), [
    ('label_color', ('#123456', '#812345')),
    ('label_halo_px', (1, 2)),
    ('z_index_label', (20, 50)),
])
def test_label_payload_keeps_different_paint_distinguishable(field, values):
    doc = _points()
    doc['elements']['A']['displayName'] = doc['elements']['B']['displayName'] = 'P'
    doc['appearance'] = {eid: {'overrides': {field: value}}
                         for eid, value in zip(('A', 'B'), values, strict=True)}
    ids = {'A': 'B', 'B': 'A'}
    operations = {'op_A': 'op_B', 'op_B': 'op_A'}
    _assert_same_scene(doc, _rename(doc, ids, operations), ids)


def test_missing_name_does_not_leak_the_bridge_id_into_text():
    # A line has no scalar label value and falls back to its name.
    builder = DocBuilder('unnamed')
    builder.free('A', 0, 0).free('B', 1, 0).line('C', 'A', 'B')
    doc = builder.doc
    doc['elements']['C']['displayName'] = ''
    doc['appearance'] = {'C': {'label': {'mode': 'value'}}}
    ids = {'A': 'light', 'B': 'shade', 'C': 'renamed'}
    renamed = _rename(doc, ids)
    _assert_same_scene(doc, renamed, ids)
    for frame, eid in [(doc, 'C'), (renamed, ids['C'])]:
        task, _ = _trace(frame)
        row = next(row for row in task['labels'] if row['id'] == eid)
        assert row['text'] == native.layout_labels(frame)[eid]['text'] == '$$'
        assert native.resolve_paint(frame)['elements'][eid]['label']['text'] == '$$'


@pytest.mark.parametrize('field', ['label_color', 'label_halo_color'])
def test_resolved_color_key_is_canonical(field):
    doc = _points()
    variants = ([1, 0, 0], [1.0, 0.0, 0.0], [255, 0, 0], '#F00', '#fF0000')
    keys = set()
    for color in variants:
        doc['appearance'] = {'A': {'overrides': {field: color}}}
        options = {'style_config': _style(FULL)}
        task = build_document_label_task(doc, **options)
        keys.add(next(row for row in task['labels'] if row['id'] == 'A')['sortKey'])
        paint = native.resolve_paint(doc, **options)['elements']['A']['label']
        assert (paint['color'] if field == 'label_color' else paint['halo']['color']) == '#ff0000'
    assert len(keys) == 1


def test_native_task_collection_does_not_scan_construction_per_label(monkeypatch, tmp_path):
    from animageo.geo.construction import Construction
    from animageo.native.labels import build_label_task
    from animageo.native.labels.fixtures import _input_scene
    from animageo.native.labels.layout import _as_metrics_input

    monkeypatch.chdir(tmp_path)
    scene = _input_scene()
    scene.loadDocument(_points())

    def forbid_linear_lookup(self, name):
        pytest.fail(f'linear point lookup while collecting a task: {name}')

    monkeypatch.setattr(Construction, 'element', forbid_linear_lookup)
    assert len(build_label_task(_as_metrics_input(scene))['labels']) == 2


def test_native_tracker_and_keyframe_snapshots_follow_renamed_objects(monkeypatch, tmp_path):
    from animageo import label_placement
    from animageo.keyframes import KeyframeSequence
    from animageo.native.labels.fixtures import _input_scene
    from animageo.native.labels.layout import measure_metrics

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(label_placement, '_measure_label_bbox', measure_metrics)
    cfg = dict(CROWD, enabled=True, canonicalize_anchor=True, solver_every_n_frames=1)

    def motion(doc, a, b):
        scene = _input_scene()
        scene.loadDocument(doc, style=_style(CROWD))
        a, b = [scene.native_names.by_id[eid] for eid in (a, b)]
        seq = KeyframeSequence.from_json({'version': 2, 'keyframes': [
            {'t': 0, 'values': {a: [0, 0], b: [0, 0]}},
            {'t': 1, 'values': {a: [0.02, 0], b: [0, 0]}},
        ]}, scene.geo)
        snapshots = scene._compute_keyframe_label_layouts(seq, cfg)
        scene.autoPlaceLabels(dynamic=True)
        scene.geo.element(a).data.coords[0] = 0.02
        scene.geo.rebuild()
        scene._apply_dynamic_labels()
        return (
            [[(tuple(frame[n].offset_ggb), frame[n].label_anchor) for n in (a, b)]
             for frame in snapshots],
            [(tuple(scene._label_tracker['prev_offset'][n]), scene._label_tracker['prev_anchor'][n])
             for n in (a, b)],
        )

    doc = _points()
    ids = {'A': 'B', 'B': 'A'}
    assert motion(doc, 'A', 'B') == motion(_rename(doc, ids), 'B', 'A')
