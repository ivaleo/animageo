"""Finite data and actionable diagnostics at both label task boundaries."""
import json

import pytest

from animageo.native import labels
from animageo.native.labels.fixtures import dsl_input


@pytest.mark.parametrize('bad', [float('nan'), float('inf'), -float('inf')])
def test_build_rejects_a_nonfinite_measured_label(bad):
    scene = dsl_input('segment-midpoint')
    scene.measure_label = lambda text, size: (bad, 0.2)
    with pytest.raises(ValueError, match=r"labels\['s'\]\.size\[0\]"):
        labels.build_label_task(scene)


def test_build_names_the_source_of_a_nonfinite_obstacle():
    scene = dsl_input('segment-midpoint')
    scene.geo.element('A').data.coords[0] = float('nan')
    with pytest.raises(ValueError, match=r"obstacles\.arcPoints\[0\].*'A'"):
        labels.build_label_task(scene)


@pytest.mark.parametrize('field, bad', [('ptUnit_ggb', float('inf')), ('ptUnit_style', 0)])
def test_build_validates_view_scales_before_measuring(field, bad):
    scene = dsl_input('segment-midpoint')
    scene.style.export[field] = bad
    with pytest.raises(ValueError, match=r'style\.ptUnit(?!\w)|style\.ptUnit_ggb'):
        labels.build_label_task(scene)


def test_build_rejects_a_nonfinite_camera_bound_even_if_clipping_hides_it():
    scene = dsl_input('segment-midpoint')
    scene.bounds = (-float('inf'), -4.0, 6.0, 4.0)
    with pytest.raises(ValueError, match=r'bounds\[0\]'):
        labels.build_label_task(scene)


@pytest.mark.parametrize('bad', [float('nan'), float('inf'), 'nan', object()])
def test_build_rejects_invalid_numeric_config(bad):
    with pytest.raises(ValueError, match=r'config\.w_fill'):
        labels.build_label_task(dsl_input('segment-midpoint'), {'w_fill': bad})


@pytest.mark.parametrize(('target', 'field'), [
    (('labels', 0, 'anchor', 1), r"labels\['s'\]\.anchor\[1\]"),
    (('labels', 0, 'size', 1), r"labels\['s'\]\.size\[1\]"),
    (('obstacles', 'segments', 0, 1, 0), r'obstacles\.segments\[0\]\[1\]\[0\]'),
    (('style', 'outputPtUnit'), r'style\.outputPtUnit'),
    (('config', 'w_assoc'), r'config\.w_assoc'),
    (('style', 'angleRadius', 'exp'), r'style\.angleRadius\.exp'),
])
def test_solve_rejects_nonfinite_task_fields_before_search(target, field):
    task = labels.build_label_task(dsl_input('segment-midpoint'))
    node = task
    for part in target[:-1]:
        node = node[part]
    node[target[-1]] = float('nan')
    with pytest.raises(ValueError, match=field):
        labels.solve_label_task(task)


def test_build_preserves_uncapped_angle_as_strict_json_null():
    scene = dsl_input('square')
    capped = labels.build_label_task(scene, {'angle_label_max_arm_fraction': float('inf')})
    default = labels.build_label_task(scene, {'angle_label_max_arm_fraction': None})
    assert json.loads(json.dumps(capped, allow_nan=False)) == default
    assert labels.solve_label_task(capped) == labels.solve_label_task(default)


@pytest.mark.parametrize('export', [None, {'content': {'source': 'rendered_bounds', 'world_per_style_px': 0.06}}])
def test_document_build_measurement_error_names_the_document_id(monkeypatch, export):
    from animageo.native.labels import layout
    from tests.native.conftest import DocBuilder

    doc = DocBuilder('invalid-box', registry_version='1.3', bounds=(-6, -4, 6, 4))
    doc.free('P-1', 0, 0)
    monkeypatch.setattr(layout, 'measure_metrics', lambda text, size: (float('nan'), 0.2))
    with pytest.raises(ValueError, match=r"labels\['P-1'\]\.size\[0\]"):
        labels.build_document_label_task(doc.doc, export_layout=export)


def test_build_rejects_an_invalid_arc_angle_before_sampling():
    from animageo.geo.lib_elements import Arc

    scene = dsl_input('segment-midpoint')
    point = scene.geo.element('A')
    point.data = Arc([0.0, 0.0], 1.0, [0.0, float('nan')])
    with pytest.raises(ValueError, match=r"obstacles.*'A'.*angles\[1\]"):
        labels.build_label_task(scene)


def test_document_build_rejects_nonfinite_export_layout_before_framing():
    from tests.native.conftest import DocBuilder

    doc = DocBuilder('invalid-view', registry_version='1.3', bounds=(-6, -4, 6, 4))
    doc.free('P', 0, 0)
    with pytest.raises(ValueError, match=r'export_layout\.export\.size\[0\]'):
        labels.build_document_label_task(doc.doc, export_layout={'export': {'size': [float('inf'), 600]}})


def test_build_represents_unbounded_marker_radius_with_null():
    from types import SimpleNamespace

    scene = dsl_input('square')
    scene.style.style_config = SimpleNamespace(overlay=SimpleNamespace(
        angle_radius={'enabled': True, 'max_arm_fraction': float('inf')},
    ))
    task = json.loads(json.dumps(labels.build_label_task(scene), allow_nan=False))
    assert task['style']['angleRadius']['max_arm_fraction'] is None
    assert labels.solve_label_task(task)['g']['angle_params']['arc_r_px'] > 0
