"""Synthetic classic-to-native fill and outline paint contract."""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from .style_import_cases import write_style_import_ggb

FILENAME = 'fills.json'
DEFAULT_DIR = Path(__file__).parent / 'parity' / 'v1' / 'style_import'
_ID_NAMESPACE = 'f18e58a8-07a0-4b24-b68a-353f0311b347'
_LAYOUT = {'content': {'source': 'ggb_view'}, 'export': {'size': [440, 320]}}
_STYLES = {
    'faithful': {'rendering': {'fill_order': 'construction'}},
    'mapped': {
        'rendering': {'fill_order': 'construction'},
        'presets': {'color': {'tint': '#e5cc98', 'paper': '#ffffff', 'outline': '#765482'}},
        'import': {'colors': {
            '#204060 0': 'presets.color.tint 0', '#204060 0.1': 'presets.color.paper 0.4',
            '#204060 0.6': 'presets.color.outline 0.3',
        }},
        'overlay': {'per_name': {
            'P1': {'stroke_width_px': 0},
            's10': {'stroke': '#314253', 'stroke_opacity': 0.8},
            'right': {'fill': '#689abc'},
        }},
    },
    'omitted_literal_map': {
        'rendering': {'fill_order': 'construction'},
        'import': {'colors': {'#204060 0.1': '#a7bcd1 0', '#204060 0.6': '#624812'}},
        'overlay': {'per_type': {'arc': {'fill': '#111111'}}},
    },
    'patterns': {
        'rendering': {'fill_order': 'construction', 'polygon_boundary_layer': 'top'},
        'overlay': {'per_type': {'segment': {'z_index': 6}, 'point': {'z_index_label': 42}}, 'per_name': {
            'P0': {'fill_pattern': 'crosshatch', 'hatch_color': 'stroke', 'hatch_opacity': 0.6,
                   'hatch_angle_deg': 23, 'hatch_spacing_px': 3, 'hatch_width_px': 0.5,
                   'z_index_fill': -2, 'z_index': 1},
            'O': {'fill_pattern': 'dots', 'hatch_color': '#a3f'},
            'S': {'fill_pattern': 'hatch', 'hatch_width_px': 1.5, 'hatch_spacing_px': 0},
            'right': {'fill_pattern': 'none'},
            's10': {'visible': False},
            's00': {'z_index': 8},
            'A': {'point_fill': 'hollow', 'z_index_label': -30},
            'B': {'z_index_label': None},
        }},
    },
    'policy': {
        'rendering': {'fill_order': 'construction'},
        'import': {'policy': {'fill': '#592185', 'fill_opacity': 'const:0',
                              'stroke': '#721b36', 'stroke_opacity': 'const:0.3'}},
        'overlay': {'per_name': {'S': {'fill_opacity': 0.6}},
                    'per_type': {'polygon': {'fill': 'stroke'}}},
    },
}


def _classic_paint(scene, elem):
    from ..animageo import _Z_AUTO_BY_TYPE
    from ..constants import Z_FILL, Z_STROKE
    from ..fill_order import fill_layer, make_fill_part
    from ..hatch import hatch_spec
    from ..style.colorspace import as_hex
    from ..style.resolver import etype_of, resolve

    value = lambda k, d=None: resolve(scene, elem, k, d)
    if not value('visible', True):
        return {'drawn': False}
    kind = etype_of(elem)
    z = value('z_index')
    z = _Z_AUTO_BY_TYPE.get(type(elem.data), Z_FILL) if z is None else z
    out = {'drawn': True, 'z': z}
    if kind == 'text':
        return out
    stroke_z = max(Z_STROKE, z + 0.1) if kind == 'polygon' else z + 0.1 if kind == 'angle' else z
    stroke = as_hex(value('stroke', scene.style.strong))
    out['stroke'] = {'color': stroke, 'opacity': value('stroke_opacity', 1),
                     'widthPx': value('stroke_width_px', 1), 'z': stroke_z}
    if kind not in ('point', 'polygon', 'circle', 'conic', 'arc', 'circlesector', 'angle'):
        return out
    background = as_hex(scene.style.background)
    color = as_hex(value('fill', scene.style.strong if kind == 'point' else background))
    bg = color == background
    opacity = 0 if kind == 'angle' and bg else value('fill_opacity', 1)
    fill = out['fill'] = {'color': color if opacity > 0 else None, 'opacity': opacity, 'isBackground': bg}
    if kind == 'point':
        point_fill = 'solid' if value('point_shape') in ('cross', 'plus') else value('point_fill', 'solid')
        out['point'] = {'fill': point_fill}
        return out
    mode = scene._fill_order_mode()
    fill['z'] = fill_layer(scene, elem, z, 0, mode=mode)[0]
    out['fillPresent'] = make_fill_part(scene, elem, id=elem.name, base_z=z, tie=0, mode=mode) is not None
    pattern = value('fill_pattern', 'solid') if kind not in ('conic', 'arc') else 'solid'
    fill['pattern'] = pattern
    fill['hatch'] = None
    if pattern not in ('none', 'solid'):
        spec = hatch_spec(lambda _e, k, d: value(k, d), elem, 1)
        fill['hatch'] = {'pattern': pattern, 'angleDeg': math.degrees(spec['angle']),
                         'spacingPx': spec['spacing_px'], 'widthPx': spec['width_px'],
                         'color': as_hex(spec['color']) if spec['color'] is not None else stroke,
                         'opacity': spec['opacity']}
    return out


