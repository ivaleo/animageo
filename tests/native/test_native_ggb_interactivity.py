"""A complete saved picture does not imply live GeoGebra controls."""
import hashlib
import json
from pathlib import Path
from xml.sax.saxutils import quoteattr

import pytest

from animageo.native.convert import ConvertError, from_ggb
from animageo.native.convert.audit import audit
from tests.native.ggb_synth import command, element, expression, ggb_bytes, point
from tests.native.test_native_l5_ggb import NS, _by_name, _import, jsonschema


def controls(condition):
    return ggb_bytes(
        element('boolean', 'gate', show=False, extra='<value val="false"/><checkbox fixed="false"/>')
        + element('button', 'next', extra='<ggbscript onClick="SetValue[gate,true]"/>')
        + element('numeric', 'n', extra='<value val="2"/><animation playing="true"/>')
        + point('A', 1., 2., extra=f'<condition showObject={quoteattr(condition)}/>'))


def test_picture_full_ignores_only_materialized_interactivity(tmp_path):
    data = controls('gate')
    doc, report = _import(data)
    items = _by_name(report)
    assert items['gate']['category'] == items['next']['category'] == 'interactive'
    assert all(items[n]['native_ids'] == [] for n in ('gate', 'next'))
    assert items['gate']['ggb_value'] == {'kind': 'boolean', 'value': False}
    assert doc['appearance'][items['A']['native_ids'][0]]['visible'] is False
    assert report['summary']['interactive'] == 2 and report['summary']['unsupported'] == 0
    assert report['interactivity'] == ['checkbox', 'button', 'condition', 'script', 'animation']
    assert {d['kind'] for d in report['dropped']} == {'conditional_visibility', 'script', 'animation'}
    with pytest.raises(ConvertError):
        from_ggb(data, id_namespace=NS, mode='strict')
    file = tmp_path / 'controls.ggb'
    file.write_bytes(data)
    checked = audit([file], weights={hashlib.sha256(data).hexdigest(): 3}, web_registry='1.14')
    row, = checked['files']
    assert row['interactivity'] == report['interactivity']
    assert (row['full'], row['picture_full'], row['interactive'], row['lost']) == (False, True, 2, 0)
    assert row['web']['picture_full'] is True
    total = checked['totals']['library']
    assert (total['full'], total['picture_full'], total['interactive'], total['lost'], total['objects']) == (0, 3, 6, 0, 12)


def test_unresolved_visibility_and_noninteractive_losses_block_picture_full(tmp_path):
    rejected = tmp_path / 'unresolved.ggb'
    rejected.write_bytes(controls('gate && missing'))
    row, = audit([rejected])['files']
    assert row['picture_full'] is False and row['full'] is False
    assert 'condition' not in row['interactivity'] and 'checkbox' not in row['interactivity']
    assert row['lost'] == 1
    plain = tmp_path / 'noninteractive.ggb'
    plain.write_bytes(ggb_bytes(point('P', 2., 3., extra='<dynamicColor val1="0" val2="0" val3="1"/>')))
    row, = audit([plain])['files']
    assert row['picture_full'] is False and row['interactivity'] == [] and row['lost'] == 0


def test_checkbox_with_untransferred_geometry_and_computed_boolean_stay_unsupported():
    data = ggb_bytes(
        element('boolean', 'gate', extra='<value val="true"/>')
        + expression('computed', 'true') + element('boolean', 'computed', extra='<value val="true"/>')
        + command('If', ['gate', '(2,3)'], ['A']) + point('A', 2., 3.))
    _, report = _import(data)
    items = _by_name(report)
    assert items['gate']['category'] == items['computed']['category'] == 'unsupported'
    assert items['A']['category'] == 'closure'
    assert 'checkbox' not in report.get('interactivity', [])


def test_simple_report_validates_against_released_and_current_schemas():
    _, report = _import(ggb_bytes(point('A', 1., 2.)))
    path = Path(__file__).parent / 'import' / 'schema' / 'import_report-1.23.0.json'
    jsonschema.Draft202012Validator(json.loads(path.read_text(encoding='utf-8'))).validate(report)
    assert not {'interactivity', 'boolean_dependents'} & report.keys()
    assert not {'interactive', 'ink'} & report['summary'].keys()
