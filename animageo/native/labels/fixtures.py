"""Generate label task and placement parity fixtures for browser and JS consumers."""
from __future__ import annotations

from copy import deepcopy
import json
import math
from pathlib import Path

from . import build_document_label_task, build_label_task, solve_label_task
from ..rendering import _import_scene
from .import_fixture import build_import_fixture
from .layout import _as_metrics_input, layout_labels

PARITY_FORMAT = 'animageo-label-parity/v1'
DEFAULT_DIR = Path(__file__).resolve().parents[1] / 'parity' / 'v1' / 'labels'
DEFAULT_CLASSIC_ROOT = Path(__file__).resolve().parents[3]
DOCUMENTS = Path(__file__).with_name('fixture_documents.json')
CLASSIC_FILES = (
    'docs/guide/assets/ggb/sample_triangle.ggb',
    'tests/fixtures/label_anchor_types.ggb',
    'tests/fixtures/label_offset_points.ggb',
    'tests/native/import/synthetic/intersections.ggb',
    'tests/native/import/synthetic/regular_polygon.ggb',
)

RECOMMENDED = {
    'enabled': True, 'repair_iterations': 6, 'soft_falloff_px': 0.0,
    'respect_current_position': True, 'point_bisector': True, 'geom_gap_px': 2.0,
    'directional_placement': False, 'viewport_clamp': True, 'declutter_labels': True,
    'label_gap_px': 2.5, 'w_assoc': 3.0, 'dashed_overlap_factor': 0.3,
    'continuous_placement': True, 'continuous_steps': 72, 'angle_label_max_arm_fraction': 0.45,
    'cluster_consistency': True, 'compact_labels': True, 'compact_gap_px': 1.0,
    'compact_max_push_px': 4.0, 'overlap_tol_px': 2.5, 'angle_marker_obstacle': True,
}

DSL_SCENES = {
    'segment-midpoint': (
        'A = Point(-3, 0)\nB = Point(3, 0)\ns = Segment(A, B)\nM = Midpoint(A, B)',
        {'M': {}, 's': {}}, {},
    ),
    'point-on-line': (
        'A = Point(-3, -1)\nB = Point(3, 1)\nl = Line(A, B)\nM = Point(0, 0)',
        {'M': {}, 'l': {}}, {},
    ),
    'crossing': (
        'A = Point(-2, -2)\nB = Point(2, 2)\nC = Point(-2, 2)\nD = Point(2, -2)\n'
        'l = Line(A, B)\nm = Line(C, D)\nO = Intersect(l, m)',
        {'O': {}}, {},
    ),
    'square': (
        'A = Point(-2, -2)\nB = Point(2, -2)\nC = Point(2, 2)\nD = Point(-2, 2)\n'
        'p = Polygon(A, B, C, D)\ng = Angle(B, A, D)',
        {'A': {'label_hint_px': [-10, -10]}, 'g': {'label_hint_px': [-20, -20]},
         'p': {'fill': '#333333', 'fill_opacity': 0.6}},
        {'w_fill': 1.0},
    ),
    'mirror': (
        'A = Point(-2, 0)\nB = Point(2, 0)\nC = Point(0, -2)\nD = Point(0, 2)\n'
        's = Segment(A, B)\nt = Segment(C, D)',
        {'A': {}, 'B': {}, 'C': {}, 'D': {}}, {'consistent_placement': True},
    ),
    'coincident-leaders': (
        'A = Point(0, 0)\nB = Point(0, 0)\nC = Point(2, 0)',
        {'A': {}, 'B': {}, 'C': {}},
        {'label_overflow': 'leader', 'leader_coincident_px': 1.0},
    ),
}


def _input_scene():
    class InputScene(_import_scene()):
        def addAllGeometry(self, show=False):
            # The task needs the prepared construction, not Manim's mobjects.
            pass

        def updateAllGeometry(self):
            pass

    return InputScene()


def classic_input(path):
    """Prepare a classic GGB view with the metrics measurer."""
    scene = _input_scene()
    scene.loadGGB(str(path), generate_stubs=False)
    return _as_metrics_input(scene)