def _check(classic, paint, label, tie, expected_differences, prefix=''):
    """Compare every field and distinguish contract omissions from regressions."""
    differences = {}
    for key, expected in classic.items():
        path = prefix + key
        default = {'pattern': 'solid', 'fill': 'solid'}.get(key)
        actual = paint.get(key, default)
        if isinstance(expected, dict):
            differences.update(_check(expected, actual, label, tie, expected_differences, path + '.'))
            continue
        elif type(expected) in (float, int) and type(actual) in (float, int):
            delta = tie if key == 'z' else 0
            equal = math.isclose(expected, actual - delta, rel_tol=0, abs_tol=1e-9)
        else:
            equal = expected == actual
        if not equal:
            if path not in expected_differences:
                raise AssertionError(f'{label}.{path}: {expected!r} != {actual!r}')
            differences[path] = expected_differences[path]
    return differences


def _mapped_differences(patch, angle):
    channels = {
        'stroke': ('stroke.color',), 'stroke_opacity': ('stroke.opacity',),
        'fill': ('fill.color', 'fill.isBackground'),
        'fill_opacity': ('fill.color', 'fill.opacity', 'fillPresent'),
    }
    if angle:
        channels['fill'] += ('fill.opacity', 'fillPresent')
    return {path: d['code'] for d in patch['diagnostics']
            if d['code'] in ('ggb_style_literal_color_omitted', 'ggb_style_projection')
            for path in channels.get(d['key'], ())}


def _hatch_clip():
    from ..hatch import pattern_segments

    # Horizontal lines crossing a concave notch must split into two intervals.
    region = {'polygon': [[-2, -2], [2, -2], [2, 2], [1, 2], [1, 0], [-1, 0], [-1, 2], [-2, 2]]}
    segments = [(-2, -1.5, 2, -1.5), (-2, -0.5, 2, -0.5),
                (-2, 0.5, -1, 0.5), (1, 0.5, 2, 0.5), (-2, 1.5, -1, 1.5), (1, 1.5, 2, 1.5)]
    if pattern_segments(region, 'hatch', 0, 1, 0.5) != segments:
        raise AssertionError('The concave clipping reference does not match the hatch algorithm')
    return {'region': region, 'pattern': 'hatch', 'angleDeg': 0, 'spacingWorld': 1,
            'phaseWorld': 0.5, 'segmentsWorld': [list(segment) for segment in segments]}


def build_fixture(namespace=_ID_NAMESPACE):
    """Build and assert paint parity before writing the cross-language fixture."""
    from .. import AnimaGeoScene, __version__
    from ..fill_order import paint_index
    from . import from_ggb, resolve_paint
    from .convert import compile_ggb_appearance_style, resolve_ggb_appearance
    from .kernel.bridge import build_construction
    from .paint import _Z_ORDER_EPSILON, style_type_of
    from .rendering import apply_paint_order
    from .document import as_document

    with TemporaryDirectory() as tmp:
        path = Path(tmp) / 'fills.ggb'
        write_style_import_ggb(path, fills=True)
        doc, report = from_ggb(path, id_namespace=namespace, style_input=True)
        with ZipFile(path) as archive:
            xml = archive.read('geogebra.xml').decode('utf-8')
        graph, names = build_construction(doc)
        apply_paint_order(graph, names, as_document(doc))
        positions = {e.name: paint_index(graph, e) * _Z_ORDER_EPSILON for e in graph.elements}
        records = {row['ggb_name']: {'id': row['native_ids'][0], 'record': row['ggb_style_input'],
                                  'type': style_type_of(doc, row['native_ids'][0])}
                   for row in report['elements'] if len(row['native_ids']) == 1
                   and row['native_ids'][0] in doc['elements']}
        if len(records) != len(report['elements']):
            raise AssertionError('The fixture must cover every XML element')
        cases = []
        for case, style in _STYLES.items():
            scene = AnimaGeoScene()
            scene.loadGGB(path, style=style, generate_stubs=False, **_LAYOUT)
            cfg = compile_ggb_appearance_style(style)
            projected = deepcopy(doc)
            patches = {}
            for name, row in records.items():
                patch = resolve_ggb_appearance(row['record'], cfg, native_type=row['type'])
                appearance = projected['appearance'].setdefault(row['id'], {})
                appearance.setdefault('overrides', {}).update(patch['overrides'])
                if 'visible' in patch:
                    appearance['visible'] = patch['visible']
                patch.pop('library_version')
                patches[name] = patch
            paint = resolve_paint(projected, style, export_layout=_LAYOUT)
            classic, differences = {}, {}
            for name, row in records.items():
                el_id = row['id']
                elem = scene.geo.element(scene.geo.get_normalized_name(name))
                target = paint['elements'][el_id]
                expected = _classic_paint(scene, elem)
                allowed = _mapped_differences(patches[name], row['type'] == 'angle') \
                    if case in ('omitted_literal_map', 'policy') else {}
                differing = _check(expected, {**target, 'fillPresent': el_id in paint['fillOrder']},
                                   f'{case}/{name}', positions[names.by_id[el_id]], allowed)
                if differing:
                    differences[name] = differing
                classic[name] = expected
            cases.append({'id': case, 'style': style, 'patches': patches, 'classic': classic,
                          'paint': paint, 'differences': differences})
    return {'format': 'animageo-ggb-fill-import-parity/v1', 'library_version': __version__,
            'geogebraXml': xml, 'document': doc, 'objects': records, 'layout': _LAYOUT, 'cases': cases,
            'hatchClip': _hatch_clip()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('-o', '--out', type=Path, default=DEFAULT_DIR)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args(argv)
    target = args.out / FILENAME
    fixture = build_fixture()
    payload = json.dumps(fixture, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n'
    if args.check:
        expected = json.loads(target.read_text(encoding='utf-8')) if target.is_file() else {}
        for value in (expected, fixture):
            value.pop('library_version', None)
        equal = fixture == expected
        print(f'{target}: {"up to date" if equal else "out of date"}')
        return int(not equal)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(payload, encoding='utf-8')
    print(target)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
