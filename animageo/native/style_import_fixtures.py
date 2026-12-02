"""Generate and verify the classic-to-native GeoGebra paint import matrix."""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree.ElementTree import fromstring
from zipfile import ZipFile

from . import fill_import_fixtures, marks_import_fixtures
from .style_import_cases import LAYOUTS, STYLES, write_style_import_ggb


DEFAULT_DIR = Path(__file__).parent / 'parity' / 'v1' / 'style_import'
FILENAME = 'matrix.json'
_ID_NAMESPACE = 'f18e58a8-07a0-4b24-b68a-353f0311b347'
_PALETTE = {
    'presets': {'color': {'aux': '#1b2c3d', 'main': '#102030', 'accent': '#b76dac'}},
    'import': {'colors': {'#204060': 'presets.color.aux 0.4'},
               'policy': {'label_color': 'presets.color.accent', 'stroke': 'color.main'}},
}
_STROKE_FILL = {
    'defaults': {kind: {'stroke': '#2a231b'} for kind in ('polygon', 'circlesector')},
    'overlay': {'per_type': {kind: {'fill': 'stroke', 'fill_opacity': 0.25}
                             for kind in ('polygon', 'circlesector')}},
}
_PRESET_POLICY = {
    'presets': {'font_size': {'main': 13.5}, 'color': {'note_ink': '#596a7b'}},
    'import': {'policy': {'font_size_px': 'presets.font_size.main',
                          'label_color': 'presets.color.note_ink'}},
}
_SCALAR_CHANNELS = (
    ('stroke', 'color', 'stroke'), ('stroke', 'opacity', 'stroke_opacity'),
    ('stroke', 'widthPx', 'stroke_width_px'),
    ('fill', 'color', 'fill'), ('fill', 'opacity', 'fill_opacity'),
    ('point', 'shape', 'point_shape'), ('point', 'sizePx', 'size_px'),
    ('point', 'fill', 'point_fill'),
    ('label', 'fontSizePx', 'font_size_px'), ('label', 'color', 'label_color'),
)


def paint_channels(scene, elem, paint):
    """Return comparable classic/native values for the paint this shape reads."""
    from ..dash import element_dash_px
    from ..style.colorspace import as_hex
    from ..style.resolver import etype_of, resolve

    colors = scene.style_config.presets.get('color', {})
    strong = colors.get('strong', '#000000')
    bg = colors.get('background', '#ffffff')
    kind = etype_of(elem)
    defaults = {
        'stroke': strong, 'fill': strong if kind == 'point' else bg, 'label_color': strong,
        'stroke_opacity': 1, 'fill_opacity': 1, 'stroke_width_px': 1, 'font_size_px': 14,
        'point_shape': 'circle', 'point_fill': 'solid', 'size_px': 6,
    }
    left, right = {}, {}
    for part, field, key in _SCALAR_CHANNELS:
        if part not in paint:
            continue
        old = resolve(scene, elem, key, defaults[key])
        new = paint[part].get(field)
        if field == 'color':
            old = as_hex(old) or old
        if key == 'size_px':
            new = paint[part].get('givenSizePx', new)
        if key == 'point_fill':
            shape = resolve(scene, elem, 'point_shape', 'circle')
            old = 'solid' if shape in ('cross', 'plus') else old
            new = new or 'solid'
        if part == 'fill':
            color = resolve(scene, elem, 'fill', defaults['fill'])
            opacity = resolve(scene, elem, 'fill_opacity', 1)
            if kind == 'angle' and as_hex(color) == as_hex(bg):
                opacity = 0
            old = opacity if field == 'opacity' else None if opacity == 0 else old
        left[key], right[key] = old, new
    stroke = paint.get('stroke', {})
    if 'dash' in stroke:
        old = element_dash_px(scene, elem)
        dash = stroke['dash']
        new = None if dash is None else dash.get('patternPx') or [dash['onPx'], dash['offPx']]
        left['dash_px'], right['dash_px'] = list(old) if old is not None else None, new
    return left, right


