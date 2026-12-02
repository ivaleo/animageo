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
    'faithful': {'rendering': {'dash_period_px': 14}},
    'styled': {
        'presets': {'color': {'mark_ink': '#562d84'}},
        'import': {'colors': {'#204060': 'presets.color.mark_ink'}},
        'rendering': {'angle_marker_fit': {'enabled': True, 'side_fraction': 0.2}},
        'overlay': {
            'angle_radius': {'enabled': True, 'apply_to_right': True},
            'per_type': {'segment': {'tick_width_px': 1.25}},
            'per_name': {
                'right': {'stroke': '#912878', 'stroke_opacity': 0.45, 'auto_radius': False},
                'L2': {'stroke_dash_pattern_px': []},
                'L4': {'stroke_dash_pattern_px': [8, 4, 2, 4]},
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
            cases.append({'id': case, 'style': style, 'expect': expected})
    return {'format': 'animageo-ggb-style-import-parity/v1', 'document': doc,
            'layout': _EXPORT_LAYOUT, 'objects': objects, 'cases': cases}
