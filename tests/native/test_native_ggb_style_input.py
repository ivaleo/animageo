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


def _import(data, **options):
    return native.from_ggb(data, name='matrix.ggb', id_namespace=_NAMESPACE, **options)


def _validate(report):
    jsonschema = pytest.importorskip('jsonschema')
    schema = files('animageo.native').joinpath('schema/import_report.v1.schema.json')
    jsonschema.Draft202012Validator(json.loads(schema.read_text(encoding='utf-8'))).validate(report)


def test_default_report_matches_release_bytes(tmp_path):
    data = _matrix_bytes(tmp_path)
    _, default = _import(data)
    assert _report_bytes(default) == _BASELINE.read_bytes()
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
    assert _report_bytes(report) == _BASELINE.read_bytes()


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