def equal_paint(classic, native):
    """Use a tolerance only for numbers rounded by the native paint contract."""
    if type(classic) in (float, int) and type(native) in (float, int):
        return math.isclose(classic, native, rel_tol=0, abs_tol=1e-9)
    if isinstance(classic, list) and isinstance(native, list):
        return len(classic) == len(native) and all(equal_paint(a, b) for a, b in zip(classic, native))
    return classic == native


def _check_case(scene, elem, patch, paint, bare_paint, *, allow_missing=False):
    from ..style.resolver import resolve, trace

    classic, target = paint_channels(scene, elem, paint)
    _, bare = paint_channels(scene, elem, bare_paint)
    explain = {}
    for d in patch['diagnostics']:
        if d['code'] in ('ggb_style_projection', 'ggb_style_value_invalid', 'ggb_style_literal_color_omitted'):
            key = d['key']
            key = 'dash_px' if key.startswith('stroke_dash_') else key
            explain[key] = d['code']
            if key == 'fill_opacity':
                explain['fill'] = d['code']  # paint hides the color of a transparent fill
            if key == 'fill' and paint['style'] == 'angle':
                explain['fill_opacity'] = d['code']  # background suppresses the angle's fill
    for key, value in classic.items():
        if equal_paint(value, target[key]):
            continue
        if allow_missing:
            explain[key] = 'ggb_style_input_missing'
        elif key not in explain:
            raise AssertionError(f'{elem.name}.{key}: {value!r} != {target[key]!r}; {patch!r}')
    sources = patch['sources']
    for key, source in sources.items():
        trace_source, _ = trace(scene, elem, key)
        if trace_source in ('overlay.per_type', 'defaults', 'missing') and source != 'style':
            raise AssertionError(f'{elem.name}.{key}: expected style, got {source}')
        if trace_source == 'overlay.per_name' and source != 'per_name':
            raise AssertionError(f'{elem.name}.{key}: expected per_name, got {source}')
        if trace_source == 'ggb_style' and source not in ('ggb', 'table', 'policy', 'style'):
            raise AssertionError(f'{elem.name}.{key}: expected an import-layer winner, got {source}')
    if allow_missing and patch['overrides']:
        raise AssertionError(f'{elem.name}: absent raw input must not produce an override')
    for key in patch['overrides']:
        if sources[key] == 'style':
            raise AssertionError(f'{elem.name}.{key}: a style winner was unnecessarily pinned')
    return {'classic': classic, 'paint': target, 'unpatchedPaint': bare,
            'classicResolved': {k: resolve(scene, elem, k) for k in sources},
            'classicLayers': {k: trace(scene, elem, k)[0] for k in sources},
            'differences': {k: reason for k, reason in explain.items() if k in classic
                            and not equal_paint(classic[k], target[k])}}


