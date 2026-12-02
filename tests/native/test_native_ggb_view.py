"""GeoGebra source views are not construction elements."""
import hashlib
import json
from xml.etree import ElementTree
from zipfile import ZipFile, ZipInfo

import numpy as np
import pytest

from animageo import native
from animageo.native.convert.report import report_problems


NS = '3185d72a-dcd0-46a1-88d4-0b13fc960649'
BASELINE = '6545b2ac7bec25b6076036a32f02263c862273435f80b9f5e2b0b78a441ae868'
COORDS = '<size width="400" height="300"/><coordSystem xZero="200" yZero="150" scale="50"/>'
WIDE_COORDS = '<size width="400" height="225"/><coordSystem xZero="200" yZero="112.5" scale="50"/>'
PAPER = '<bgColor r="48" g="96" b="144"/>'
AXES = '<axis id="0" tickDistance="2"/><axis id="1" tickDistance="2"/>'
SETTINGS = '<evSettings axes="true" grid="true" gridType="0"/><grid distX="0.5" distY="0.5"/>' + AXES + PAPER
POINTS = '''
<element type="point" label="A"><coords x="1" y="1" z="1"/><show object="true" label="false"/></element>
<element type="point" label="O"><coords x="0" y="0" z="1"/><show object="true" label="false"/></element>
<element type="point" label="B"><coords x="0" y="1" z="1"/><show object="false" label="false"/></element>
'''
BODY = '''
<command name="Circle"><input a0="O" a1="B"/><output a0="c"/></command>
<element type="conic" label="c"><matrix A0="1" A1="1" A2="-1" A3="0" A4="0" A5="0"/>
<show object="true" label="false"/></element>
<command name="Angle"><input a0="A" a1="O" a2="B"/><output a0="alpha"/></command>
<element type="angle" label="alpha"><value val="0.7853981633974483"/><arcSize val="24"/>
<decoration type="4"/><show object="true" label="false"/></element>
'''


def source_file(tmp_path, settings=SETTINGS, *, extra='', body=BODY, coords=COORDS):
    path = tmp_path / 'view.ggb'
    xml = (f'<geogebra format="5.0"><euclidianView>{coords}{settings}</euclidianView>{extra}'
           f'<construction>{POINTS}{body}</construction></geogebra>')
    with ZipFile(path, 'w') as archive:
        archive.writestr(ZipInfo('geogebra.xml'), xml)
    return path


def test_default_wire_unchanged(tmp_path):
    path = source_file(tmp_path)
    doc, report = native.from_ggb(path, id_namespace=NS)
    report.pop('library')
    assert set(doc['viewDefaults']) == {'bounds'}
    data = json.dumps([doc, report], ensure_ascii=False, indent=2).encode()
    assert hashlib.sha256(data).hexdigest() == BASELINE


def test_import_view_without_changing_the_graph(tmp_path):
    path = source_file(tmp_path)
    legacy, legacy_report = native.from_ggb(path, id_namespace=NS)
    doc, report = native.from_ggb(path, id_namespace=NS, view_defaults=True)
    view = doc.pop('viewDefaults')
    assert view == {'bounds': [-4, -3, 4, 3], 'sourceBackground': '#306090',
                    'axes': {'show': True, 'numbers': True, 'step': 2, 'labels': {'x': '', 'y': ''}},
                    'grid': {'kind': 'major', 'step': 0.5}}
    assert doc == {k: v for k, v in legacy.items() if k != 'viewDefaults'}
    assert report['elements'] == legacy_report['elements']
    assert report['document_hash'] != legacy_report['document_hash']
    assert not report_problems(report, {**doc, 'viewDefaults': view})


def test_warn_about_unsupported_view_separately_from_graph(tmp_path):
    settings = '''
    <evSettings axes="true" grid="true" gridType="2" gridIsBold="true"/>
    <axis id="0" show="true" showNumbers="true" label="u" positiveAxis="true"/>
    <axis id="1" show="false" showNumbers="false"/>
    <lineStyle axes="9" grid="15"/><gridColor r="1" g="2" b="3"/>
    <grid distX="2" distY="3" distTheta="1"/><bgColor r="-1" g="0" b="0"/>'''
    path = source_file(
        tmp_path, settings, extra='<euclidianView><viewNumber viewNo="2"/></euclidianView><euclidianView3D/>',
        body='<command name="Unsupported"><input a0="A"/><output a0="missing"/></command>'
             '<element type="image" label="overlay"><show object="true" label="false"/></element>',
    )
    doc, report = native.from_ggb(path, id_namespace=NS, view_defaults=True)
    assert doc['viewDefaults']['axes']['show'] is False
    assert doc['viewDefaults']['grid'] == {'kind': 'major', 'step': 2}
    assert 'sourceBackground' not in doc['viewDefaults']
    view_warnings = [w for w in report['warnings'] if w['code'].startswith('view_')]
    assert all('ggb_name' not in w for w in view_warnings)
    details = ' '.join(w['detail'] for w in view_warnings)
    for reason in ('visibility', 'axis titles', 'positive', 'polar', 'different steps', 'gridColor',
                   'gridIsBold', 'lineStyle', 'background', '3D', 'additional 2D'):
        assert reason in details
    assert any(w['ggb_name'] == 'missing' and w['code'] == 'command_output_dropped'
               for w in report['warnings'] if 'ggb_name' in w)
    hidden = next(e for e in report['elements'] if e['ggb_name'] == 'B')
    assert hidden['hidden'] and hidden['category'] == 'editable'
    assert not any(w.get('ggb_name') == 'B' for w in report['warnings'])
    lost = next(e for e in report['elements'] if e['ggb_name'] == 'overlay')
    assert lost['category'] == 'unsupported' and lost['reason'] == 'image' and not lost['native_ids']


