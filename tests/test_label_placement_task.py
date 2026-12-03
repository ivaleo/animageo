"""Public label-task boundary and the classic placement compatibility contract."""
import json

import pytest

from animageo.label_placement import LayoutInput, compute_label_layout, apply_label_layout
from animageo.native import labels
from animageo.native.labels.layout import measure_metrics


def roundtrip(value):
    return json.loads(json.dumps(value, allow_nan=False))


def test_task_is_detached_and_has_no_angle_center():
    from animageo.animageo import AnimaGeoScene

    scene = AnimaGeoScene()
    scene.putCode("A = Point(0, 0)\nB = Point(3, 0)\nC = Point(0, 2)\ng = Angle(B, A, C)")
    scene.element('g').style['label_visible'] = True
    inp = LayoutInput.from_scene(scene, measure_label=measure_metrics)
    expected = compute_label_layout(inp)
    task = labels.build_label_task(inp)
    assert task['format'] == 'animageo-label-task/v1'
    angle = next(entry for entry in task['labels'] if entry['id'] == 'g')
    assert angle['anchor'] == [0.0, 0.0]
    assert angle['angle']['side1'][:2] == [3.0, 0.0]
    assert not {'center', 'fixedCenter', 'preferredDir', 'candidates'} & angle.keys()
    assert not {'center', 'fixedCenter'} & angle['angle'].keys()
    apply_label_layout(inp, expected, rerender=False)
    assert roundtrip(task) == task
    answer = labels.solve_label_task(roundtrip(task))
    assert answer == expected
    assert roundtrip(answer) == answer
    assert answer['g']['kind'] == 'dynamic_angle'


def test_checkpoints_record_actual_pass_order():
    from animageo.animageo import AnimaGeoScene

    scene = AnimaGeoScene()
    scene.putCode('A = Point(0, 0)')
    scene.element('A').style.update(label_visible=True, label_hint_px=[-20, 0])
    inp = LayoutInput.from_scene(scene, measure_label=measure_metrics)
    task = labels.build_label_task(inp)
    out = labels.solve_label_task(roundtrip(task), checkpoints=True)
    assert [cp['pass'] for cp in out['checkpoints']] == [
        'hints', 'greedy', 'repair', 'consistency', 'cluster_consistency',
        'declutter', 'recompact', 'clearance_guard', 'leader', 'viewport_clamp',
    ]
    assert out['checkpoints'][0]['labels']['A']['currentCenter'][0] < 0
    assert out['checkpoints'][1]['labels']['A']['center'][0] < 0
    assert out['placements'] == labels.solve_label_task(task)
    assert roundtrip(out) == out


def test_native_task_uses_document_ids_and_input_positions():
    from animageo import native
    from tests.native.conftest import DocBuilder

    doc = DocBuilder('task', registry_version='1.3', bounds=(-6, -4, 6, 4))
    doc.free('A-1', 0, 0).free('B', 1, 0)
    doc.doc['appearance'] = {'B': {'label': {'mode': 'name', 'offsetWorld': [0.0, 0.0]}}}
    inputs = {'A-1': {'kind': 'point', 'value': [1.25, -0.5]}}
    style = {'overlay': {'label_placement': {'canonicalize_anchor': True}}}
    task = labels.build_document_label_task(doc.doc, inputs=inputs, style_config=style)
    assert [item['id'] for item in task['labels']] == ['A-1']
    assert task['labels'][0]['anchor'] == [1.25, -0.5]
    assert task['config']['canonicalize_anchor'] is True
    placed = labels.solve_label_task(roundtrip(task))['A-1']
    entry = native.layout_labels(doc.doc, inputs=inputs, style_config=style, place=True)['A-1']
    assert placed['label_anchor'] == entry['anchor'] == 'MC'
    assert [v / task['style']['ptUnit_ggb'] for v in placed['offset_ggb']] == pytest.approx(entry['offsetWorld'])


def test_native_task_uses_display_name_instead_of_bridge_name():
    from animageo import native
    from tests.native.conftest import DocBuilder

    doc = DocBuilder('sort', registry_version='1.3', bounds=(-6, -4, 6, 4))
    doc.free('A-1', 0, 0).free('A0', 0, 0)
    doc.doc['appearance'] = {eid: {'label': {'mode': 'caption', 'text': '$P$'}}
                             for eid in doc.doc['elements']}
    task = labels.build_document_label_task(doc.doc)
    answer = labels.solve_label_task(roundtrip(task), checkpoints=True)
    # Unlike a bridge name, the display name keeps the hyphen.
    assert answer['checkpoints'][1]['order'] == ['A-1', 'A0']
    laid_out = native.layout_labels(doc.doc, place=True)
    for name, placement in answer['placements'].items():
        assert placement['label_anchor'] == laid_out[name]['anchor']
        offset = [v / task['style']['ptUnit_ggb'] for v in placement['offset_ggb']]
        assert offset == pytest.approx(laid_out[name]['offsetWorld'], abs=1e-9)