def dsl_input(name):
    """Prepare the chosen synthetic construction with the metrics measurer."""
    code, styles, _ = DSL_SCENES[name]
    scene = _input_scene()
    scene.putCode(code)
    for elem in scene.geo.elements:
        elem.style['label_visible'] = elem.name in styles
    for name, style in styles.items():
        scene.element(name).style.update(style)
    scene.style.export.update(ptUnit=64.0, ptUnit_ggb=64.0, ptWidth=800, ptHeight=600,
                              ptXZero=400, ptYZero=300)
    return _as_metrics_input(scene, bounds=(-6.25, -4.6875, 6.25, 4.6875))


def _solution_case(name, task, **source):
    if not task['labels']:
        raise ValueError(f'{name}: fixture has no labels')
    return {'name': name, **source, 'task': task, 'expect': solve_label_task(task, checkpoints=True)}


def _fixture(name, cases, **source):
    from ... import __version__

    return {'format': PARITY_FORMAT, 'id': name, 'generatedBy': f'animageo {__version__}',
            **source, 'cases': cases}


def _ggb_placement_fixture(sources):
    """A synthetic document and live views for source coordinates and solver homes."""
    template = next(case for case in sources['cases'] if case['id'] == 'point-on-segment')
    doc = deepcopy(template['document'])
    doc['documentId'] = 'ggb-placement'
    doc['operations']['op_v'] = {
        'id': 'op_v', 'op': 'vector.by_points', 'args': doc['operations']['op_s']['args'],
        'outputs': [{'elementId': 'v', 'slot': 'vector'}],
    }
    doc['elements']['v'] = {
        'id': 'v', 'type': 'vector', 'displayName': 'v',
        'producer': {'operationId': 'op_v', 'slot': 'vector'},
    }
    for key, offset, extra in (
        ('A', [0, 0], {'sourcePointSizePx': 9}),
        ('B', [-2, 3], {'sourcePointSizePx': 3}),
        ('s', [91, 8], {}),
        ('v', [14, -8], {'sourceLineThickness': 12}),
    ):
        doc['appearance'][key] = {'label': {'mode': 'name', 'ggbPlacement': {
            'version': 1, 'offsetPx': offset, 'sourceUnitPxPerWorld': 45.0,
            'sourceFontSizePx': 16, **extra,
        }}}
    rows = []
    styles = sources['styles']
    for variant in template['variants']:
        view = {k: v for k, v in variant.items() if k != 'name'}
        viewed = {**doc, 'viewDefaults': {**doc['viewDefaults'], 'bounds': view['bounds']}}
        options = {
            'inputs': view['inputs'], 'style_config': styles[view['style']],
            'export_layout': view['exportLayout'], 'backend': 'metrics',
        }
        task = build_document_label_task(viewed, **options)
        rows.append(_solution_case(variant['name'], task, view=view,
                                   manualLayout=layout_labels(viewed, place=False, **options),
                                   placedLayout=layout_labels(viewed, place=True, **options)))
    return _fixture('ggb_placement', rows, document=doc, styleConfigs=styles,
                    size=sources['size'], backend='metrics')


def build_fixtures(classic_root=DEFAULT_CLASSIC_ROOT) -> dict:
    """Return canonical fixture contents by filename."""
    sources = json.loads(DOCUMENTS.read_text(encoding='utf-8'))
    styles = sources['styles']
    result = {}
    for case in sources['cases']:
        rows = []
        for view in case['variants']:
            doc = {**case['document'], 'viewDefaults': {
                **case['document'].get('viewDefaults', {}), 'bounds': view['bounds'],
            }}
            task = build_document_label_task(doc, inputs=view['inputs'],
                                             style_config=styles[view['style']],
                                             export_layout=view['exportLayout'], backend='metrics')
            rows.append(_solution_case(view['name'], task, view={k: v for k, v in view.items() if k != 'name'}))
        name = f"document_{case['id'].replace('-', '_')}"
        result[name + '.json'] = _fixture(
            name, rows, document=case['document'], styleConfigs=styles, size=sources['size'], backend='metrics',
        )
    result['ggb_placement.json'] = _ggb_placement_fixture(sources)
    result['ggb_import.json'] = build_import_fixture()

    rows = []
    for path in CLASSIC_FILES:
        source_path = Path(classic_root) / path
        if not source_path.is_file():
            raise FileNotFoundError(f'{source_path}: supply the source checkout with --classic-root')
        task = build_label_task(classic_input(source_path), RECOMMENDED)
        rows.append(_solution_case(source_path.stem, task, sourceGgb=path))
    result['classic.json'] = _fixture('classic', rows)

    rows = []
    for name, (_, _, options) in DSL_SCENES.items():
        inp = dsl_input(name)
        for preset, cfg in (('default', {}), ('recommended', RECOMMENDED)):
            task = build_label_task(inp, {**cfg, **options})
            rows.append(_solution_case(f'{name}-{preset}', task))
    result['ties.json'] = _fixture('ties', rows)

    return result


