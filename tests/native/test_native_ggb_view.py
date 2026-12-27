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


def test_default_wire_unchanged_except_for_saved_arc_size(tmp_path):
    path = source_file(tmp_path)
    doc, report = native.from_ggb(path, id_namespace=NS)
    assert report['document_hash'] == native.content_hash(doc)
    assert report['registry'] == native.__registry_version__
    assert report['mapVersion'] == 12
    report['mapVersion'] = 11
    report['registry'] = '1.15'  # Registry recorded by BASELINE.
    for element in doc['elements'].values():
        element.pop('paintOrder')
    report['document_hash'] = native.content_hash(doc)
    report.pop('library')
    assert set(doc['viewDefaults']) == {'bounds'}
    angle = next(row for row in report['elements'] if row['ggb_name'] == 'alpha')
    assert angle['ggb_style'].pop('arc_size_px') == 24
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
    # Classic ticks are 8 px across. Override the native 4 px default only
    # for the endpoint parity check.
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


_BACKGROUND_STYLE = {'rendering': {'background': '#124356'}, 'defaults': {
    'circle': {'fill': 'color.background', 'fill_opacity': 1},
    'angle': {'fill': 'color.background', 'fill_opacity': 1},
}}


def _legacy_paint_and_svg(tmp_path):
    doc, _ = native.from_ggb(source_file(tmp_path, coords=WIDE_COORDS), id_namespace=NS)
    for element in doc['elements'].values():
        element.pop('paintOrder')
    paint = native.resolve_paint(doc, _BACKGROUND_STYLE, export_layout=LAYOUT)
    svg = tmp_path / 'legacy.svg'
    native.render(doc, style_config=_BACKGROUND_STYLE, export_layout=LAYOUT, out=str(svg))
    return (json.dumps(paint, ensure_ascii=False, indent=2).encode(), svg.read_bytes())


def test_legacy_background_exports_are_byte_identical(tmp_path):
    pytest.importorskip('manim')
    assert tuple(hashlib.sha256(data).hexdigest() for data in _legacy_paint_and_svg(tmp_path)) == (
        '81d074176b3eac8d591ea694c39ad9cf95988f84df4d8a1c8ecf8eca6404285e', '5b6c913a2c787c1b5e1aa4512e8f024b5dca1cb91c8da53d316a65cdef573a66',
    )


@pytest.mark.parametrize('grid_step,tick_step,x_zero,numbers,classic_has_numbers', [
    (1, 0.1, 200, False, False),    # Both axes have more than 40 divisions.
    (0.4, 2, 200, False, False),    # The pixel cutoff tests the grid step, not the tick step.
    (0.48, 2, 200, True, True),     # Exactly 24 style pixels.
    (1, 0.2, 200, False, True),     # 41 divisions on x, fewer on y. The model has one flag.
    (1, 0.2, 195, True, True),      # Exactly 40 divisions on the shifted x axis.
])
def test_axis_numbers_sample_the_classic_thresholds(
        tmp_path, grid_step, tick_step, x_zero, numbers, classic_has_numbers):
    settings = ('<evSettings axes="true" grid="false"/>'
                f'<grid distX="{grid_step}" distY="{grid_step}"/>'
                f'<axis id="0" tickDistance="{tick_step}"/><axis id="1" tickDistance="{tick_step}"/>')
    path = source_file(tmp_path, settings, coords=WIDE_COORDS.replace('xZero="200"', f'xZero="{x_zero}"'))
    doc, report = native.from_ggb(path, id_namespace=NS, view_defaults=True)
    assert doc['viewDefaults']['axes']['numbers'] is numbers
    messages = [w['detail'] for w in report['warnings'] if w['code'] == 'view_axes_unsupported']
    assert any('scale' in message for message in messages)
    if classic_has_numbers != numbers:
        assert any('Per-axis' in message for message in messages)

    manim = pytest.importorskip('manim')
    from animageo.animageo import AnimaGeoScene

    with manim.tempconfig({'pixel_width': 1920, 'pixel_height': 1080}):
        scene = AnimaGeoScene()
        scene.loadGGB(str(path), generate_stubs=False, **LAYOUT)
        assert any(isinstance(m, manim.Text) for m in scene.mobject('_coordinate_background')) == classic_has_numbers


def test_native_background_style_inputs_are_equivalent(tmp_path):
    pytest.importorskip('manim')
    from animageo.animageo import AnimaGeoScene
    from animageo.style.colorspace import as_hex
    from animageo.style.config import StyleConfig

    doc, report = native.from_ggb(source_file(tmp_path), id_namespace=NS, view_defaults=True)
    circle = next(e['native_ids'][0] for e in report['elements'] if e['ggb_name'] == 'c')
    raw = {'defaults': {'circle': {'fill': 'color.background'}}}
    path = tmp_path / 'style.json'
    path.write_text(json.dumps(raw))
    expected = native.resolve_paint(doc, raw, export_layout=LAYOUT)
    for style in (raw, path, StyleConfig.load(raw), StyleConfig.load(path)):
        actual = native.resolve_paint(doc, style, export_layout=LAYOUT)
        assert actual == expected
        assert actual['background'] == actual['elements'][circle]['fill']['color'] == '#306090'
        scene = AnimaGeoScene()
        scene.loadDocument(doc, style=style, **LAYOUT)
        assert as_hex(scene.camera.background_color) == '#306090'


@pytest.mark.parametrize('cached_before_classic', [False, True])
def test_classic_palette_mutation_does_not_change_native_background(tmp_path, cached_before_classic):
    pytest.importorskip('manim')
    from animageo.animageo import AnimaGeoScene
    from animageo.style.config import StyleConfig
    from animageo.style.resolver import resolve

    path = source_file(tmp_path, coords=WIDE_COORDS)
    doc, report = native.from_ggb(path, id_namespace=NS, view_defaults=True)
    circle = next(e['native_ids'][0] for e in report['elements'] if e['ggb_name'] == 'c')
    cfg = StyleConfig.load(_BACKGROUND_STYLE)

    def verify():
        paint = native.resolve_paint(doc, cfg, export_layout=LAYOUT)
        assert paint['background'] == paint['elements'][circle]['fill']['color'] == '#124356'

    if cached_before_classic:
        verify()
    classic = AnimaGeoScene()
    classic.loadGGB(str(path), style=cfg, generate_stubs=False, **LAYOUT)
    assert cfg.presets['color']['background'] == '#124356'
    assert cfg.defaults.get('circle', 'fill') == '#ffffff'
    verify()
    scene = AnimaGeoScene()
    scene.loadDocument(doc, style=cfg, **LAYOUT)
    assert resolve(scene, scene.geo.element(scene.native_names.by_id[circle]), 'fill') == '#124356'


@pytest.mark.parametrize('preloaded', [False, True])
def test_native_background_does_not_compile_redundantly(tmp_path, monkeypatch, preloaded):
    from animageo.style.config import StyleConfig

    doc, _ = native.from_ggb(source_file(tmp_path), id_namespace=NS, view_defaults=True)
    style = StyleConfig.load({}) if preloaded else {}
    compiled = []
    original = StyleConfig.from_dict.__func__

    def counted(cls, data):
        compiled.append(data['presets']['color']['background'])
        return original(cls, data)

    monkeypatch.setattr(StyleConfig, 'from_dict', classmethod(counted))
    for _ in range(3 if preloaded else 1):
        assert native.resolve_paint(doc, style)['background'] == '#306090'
    assert compiled == ['#306090']