def build_fixture():
    """Compare classic resolution to post-projection native paint and record both."""
    from ..animageo import AnimaGeoScene
    from ..geo.construction import Construction
    from ..parsers import ggb_parser
    from ..style.resolver import etype_of
    from . import from_ggb, resolve_paint
    from .convert import build_ggb_style_input, compile_ggb_appearance_style, resolve_ggb_appearance
    from .convert.ggb import scan
    from .paint import style_type_of

    styles = {**STYLES, 'palette': _PALETTE, 'stroke_fill': _STROKE_FILL, 'preset_policy': _PRESET_POLICY}
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / 'matrix.ggb'
        write_style_import_ggb(path)
        doc, report = from_ggb(path, id_namespace=_ID_NAMESPACE)
        with ZipFile(path) as archive:
            scanned = scan(fromstring(archive.read('geogebra.xml')))
        infos = {item['label']: item for item in scanned['elements']}
        bindings = {item['ggb_name']: item['native_ids'][0] for item in report['elements']
                    if len(item['native_ids']) == 1 and item['native_ids'][0] in doc['elements']}
        if bindings.keys() != infos.keys():
            raise AssertionError('The fixture must cover every XML element')
        cases, objects = [], {}
        for case, style in styles.items():
            scene = AnimaGeoScene()
            scene.geo = Construction()
            ggb_parser.load(scene.geo, scene.style.export, path)
            scene.geo.rebuild(full=True)
            compiled = compile_ggb_appearance_style(style)
            projected = deepcopy(doc)
            patches = {}
            for name, eid in bindings.items():
                elem = scene.geo.element(scene.geo.get_normalized_name(name))
                native_type = style_type_of(doc, eid)
                record = build_ggb_style_input(
                    infos[name], raw=elem.ggb_raw, classic_style_type=etype_of(elem),
                    font_size_px=scanned['font_size_px'],
                )
                objects.setdefault(name, {'id': eid, 'type': native_type, 'record': record})
                if case == 'no_raw':
                    elem.ggb_raw = {}
                    record = None
                patch = resolve_ggb_appearance(record, compiled, native_type=native_type)
                patches[name] = patch
                if patch['overrides']:
                    projected['appearance'].setdefault(eid, {})['overrides'] = patch['overrides']

            # Read the same classic layer used for source-view paint, without
            # asking Manim/TeX to draw anything. The separate SVG golden tests
            # the full classic layout pipeline, including crop and re-apply.
            scene.applyStyle(style=style, content=LAYOUTS['source'][0], export=LAYOUTS['source'][1])
            expected = {}
            for name, (content, export) in LAYOUTS.items():
                layout = {'content': content, 'export': export}
                bare = resolve_paint(doc, style, export_layout=layout)['elements']
                paint = resolve_paint(projected, style, export_layout=layout)['elements']
                for label, eid in bindings.items():
                    elem = scene.geo.element(scene.geo.get_normalized_name(label))
                    check = _check_case(scene, elem, patches[label], paint[eid], bare[eid],
                                        allow_missing=case == 'no_raw')
                    previous = expected.setdefault(label, check)
                    if previous != check:
                        raise AssertionError(f'{case}/{label}: style-pixel paint changed with layout {name}')
            cases.append({'id': case, 'style': style, 'records': case != 'no_raw',
                          'expect': {label: {**{k: v for k, v in patches[label].items() if k != 'library_version'},
                                            **expected[label]} for label in bindings}})
    return {'format': 'animageo-ggb-style-import-parity/v1', 'document': doc,
            'library_version': next(iter(patches.values()))['library_version'],
            'layouts': {name: {'content': content, 'export': export}
                        for name, (content, export) in LAYOUTS.items()},
            'objects': objects, 'cases': cases}


def check_fixtures(directory=DEFAULT_DIR):
    """Return mismatches without updating the shipped fixture."""
    problems = []
    for filename, actual in _fixtures():
        target = Path(directory) / filename
        expected = json.loads(target.read_text(encoding='utf-8')) if target.is_file() else {}
        # The producer version is informational, not a paint change.
        for fixture in (expected, actual):
            fixture.pop('library_version', None)
        if expected != actual:
            problems.append(f'{target}: out of date')
    return problems


def _fixtures():
    yield FILENAME, build_fixture()
    yield fill_import_fixtures.FILENAME, fill_import_fixtures.build_fixture(_ID_NAMESPACE)
    yield marks_import_fixtures.FILENAME, marks_import_fixtures.build_fixture(_ID_NAMESPACE)


def write_fixtures(directory=DEFAULT_DIR):
    """Regenerate the shipped matrix."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    for filename, fixture in _fixtures():
        payload = json.dumps(fixture, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n'
        (directory / filename).write_text(payload, encoding='utf-8')
    return directory / FILENAME


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('-o', '--out', type=Path, default=DEFAULT_DIR)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args(argv)
    if args.check:
        problems = check_fixtures(args.out)
        for problem in problems:
            print(problem)
        if not problems:
            print(f'{args.out}: style import fixtures up to date')
        return bool(problems)
    print(write_fixtures(args.out).parent)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