def test_steps_and_numbers_are_shared(tmp_path):
    settings = ('<evSettings axes="true" grid="true" gridType="3"/><grid distX="0" distY="1"/>'
                '<axis id="0" showNumbers="false" tickDistance="2"/>'
                '<axis id="1" tickDistance="3"/>')
    doc, report = native.from_ggb(source_file(tmp_path, settings), id_namespace=NS, view_defaults=True)
    view = doc['viewDefaults']
    assert view['grid'] == {'kind': 'major', 'step': 1}
    assert view['axes'] == {'show': True, 'numbers': False, 'step': 2, 'labels': {'x': '', 'y': ''}}
    messages = ' '.join(w['detail'] for w in report['warnings'] if w['code'].startswith('view_'))
    assert all(text in messages for text in ('Invalid distX', 'minor lines', 'different steps', 'Per-axis numbers'))


@pytest.mark.parametrize('bad', ['#abc', '#ABCDEF', '#abcdef\n', 'red', None, 123])
def test_validate_background(tmp_path, bad):
    doc, _ = native.from_ggb(source_file(tmp_path), id_namespace=NS)
    doc['viewDefaults']['sourceBackground'] = bad
    assert any(i.path == '/viewDefaults/sourceBackground' for i in native.validate(doc))
    jsonschema = pytest.importorskip('jsonschema')
    from pathlib import Path
    schema = json.loads((Path(native.__file__).parent / 'schema/construction.v1.schema.json').read_text())
    assert not jsonschema.Draft202012Validator(schema).is_valid(doc)


LAYOUT = {'content': {'source': 'ggb_view'}, 'export': {'size': [400, 225]},
          'reference': {'size': [400, 225]}}


def _line_parts(scene):
    from manim import Line

    group = scene.mobject('_coordinate_background')
    if group is None:
        return []
    return sorted(tuple(np.round(np.r_[m.get_start()[:2], m.get_end()[:2]], 9))
                  for m in group if isinstance(m, Line))


@pytest.mark.parametrize('style,background', [
    ({}, '#306090'),
    ({'presets': {'color': {'background': '#95a1bf'}}}, '#95a1bf'),
    ({'presets': {'color': {'background': '#95a1bf'}},
      'rendering': {'background': '#124356'}}, '#124356'),
    ({'presets': {'color': {'background': ''}},
      'rendering': {'background': 'color.background'}}, '#306090'),
])
def test_view_and_background_match_in_paint_and_svg(tmp_path, style, background):
    pytest.importorskip('manim')
    from animageo.animageo import AnimaGeoScene
    from animageo.style.colorspace import as_hex

    # Match the classic camera aspect so its construction rectangle and the
    # native export canvas coincide before the SVG clip.
    path = source_file(tmp_path, coords=WIDE_COORDS)
    doc, report = native.from_ggb(path, id_namespace=NS, view_defaults=True)
    ids = {e['ggb_name']: e['native_ids'][0] for e in report['elements'] if e['native_ids']}
    assert {'A', 'c', 'alpha'} <= ids.keys()
    assert any(w.get('ggb_name') == 'alpha' and w['code'] == 'decoration_dropped'
               for w in report['warnings'])
    doc['appearance'][ids['A']].setdefault('overrides', {}).update(point_fill='hollow')
    style = {**style, 'rendering': {**style.get('rendering', {}), 'axes_tick_length_px': 8}}
    paint = native.resolve_paint(doc, style, export_layout=LAYOUT)
    assert paint['background'] == paint['elements'][ids['A']]['point']['innerColor'] == background
    assert paint['elements'][ids['c']]['fill']['color'] == background
    assert paint['elements'][ids['alpha']]['fill']['opacity'] == 0
    classic, imported = AnimaGeoScene(), AnimaGeoScene()
    classic.loadGGB(str(path), style=style, generate_stubs=False, **LAYOUT)
    imported.loadDocument(doc, style=style, **LAYOUT)
    assert _line_parts(imported) == _line_parts(classic)
    assert len(_line_parts(imported)) == 32
    assert as_hex(imported.style.background) == as_hex(classic.style.background) == background
    assert as_hex(imported.camera.background_color) == background
    holes = [m for m in imported.mobject(imported.native_names.by_id[ids['A']]).get_family()
             if getattr(m, '_animageo_hole', False)]
    assert len(holes) == 1 and as_hex(holes[0].get_fill_color()) == background
    svg = tmp_path / 'view.svg'
    native.render(doc, style_config=style, export_layout=LAYOUT, out=str(svg))
    root = ElementTree.parse(svg).getroot()
    r, g, b = [int(background[i:i+2], 16) for i in (1, 3, 5)]
    # Cairo writes the sheet first as a full-size, opaque rect.
    sheet = next(e for e in root.iter() if e.tag.endswith('}rect'))
    rgb = tuple(float(s.strip().rstrip('%')) for s in sheet.get('fill')[4:-1].split(','))
    assert rgb == pytest.approx((100*r/255, 100*g/255, 100*b/255), abs=1e-5)


def test_cli_view_defaults(tmp_path):
    from animageo.native.cli import main

    path = source_file(tmp_path)
    out = tmp_path / 'doc.json'
    assert main(['from-ggb', str(path), '--view-defaults', '-o', str(out)]) == 0
    assert json.loads(out.read_text())['viewDefaults']['sourceBackground'] == '#306090'


def test_view_import_fixture_is_current():
    from animageo.native.view_import_fixtures import main

    assert main(['--check']) == 0
