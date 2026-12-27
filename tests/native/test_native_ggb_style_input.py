"""Opt-in raw style records on the existing GeoGebra report contract."""
from importlib.resources import files
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZipInfo

import pytest

from animageo import __version__, native


_NAMESPACE = 'f18e58a8-07a0-4b24-b68a-353f0311b347'
_BASELINE = Path(__file__).parent / 'import/style_input/report.default-1.24.0.json'


def _zip_xml(xml):
    # The report contains the archive hash, so use a fixed ZIP timestamp.
    with BytesIO() as data:
        with ZipFile(data, 'w') as archive:
            archive.writestr(ZipInfo('geogebra.xml'), xml)
        return data.getvalue()


def _matrix_bytes(tmp_path, edit=None):
    from animageo.native.style_import_cases import write_style_import_ggb

    path = tmp_path / 'matrix.ggb'
    write_style_import_ggb(path)
    with ZipFile(path) as archive:
        xml = archive.read('geogebra.xml')
    if edit:
        root = ET.fromstring(xml)
        edit(root)
        xml = ET.tostring(root, encoding='utf-8')
    return _zip_xml(xml)


def _report_bytes(report):
    return (json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2) + '\n').encode()


def _assert_release_report_with_native_fixes(doc, report):
    baseline = json.loads(_BASELINE.read_bytes())
    del baseline['library']
    # Preserve the release's wire contract except for deliberate
    # label-mode and angle-marker fixes.
    labels = {'B': {'visible': True, 'mode': 'name'},
              'D': {'visible': True, 'mode': 'caption', 'caption': 'K'}}
    for item in baseline['elements']:
        if item['ggb_name'] in labels:
            item['label'] = labels[item['ggb_name']]
        if item['ggb_name'] in ('corner', 'right'):
            item['ggb_style']['arc_size_px'] = 15.0
        if item['ggb_name'] == 'corner':
            item['ggb_style']['arrow_head'] = 'start'
        if item['ggb_name'] in ('corner', 'right'):
            item['ggb_style'] = dict(sorted(item['ggb_style'].items()))
    baseline['warnings'] = [w for w in baseline['warnings'] if not (
        w['code'] == 'label_mode_unsupported' and w['ggb_name'] in labels)]
    baseline['document_hash'] = 'sha256:47170b5f2c7ce2d3411a2873e56c05564a4407e6c6c7e05f197c93b18bc37b41'
    assert report['document_hash'] == native.content_hash(doc)
    assert report['registry'] == native.__registry_version__
    legacy = {**doc, 'elements': {eid: {k: v for k, v in elem.items() if k != 'paintOrder'}
                                  for eid, elem in doc['elements'].items()}}
    comparable = {k: v for k, v in report.items() if k != 'library'}
    comparable['document_hash'] = native.content_hash(legacy)
    assert comparable['mapVersion'] == 12
    comparable['mapVersion'] = baseline['mapVersion']
    comparable['registry'] = baseline['registry']
    assert _report_bytes(comparable) == _report_bytes(baseline)


def _import(data, **options):
    return native.from_ggb(data, name='matrix.ggb', id_namespace=_NAMESPACE, **options)


def _validate(report):
    jsonschema = pytest.importorskip('jsonschema')
    schema = files('animageo.native').joinpath('schema/import_report.v1.schema.json')
    jsonschema.Draft202012Validator(json.loads(schema.read_text(encoding='utf-8'))).validate(report)


@pytest.mark.parametrize('library', [__version__, '1.25.0'])
def test_default_report_retains_release_wire_contract(tmp_path, monkeypatch, library):
    import animageo

    monkeypatch.setattr(animageo, '__version__', library)
    data = _matrix_bytes(tmp_path)
    doc, default = _import(data)
    assert default['library'] == library
    _assert_release_report_with_native_fixes(doc, default)
    _, disabled = _import(data, style_input=False)
    assert _report_bytes(disabled) == _report_bytes(default)