@pytest.mark.parametrize('backend', ['metrics', 'tex'])
def test_native_rendered_bounds_can_keep_the_pre_crop_task(backend, tmp_path, monkeypatch):
    from animageo import native
    from tests.native.conftest import DocBuilder

    if backend == 'tex':
        pytest.importorskip('manim')
        monkeypatch.chdir(tmp_path)
    doc = DocBuilder('crop', registry_version='1.3', bounds=(-6, -4, 6, 4))
    doc.free('A', -5.7, -3.7).free('B', 5.7, 3.7)
    style = {'overlay': {'label_placement': {'viewport_clamp': True}}}
    export = {'content': {'source': 'rendered_bounds', 'world_per_style_px': 0.06},
              'export': {'size': [800, 1200]}}
    options = dict(style_config=style, export_layout=export, backend=backend)
    task = labels.build_document_label_task(doc.doc, **options)
    assert task['style']['ptUnit'] == pytest.approx(1 / 0.06)
    result = labels.solve_label_task(roundtrip(task))
    laid_out = native.layout_labels(doc.doc, place=True, **options)
    for name, placement in result.items():
        assert placement['label_anchor'] == laid_out[name]['anchor']
        off = [v / task['style']['ptUnit_ggb'] for v in placement['offset_ggb']]
        assert off == pytest.approx(laid_out[name]['offsetWorld'], abs=1e-9)


def test_dsl_ties_round_trip_with_and_without_preset():
    from animageo.native.labels.fixtures import DSL_SCENES, RECOMMENDED, dsl_input

    for name in DSL_SCENES:
        scene = dsl_input(name)
        for cfg in (None, RECOMMENDED):
            task = labels.build_label_task(scene, cfg)
            assert task['labels'], name
            assert labels.solve_label_task(roundtrip(task)) == compute_label_layout(scene, cfg=cfg), name


def test_tracked_ggb_labels_round_trip():
    from pathlib import Path
    import shutil
    import subprocess

    from animageo.native.labels.fixtures import RECOMMENDED, classic_input

    root = Path(__file__).resolve().parents[1]
    git = shutil.which('git')
    if git is None:
        pytest.skip('Git is required to enumerate the tracked GeoGebra fixtures')
    result = subprocess.run([git, 'ls-files', '-z', '*.ggb'], cwd=root, capture_output=True)
    if result.returncode:
        pytest.skip('requires tracked GeoGebra fixtures in a source checkout')
    files = [Path(p) for p in result.stdout.decode().split('\0') if p]
    # These are refusal/unsupported-input fixtures for other import paths.
    # Their classic import fails before there is a scene on which to place labels.
    unreadable = {
        'ggb_conic_elements_inline': SyntaxError,
        'ggb_vector_rotate': TypeError,
        'ggb_function_refused': TypeError,
        'dtd': TypeError,
        'not_a_ggb': FileNotFoundError,
        'ggb_tangency_helpers': TypeError,
        'ggb_tangency_inline_points': TypeError,
    }
    labelled = 0
    for path in files:
        try:
            scene = classic_input(root / path)
        except (SyntaxError, TypeError, FileNotFoundError) as error:
            if not isinstance(error, unreadable.get(path.stem, ())):
                raise
            continue
        has_labels = False
        for cfg in (None, RECOMMENDED):
            task = labels.build_label_task(scene, cfg)
            answer = labels.solve_label_task(roundtrip(task))
            assert answer == compute_label_layout(scene, cfg=cfg), path
            has_labels = has_labels or bool(answer)
        labelled += has_labels
    assert labelled >= 90


def test_packaged_fixtures_are_current():
    from animageo.native.labels.fixtures import DEFAULT_CLASSIC_ROOT, DEFAULT_DIR, check_fixtures

    if not (DEFAULT_CLASSIC_ROOT / 'tests' / 'fixtures' / 'label_anchor_types.ggb').is_file():
        pytest.skip('requires the source checkout to rebuild the classic fixtures')
    assert check_fixtures() == []
    files = sorted(DEFAULT_DIR.glob('document_*.json'))
    assert len(files) == 5
    for path in files:
        fixture = json.loads(path.read_text(encoding='utf-8'))
        assert {case['name'] for case in fixture['cases']} == {'50', '100', '200', 'moved', 'style'}
