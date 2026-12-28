"""Regression oracle captured from the classic solver in animageo 1.23.0."""
from copy import deepcopy
from dataclasses import asdict
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ORACLE = json.loads((ROOT / 'tests' / 'fixtures' / 'label_layout_1_23.json').read_text(encoding='utf-8'))


def test_label_fixture_check_accepts_only_roundoff_in_the_classic_offsets(tmp_path, monkeypatch):
    from animageo.native.labels import fixtures

    triangle = next(case for case in ORACLE['cases'] if case['name'] == 'triangle')
    saved = {'generatedBy': 'animageo old',
             'cases': [{'expect': {'placements': triangle['placements']['default']}}]}
    path = tmp_path / 'triangle.json'
    original = fixtures._dump(saved)
    path.write_text(original, encoding='utf-8')
    generated = deepcopy(saved)
    generated['generatedBy'] = 'animageo new'
    # The x offset of D differs across libm implementations.
    offset = generated['cases'][0]['expect']['placements']['D']['offset_ggb']
    offset[0] = -9.192388155425114
    monkeypatch.setattr(fixtures, 'build_fixtures', lambda root: {path.name: generated})
    assert fixtures.check_fixtures(tmp_path) == []
    assert path.read_text(encoding='utf-8') == original
    offset[0] += 1e-8
    assert fixtures.check_fixtures(tmp_path) == [f'{path}: out of date']
    offset[0] = -9.192388155425114
    path.write_text(fixtures._dump(dict(reversed(saved.items()))), encoding='utf-8')
    assert fixtures.check_fixtures(tmp_path) == [f'{path}: out of date']
    path.write_text(json.dumps(saved), encoding='utf-8')
    assert fixtures.check_fixtures(tmp_path) == [f'{path}: out of date']


@pytest.mark.parametrize('old, new', [
    (-9.192388155425125, -9.192388155425114),
    (-11.904255868169976, -11.904255868169978),
    (0., 1e-12),
])
def test_roundoff_in_label_coordinates_is_portable(old, new):
    from animageo.native.labels.fixtures import same_classic_placements

    assert same_classic_placements({'D': {'offset_ggb': [old]}}, {'D': {'offset_ggb': [new]}})


@pytest.mark.parametrize('old, new', [
    (-9.192388155425125, -9.192388155435125), (1e6, 1e6 + 1e-8),
    (1, 2), (1, 1.), (1, True), (False, 0), ('TR', 'TL'), (None, False),
    ([1., 2.], [2., 1.]), ([1.], [1., 2.]), ({'a': 0.}, {'b': 0.}),
    (float('inf'), float('inf')), (float('nan'), float('nan')),
])
def test_label_check_rejects_structural_changes_and_real_drift(old, new):
    from animageo.native.labels.fixtures import same_classic_placements

    assert not same_classic_placements({'D': {'offset_ggb': [old]}}, {'D': {'offset_ggb': [new]}})


@pytest.mark.parametrize('field', ['score', 'w_label', 'directionIndex', 'version', 'unknown'])
def test_other_numbers_remain_exact(field):
    from animageo.native.labels.fixtures import same_classic_placements

    assert not same_classic_placements({'D': {field: 1.}}, {'D': {field: 1. + 1e-14}})


@pytest.mark.parametrize('path, portable', [
    ('task/obstacles/segments', True), ('task/obstacles/arcPoints', True),
    ('task/obstacles/pointMarkers', True), ('task/obstacles/angleWedges', True),
    ('task/labels/#/anchor', True), ('expect/placements/A/leader/attach', True),
    ('expect/checkpoints/#/labels/A/center', True), ('expect/checkpoints/#/labels/A/currentCenter', True),
    ('expect/checkpoints/#/labels/A/bisectorDirection', True), ('expect/checkpoints/#/labels/A/leader/attach', True),
    ('expect/placements/A/leader/anchor', False), ('expect/placements/A/score', False),
    ('task/style/center', False), ('task/obstacles/score', False), ('task/labels/#/weight', False),
])
def test_only_derived_coordinates_allow_roundoff(path, portable):
    from animageo.native.labels.fixtures import _same_layout

    def case(value):
        node = [value]
        for field in reversed(path.split('/')):
            node = [node] if field == '#' else {field: node}
        return {'cases': [node]}

    assert _same_layout(case(1.), case(1. + 1e-14)) is portable
    assert not _same_layout(case(1.), case(1. + 1e-9))


def _scene_input(case, root):
    pytest.importorskip('manim')
    from manim import tempconfig

    from animageo.animageo import AnimaGeoScene
    from animageo.label_placement import LayoutInput
    from animageo.native.labels.layout import measure_metrics

    class InputScene(AnimaGeoScene):
        def addAllGeometry(self, show=False):
            pass

        def updateAllGeometry(self):
            pass

    with tempconfig({'pixel_width': 1920, 'pixel_height': 1080,
                     'frame_width': 8.0 * (1920 / 1080), 'frame_height': 8.0}):
        scene = InputScene()
        if 'ggb' in case:
            scene.loadGGB(str(root / case['ggb']), generate_stubs=False)
            return LayoutInput.from_scene(scene, measure_label=measure_metrics)
        scene.putCode(case['dsl'])
        for elem in scene.geo.elements:
            elem.style['label_visible'] = elem.name in case['labels']
        scene.style.export.update(ptUnit=64.0, ptUnit_ggb=64.0, ptWidth=800, ptHeight=600,
                                  ptXZero=400, ptYZero=300)
        return LayoutInput(scene.geo, scene.style, scene.style_config,
                           (-6.25, -4.6875, 6.25, 4.6875), measure_metrics)


@pytest.mark.parametrize('case', ORACLE['cases'], ids=lambda case: case['name'])
@pytest.mark.parametrize('preset', ['default', 'recommended'])
def test_layout_matches_the_independent_classic_oracle(case, preset):
    from animageo.label_placement import compute_label_layout
    from animageo.native.labels import build_label_task, solve_label_task
    from animageo.native.labels.fixtures import same_classic_placements

    scene = _scene_input(case, ROOT)
    cfg = ORACLE['configs'][preset]
    installed = compute_label_layout(scene, cfg=cfg)
    classic = json.loads(json.dumps({name: asdict(value) for name, value in installed.items()},
                                   allow_nan=False))
    expected = case['placements'][preset]
    assert same_classic_placements(expected, classic)
    task = json.loads(json.dumps(build_label_task(scene, cfg), allow_nan=False))
    assert same_classic_placements(expected, solve_label_task(task))
