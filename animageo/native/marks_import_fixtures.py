"""Synthetic GeoGebra import parity for dashes and owner-painted marks."""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from .style_import_cases import write_style_import_ggb

FILENAME = 'marks.json'
_EXPORT_LAYOUT = {'content': {'source': 'ggb_view', 'world_per_style_px': 1 / 46},
                  'export': {'size': [440, 320]}}
_STYLES = {
    'faithful': {'rendering': {'dash_period_px': 13}},
    'styled': {
        'presets': {'color': {'mark_ink': '#562d84'}},
        'import': {'colors': {'#204060': 'presets.color.mark_ink'}},
        'rendering': {'angle_marker_fit': {'enabled': True, 'side_fraction': 0.2}},
        'overlay': {
            'angle_radius': {'enabled': True, 'apply_to_right': True},
            'per_type': {'segment': {'tick_width_px': 1.25}, 'circlesector': {'stroke_linecap': 'round'}},
            'per_name': {
                'right': {'stroke': '#912878', 'stroke_opacity': 0.45, 'auto_radius': False},
                'L2': {'stroke_dash_pattern_px': []},
                'L4': {'stroke_dash_pattern_px': [8, 4, 2, 4]},
                'markedRay': {'stroke_dash_pattern_px': [3, 5, 1, 5]},
                'markedAngle3': {'arc_style': 'dashed', 'stroke_dash_pattern_px': [3, 2]},
                'markedSegment3': {'arrow_head': 'both', 'stroke_opacity': 0},
            },
        },
    },
}


def _paths(scene, name):
    """Actual renderer paths, without view-dependent layers or label glyphs."""
    from ..dash import get_dash

    unit = scene.style.export['ptUnit_style']
    mob = scene.mobject(name)
    if mob is None:
        return []
    paths = []
    for path in mob.get_family():
        if not len(path.points) or getattr(path, '_animageo_is_label', False):
            continue
        dash = get_dash(path)
        opacity = float(path.get_stroke_opacity())
        width = float(path.get_stroke_width()) * unit / 100
        alpha = float(path.get_fill_opacity())
        paths.append({
            'stroke': None if not (width and opacity) else [path.get_stroke_color().to_hex(), width, opacity],
            'cap': path.cap_style if width and opacity else None,
            'fill': None if not alpha else [path.get_fill_color().to_hex(), alpha],
            'dash': None if dash is None else [x * unit for x in (*dash.lengths, dash.offset)],
            'points': path.points[:, :2].tolist(),
        })
    return paths


def _check_path_parity(reference, actual, label):
    from .style_import_fixtures import equal_paint

    if len(reference) != len(actual):
        raise AssertionError(f'{label}: classic has {len(reference)} paths, native has {len(actual)}')
    for index, (old, new) in enumerate(zip(reference, actual)):
        for field in old:
            if not equal_paint(old[field], new[field]):
                raise AssertionError(f'{label}: different {field} on path {index}')


def _manual_mark(doc, objects, style):
    """A native edit applied after the faithful patch, with independent ink."""
    from ..animageo import AnimaGeoScene
    from . import resolve_paint
    from .document import min_registry_version

    doc = deepcopy(doc)
    names = ('markedSegment1', 'markedSegment2')
    ids = [objects[name]['id'] for name in names]
    mark, op = 'manual_mark', 'op_manual_mark'
    patch = {
        'operations': {op: {'id': op, 'op': 'mark.equal_segments',
                            'args': {'segments': {'kind': 'list',
                                                  'items': [{'kind': 'ref', 'elementId': eid} for eid in ids]}},
                            'outputs': [{'slot': 'mark', 'elementId': mark}]}},
        'elements': {mark: {'id': mark, 'type': 'mark', 'displayName': mark,
                            'producer': {'operationId': op, 'slot': 'mark'}}},
        'appearance': {mark: {'overrides': {'stroke': '#9743a2'}}},
    }
    for key, entries in patch.items():
        doc[key].update(entries)
    doc['operationRegistryVersion'] = patch['operationRegistryVersion'] = min_registry_version(doc)
    report = resolve_paint(doc, style, export_layout=_EXPORT_LAYOUT)['elements']
    candidate = AnimaGeoScene()
    candidate.loadDocument(doc, style=style, **_EXPORT_LAYOUT)
    expected = {}
    for name, eid in zip(names, ids):
        elem = report[eid]
        mob = candidate.mobject(candidate.native_names.by_id[eid])
        ticks = [part for part in mob.submobjects if getattr(part, '_animageo_part', None) == 'ticks']
        if not ticks or any(part.get_stroke_color().to_hex().lower() != elem['decoration']['color'] for part in ticks):
            raise AssertionError(f'{name}: inaccurate manual mark color')
        expected[name] = {key: elem[key] for key in ('stroke', 'ticks', 'decoration')}
    return {'styleCase': 'faithful', 'documentPatch': patch, 'expect': expected}