def test_opt_in_records_replay_the_import_matrix(tmp_path, monkeypatch):
    from animageo.native.convert import report_problems, resolve_ggb_appearance
    from animageo.native.convert import ggb

    data = _matrix_bytes(tmp_path)
    calls = []

    def spy(name, fn):
        def run(*args, **kwargs):
            calls.append(name)
            return fn(*args, **kwargs)
        return run

    monkeypatch.setattr(ggb, 'scan', spy('scan', ggb.scan))
    monkeypatch.setattr(ggb, 'parse_xml', spy('parse_xml', ggb.parse_xml))
    doc, report = _import(data, style_input=True)
    assert calls == ['parse_xml', 'scan']
    assert report['library'] == __version__ and 'library_version' not in report
    assert report['version'] == 1
    _report_bytes(report)  # Reject non-finite numbers anywhere in the wire report.
    _validate(report)
    assert report_problems(report, doc) == []

    items = {e['ggb_name']: e for e in report['elements']}
    records = {name: item['ggb_style_input'] for name, item in items.items()}
    assert all(record['version'] == 1 for record in records.values())
    assert records['L0']['line_type'] == 0 and records['L0']['line_opacity'] == 255
    assert records['L1']['line_opacity'] == 0 and records['L2']['line_opacity'] == 153
    assert records['S']['classic_style_type'] == 'circlesector'
    assert records['Note']['text_font_size_px'] == 22
    assert records['corner']['decoration_flipped'] is True

    fixture = files('animageo.native').joinpath('parity/v1/style_import/matrix.json')
    matrix = json.loads(fixture.read_text(encoding='utf-8'))
    for case in matrix['cases']:
        if not case['records']:
            continue
        for name in ('A', 'L1', 'P1', 'S', 'corner', 'Note'):
            result = resolve_ggb_appearance(records[name], case['style'], native_type=matrix['objects'][name]['type'])
            assert result['overrides'] == case['expect'][name]['overrides'], (case['id'], name)
            assert result['sources'] == case['expect'][name]['sources'], (case['id'], name)
    for item in report['elements']:
        item.pop('ggb_style_input')
    _assert_release_report_with_native_fixes(doc, report)


def test_wire_records_omit_nonfinite_and_oversized_raw_fields(tmp_path):
    def edit(root):
        point = root.find(".//element[@label='A']")
        point.find('labelOffset').attrib.update(x='NaN', y='Inf')
        ET.SubElement(point, 'caption', val='x' * 20000)
        ET.SubElement(point, 'dynamicCaption', val='y' * 20000)
        ET.SubElement(point, 'condition', showObject='false')

    _, report = _import(_matrix_bytes(tmp_path, edit), style_input=True)
    _report_bytes(report)
    _validate(report)
    a = next(e for e in report['elements'] if e['ggb_name'] == 'A')
    record = a['ggb_style_input']
    assert set(record).isdisjoint({'label_offset_px', 'label_caption', 'label_dynamic_caption'})
    assert a['hidden'] and record['show_object'] is True  # XML flag, not evaluated visibility.
    assert record['point_size'] == 5


def test_from_ggb_cli_style_input(tmp_path):
    source = tmp_path / 'matrix.ggb'
    source.write_bytes(_matrix_bytes(tmp_path))
    report = tmp_path / 'report.json'
    result = subprocess.run(
        [sys.executable, '-m', 'animageo.native', 'from-ggb', str(source),
         '--report', str(report), '--style-input'],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(report.read_bytes())
    assert payload['library'] == __version__
    assert all('ggb_style_input' in e for e in payload['elements'])


@pytest.mark.parametrize('section', [{'line_width': {'5': 8}}, {'policy': {'stroke_width_px': 'scale:0.5'}}])
def test_scanner_does_not_invent_classic_raw_without_objcolor(tmp_path, section):
    from animageo.native.convert import resolve_ggb_appearance

    def edit(root):
        line = root.find(".//element[@label='L0']")
        line.remove(line.find('objColor'))

    _, report = _import(_matrix_bytes(tmp_path, edit), style_input=True)
    line = next(e for e in report['elements'] if e['ggb_name'] == 'L0')
    assert line['ggb_style']['stroke_width_px'] == 2.5
    record = line['ggb_style_input']
    assert set(record).isdisjoint({'line_thickness', 'line_type', 'line_opacity'})
    patch = resolve_ggb_appearance(record, {'import': section}, native_type='line')
    assert 'stroke_width_px' not in patch['overrides']
    if 'policy' in section:
        assert ('ggb_style_value_invalid', 'stroke_width_px') in [(d['code'], d['key']) for d in patch['diagnostics']]
    else:
        assert patch['sources']['stroke_width_px'] == 'style'


def test_opt_in_reports_drop_nonfinite_legacy_style_after_conversion(tmp_path):
    def edit(root):
        root.find(".//element[@label='A']/pointSize").set('val', '1e308')

    data = _matrix_bytes(tmp_path, edit)
    _, report = _import(data, style_input=True)
    _report_bytes(report)
    _validate(report)
    a = next(e for e in report['elements'] if e['ggb_name'] == 'A')
    assert 'size_px' not in a['ggb_style'] and a['ggb_style_input']['point_size'] == 1e308
    assert {'code': 'nonfinite_report_value_dropped', 'ggb_name': 'A',
            'detail': 'ggb_style.size_px'} in report['warnings']

    source = tmp_path / 'huge.ggb'
    source.write_bytes(data)
    for extra in ([], ['--report', str(tmp_path / 'out.json')]):
        result = subprocess.run(
            [sys.executable, '-m', 'animageo.native', 'from-ggb', str(source), '--style-input', *extra],
            capture_output=True, text=True,
        )
        assert result.returncode == 0, result.stderr
        text = (tmp_path / 'out.json').read_text() if extra else result.stdout
        assert 'Infinity' not in text and 'NaN' not in text
        payload = json.loads(text)
        assert payload.get('report', payload)['warnings'] == report['warnings']
