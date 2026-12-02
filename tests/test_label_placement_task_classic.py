"""Regression oracle captured from the classic solver in animageo 1.23.0."""
from dataclasses import asdict
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ORACLE = json.loads((ROOT / 'tests' / 'fixtures' / 'label_layout_1_23.json').read_text(encoding='utf-8'))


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

    scene = _scene_input(case, ROOT)
    cfg = ORACLE['configs'][preset]
    installed = compute_label_layout(scene, cfg=cfg)
    classic = json.loads(json.dumps({name: asdict(value) for name, value in installed.items()},
                                   allow_nan=False))
    expected = case['placements'][preset]
    assert classic == expected
    task = json.loads(json.dumps(build_label_task(scene, cfg), allow_nan=False))
    assert solve_label_task(task) == expected