def build_fixture(namespace):
    """Return records, direct overrides, and classic-backed output at one layout."""
    from ..animageo import AnimaGeoScene
    from . import from_ggb, resolve_paint
    from .convert import compile_ggb_appearance_style, resolve_ggb_appearance
    from .paint import style_type_of

    with TemporaryDirectory() as tmp:
        path = Path(tmp) / 'marks.ggb'
        write_style_import_ggb(path, marks=True)
        doc, report = from_ggb(path, id_namespace=namespace, style_input=True)
        objects = {}
        for row in report['elements']:
            name = row['ggb_name']
            if not name.startswith(('L', 'marked', 'P', 's')) and name not in ('corner', 'right', 'S'):
                continue
            eid, = row['native_ids']
            objects[name] = {'id': eid, 'type': style_type_of(doc, eid), 'record': row['ggb_style_input'],
                             'directOverrides': row['ggb_style']}
        cases = []
        manual_mark = None
        for case, style in _STYLES.items():
            classic = AnimaGeoScene()
            classic.loadGGB(path, style=style, generate_stubs=False, **_EXPORT_LAYOUT)
            projected = deepcopy(doc)
            compiled = compile_ggb_appearance_style(style)
            expected = {}
            for name, entry in objects.items():
                patch = resolve_ggb_appearance(entry['record'], compiled, native_type=entry['type'])
                projected['appearance'].setdefault(entry['id'], {}).setdefault('overrides', {}).update(
                    patch['overrides'])
                expected[name] = {k: v for k, v in patch.items() if k != 'library_version'}
            paint = resolve_paint(projected, style, export_layout=_EXPORT_LAYOUT)['elements']
            candidate = AnimaGeoScene()
            candidate.loadDocument(projected, style=style, **_EXPORT_LAYOUT)
            for name, entry in objects.items():
                eid = entry['id']
                want = _paths(classic, entry['record']['name'])
                got = _paths(candidate, candidate.native_names.by_id[eid])
                _check_path_parity(want, got, f'{case}/{name}')
                expected[name]['paint'] = {k: v for k, v in paint[eid].items()
                                           if k in ('angle', 'arrow', 'fill', 'parallel', 'stroke', 'ticks')}
                if name == 'markedRay':
                    pattern = next(path['dash'] for path in want if path['dash'] is not None)
                    offset = round(float(pattern[-1]), 9)
                    drawn = paint[eid]['stroke']['dash']['drawn']
                    if drawn['offsetPx'] != offset:
                        raise AssertionError(f'{case}/{name}: paint differs from the rendered ray phase')
                    expected[name]['renderedDash'] = {'patternPx': [round(float(v), 9) for v in pattern[:-1]],
                                                      'offsetPx': offset}
            cases.append({'id': case, 'style': style, 'expect': expected})
            if case == 'faithful':
                manual_mark = _manual_mark(projected, objects, style)
    return {'format': 'animageo-ggb-mark-import-parity/v1', 'document': doc,
            'layout': _EXPORT_LAYOUT, 'objects': objects, 'cases': cases, 'manualMark': manual_mark}
