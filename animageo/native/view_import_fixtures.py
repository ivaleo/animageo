"""Generate the synthetic GeoGebra view and native layout parity fixture."""
from __future__ import annotations

import argparse
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from . import from_ggb, resolve_paint
from .view import view_layout, view_settings, view_style

TARGET = Path(__file__).parent / 'parity' / 'v1' / 'view_import' / 'views.json'
_NAMESPACE = '876394b0-1c8b-43f0-a20f-e07426d31e68'
_COORDS = '<size width="400" height="225"/><coordSystem xZero="200" yZero="112.5" scale="50"/>'
_SHIFTED = '<size width="400" height="225"/><coordSystem xZero="175" yZero="149" scale="50"/>'
_TICKS = '<axis id="0" tickDistance="2"/><axis id="1" tickDistance="2"/>'
_PAPER = '<bgColor r="234" g="216" b="186"/>'
_RECT = [-4, -2.25, 4, 2.25]
_STYLE_UNIT = 50
_MARGIN = 10 / _STYLE_UNIT


def _xml(settings, *, coords=_COORDS, other=''):
    return (f'<geogebra format="5.0"><euclidianView>{coords}{settings}</euclidianView>'
            f'{other}<construction/></geogebra>')


def _ggb(xml):
    content = BytesIO()
    with ZipFile(content, 'w') as archive:
        archive.writestr(ZipInfo('geogebra.xml'), xml)
    return content.getvalue()


def build_fixture():
    standard = ('<evSettings axes="true" grid="true" gridType="0"/>'
                '<grid distX="0.5" distY="0.5"/>' + _TICKS + _PAPER)
    def case(name, settings, style=None, **view):
        return name, _xml(settings, **view), style or {}

    sources = (
        case('axes_and_grid', standard),
        case('style_background', standard, {
            'presets': {'color': {'background': '#8899aa'}},
            'rendering': {'background': '#102030', 'axes_tick_length_px': 8},
        }),
        case('major_only', '<evSettings axes="false" grid="true" gridType="3"/>' + _PAPER),
        case('asymmetric_axes', '<evSettings axes="true" grid="false"/><axis id="1" show="false"/>'),
        case('numbers_off', '<evSettings axes="true" grid="false"/>'
             '<axis id="0" showNumbers="false"/><axis id="1" showNumbers="false"/>'),
        case('shifted_dense_ticks', '<evSettings axes="true" grid="true"/>'
             '<grid distX="0.4" distY="0.4"/>', coords=_SHIFTED),
        case('rgb_with_alpha', '<bgColor r="48" g="96" b="144" alpha="0.2"/>'),
        case('incomplete_rgb', '<bgColor r="48" b="144"/>'),
        case('invalid_rgb', '<bgColor r="-1" g="96" b="144"/>'),
        case('second_window', _PAPER, other='<euclidianView><viewNumber viewNo="2"/>'
             '<bgColor r="16" g="32" b="48"/></euclidianView>'),
        case('blank', '<evSettings axes="false" grid="false"/>'),
    )
    cases = []
    for name, xml, style in sources:
        doc, report = from_ggb(_ggb(xml), id_namespace=_NAMESPACE, name=name + '.ggb',
                               empty_document=True, view_defaults=True)
        settings = view_settings(doc)
        rect = doc['viewDefaults']['bounds']
        layout = None if settings is None else view_layout(settings, rect, margin=_MARGIN)
        tick_px = view_style(style.get('rendering'))['axes_tick_length_px']
        half = tick_px / (2 * _STYLE_UNIT)
        ticks = layout['ticks'] if layout else {'x': [], 'y': []}
        cases.append({
            'name': name, 'geogebraXml': xml, 'style': style, 'rect': rect,
            'viewDefaults': doc['viewDefaults'], 'warnings': report['warnings'],
            'effective': {
                'background': resolve_paint(doc, style)['background'],
                'settings': settings, 'layout': layout, 'tickLengthPx': tick_px,
                'tickSegments': {
                    'x': [[x, -half, x, half] for x in ticks['x']],
                    'y': [[-half, y, half, y] for y in ticks['y']],
                },
            },
        })
    return {'rect': _RECT, 'styleUnit': _STYLE_UNIT, 'numberMargin': _MARGIN, 'cases': cases}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args(argv)
    payload = json.dumps(build_fixture(), ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n'
    if args.check:
        equal = TARGET.is_file() and TARGET.read_text(encoding='utf-8') == payload
        print(f'{TARGET}: {"up to date" if equal else "out of date"}')
        return int(not equal)
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(payload, encoding='utf-8')
    print(TARGET)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