def _dump(data):
    return json.dumps(data, ensure_ascii=False, indent=1, allow_nan=False) + '\n'


def write_fixtures(directory=DEFAULT_DIR, *, classic_root=DEFAULT_CLASSIC_ROOT) -> list:
    """Write all parity fixtures and return their paths."""
    fixtures = build_fixtures(classic_root)
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, fixture in sorted(fixtures.items()):
        path = directory / name
        path.write_text(_dump(fixture), encoding='utf-8')
        paths.append(path)
    return paths


# Only coordinates computed by the layout differ across libm implementations.
# A None component stands for a label ID. Lists preserve order and length.
_CHECKPOINT_LABELS = ('cases', 'expect', 'checkpoints', 'labels')
_PLACEMENTS = ('cases', 'expect', 'placements')
_CLASSIC = ('classic',)
_COORDINATES = {
    ('cases', 'task', 'obstacles'): {'segments', 'arcPoints', 'pointMarkers', 'angleWedges'},
    ('cases', 'task', 'labels'): {'anchor'},
    (*_CHECKPOINT_LABELS, None): {'center', 'currentCenter', 'bisectorDirection'},
    (*_CHECKPOINT_LABELS, None, 'leader'): {'attach'},
    (*_PLACEMENTS, None): {'offset_ggb'},
    (*_PLACEMENTS, None, 'leader'): {'attach'},
    (*_CLASSIC, None): {'offset_ggb'},
}


def _same_layout(expected, actual, path=()):
    if isinstance(expected, dict) and isinstance(actual, dict):
        # Preserve canonical key order in the packaged files. The independent
        # oracle compares placement mappings, whose insertion order is free.
        if path[:1] == _CLASSIC:
            if expected.keys() != actual.keys():
                return False
        elif list(expected) != list(actual):
            return False
        named = path in (_CHECKPOINT_LABELS, _PLACEMENTS, _CLASSIC)
        return all(_same_layout(value, actual[key], (*path, None if named else key))
                   for key, value in expected.items())
    if type(expected) is not type(actual):
        return False
    if isinstance(expected, list):
        return len(expected) == len(actual) and all(
            _same_layout(a, b, path) for a, b in zip(expected, actual))
    if isinstance(expected, float):
        if not math.isfinite(expected) or not math.isfinite(actual):
            return False
        if path and path[-1] in _COORDINATES.get(path[:-1], ()):
            return abs(expected - actual) <= 1e-12
    return expected == actual


def same_classic_placements(expected, actual):
    """Compare classic results with absolute roundoff only in the offset pairs."""
    return _same_layout(expected, actual, _CLASSIC)


def check_fixtures(directory=DEFAULT_DIR, *, classic_root=DEFAULT_CLASSIC_ROOT) -> list:
    """Compare canonical contents without writing, ignoring the generator version."""
    directory = Path(directory)
    built = build_fixtures(classic_root)
    problems = []
    for name, fixture in sorted(built.items()):
        path = directory / name
        if not path.is_file():
            problems.append(f'{path}: missing')
            continue
        text = path.read_text(encoding='utf-8')
        try:
            saved = json.loads(text)
            old_version = saved['generatedBy']
            if not isinstance(old_version, str):
                raise ValueError('invalid generator')
            canonical = _dump(saved)
        except (ValueError, KeyError, TypeError):
            problems.append(f'{path}: invalid fixture')
            continue
        # Round-trip generated tuples and NumPy scalars through the same
        # JSON representation as the packaged fixture. Never rewrite it.
        actual = json.loads(_dump({**fixture, 'generatedBy': old_version}))
        if text != canonical or not _same_layout(saved, actual):
            problems.append(f'{path}: out of date')
    for path in sorted(directory.glob('*.json')):
        if path.name not in built:
            problems.append(f'{path}: not built here')
    return problems
