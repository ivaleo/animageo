"""Synthetic source strokes are carried by the report, never the document."""
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import quoteattr
from zipfile import ZipFile

import pytest

from animageo.native.convert.audit import audit
from tests.native.ggb_synth import command, element, expression, ggb_bytes, ggb_xml, point
from tests.native.test_native_l5_ggb import _by_name, _import

FIXTURE = Path(__file__).parent / 'import' / 'ink' / 'pen_strokes.ggb'


def pen(name, tag, coords, *, opacity=204, layer=2, show=True):
    return element('penstroke', name, show=show, label_shown=False, color=(45, 70, 180),
                   extra=f'<{tag} val={quoteattr(coords)}/><lineStyle thickness="8" type="0" opacity="{opacity}"/>'
                   ).replace('<layer val="0"/>', f'<layer val="{layer}"/>')


def fixture_data():
    legacy = (expression('ink1', '') + pen('ink1', 'strokeCoords',
              '2,5,4,7,NaN,NaN,8,2,9,3,NaN,NaN'))
    cubic = (expression('ink2', '') + pen('ink2', 'strokeBezierCoords',
             '0,0,1,0,4,4,4,4,4,4,0,3,NaN,NaN,0,5,-1,1,6,-2,0', opacity=255, layer=1, show=False))
    return ggb_bytes(xml=ggb_xml(point('A', 3., -2.) + legacy + cubic).replace(b'yscale="50"', b'yscale="80"'))


def test_pen_stroke_fixture_has_consumer_ready_subpaths_and_source_style():
    with ZipFile(FIXTURE) as saved, ZipFile(BytesIO(fixture_data())) as fresh:
        assert saved.namelist() == fresh.namelist()
        assert {n: saved.read(n) for n in saved.namelist()} == {n: fresh.read(n) for n in fresh.namelist()}
    doc, report = _import(FIXTURE)
    items = _by_name(report)
    assert set(doc['bindings']['legacyNames'].values()) == {'A'}
    assert report['summary']['ink'] == 2 and report['summary']['unsupported'] == 0
    assert 'layers' not in {d['kind'] for d in report['dropped']}
    old, cubic = (items[n] for n in ('ink1', 'ink2'))
    assert old['category'] == cubic['category'] == 'ink'
    assert old['native_ids'] == cubic['native_ids'] == []
    old_ink, bezier_ink = old['ink'], cubic['ink']
    assert {k: old_ink[k] for k in ('kind', 'color', 'widthWorld', 'widthGgbPx', 'viewScale', 'opacity', 'layer',
                                   'renderLayer', 'renderMode')} == {
        'kind': 'pen', 'color': {'hex': '#2d46b4'}, 'widthWorld': .08, 'widthGgbPx': 4.,
        'viewScale': {'x': 50., 'y': 80.}, 'opacity': .8, 'layer': 2,
        'renderLayer': 'over', 'renderMode': 'annotation',
    }
    parts = old_ink['parts']
    assert [p['points'] for p in parts] == [[[2., 5., 0], [4., 7., 1]], [[8., 2., 0], [9., 3., 1]]]
    assert len({p['id'] for p in parts}) == 2
    assert cubic['hidden'] is True and bezier_ink['zOrder'] < old_ink['zOrder']
    curve, tail = [p['points'] for p in bezier_ink['parts']]
    assert curve[0][:2] == [0., 0.] and curve[-1][:2] == [4., 0.]
    assert max(p[1] for p in curve) == pytest.approx(3.)
    assert tail == [[5., -1., 0], [6., -2., 1]]


def test_stroke_only_picture_is_complete_without_a_geometry_document(tmp_path):
    file = tmp_path / 'ink.ggb'
    file.write_bytes(ggb_bytes(pen('ink1', 'strokeCoords', '2,5,4,7', layer=0)))
    row, = audit([file])['files']
    assert (row['document'], row['picture_full'], row['full'], row['ink'], row['lost']) == (False, True, False, 1, 0)


@pytest.mark.parametrize('tag, coords', [
    ('strokeCoords', '1,2,NaN,8,2,6'),
    ('strokeBezierCoords', '1,2,1,0,0,3'),
    ('strokeBezierCoords', '1,2,1,2,3,2'),
])
def test_bad_stroke_geometry_is_not_silently_counted_as_ink(tag, coords):
    _, report = _import(ggb_bytes(pen('ink1', tag, coords)))
    stroke = _by_name(report)['ink1']
    assert stroke['category'] == 'unsupported' and 'ink' not in stroke


def test_ink_can_have_a_saved_copy_but_cannot_feed_native_geometry():
    body = (point('A', 1., 2.) + pen('ink1', 'strokeCoords', '2,5,4,7')
            + command('Translate', ['ink1', 'A'], ['ink2']) + pen('ink2', 'strokeCoords', '3,7,5,9')
            + command('Point', ['ink2'], ['P']) + point('P', 3., 7.))
    _, report = _import(ggb_bytes(body))
    items = _by_name(report)
    assert items['ink1']['category'] == items['ink2']['category'] == 'ink'
    assert items['P']['category'] == 'closure' and not items['P']['native_ids']


@pytest.mark.parametrize('limit, maximum, resource', [
    ('_FILE_MAX_POINTS', 4, 'points'),
    ('_FILE_MAX_PARTS', 1, 'parts'),
])
def test_pen_budget_is_shared_across_paths_in_one_file(monkeypatch, tmp_path, limit, maximum, resource):
    from animageo.native.convert import ggb_ink

    monkeypatch.setattr(ggb_ink, limit, maximum, raising=False)
    data = ggb_bytes(point('A', 1., 2.)
                     + pen('short', 'strokeCoords', '1,2,2,3', layer=0)
                     + pen('curve', 'strokeBezierCoords', '0,0,1,0,4,4,4,4,4,4,0,3', layer=0)
                     + pen('last', 'strokeCoords', '3,4', layer=0))
    _, report = _import(data)
    items = _by_name(report)
    assert items['short']['category'] == 'ink' and report['summary']['ink'] == 1
    for name in ('curve', 'last'):
        assert items[name]['category'] == 'unsupported'
        assert items[name]['reason'] == 'ink_budget_exceeded'
        assert resource in items[name]['detail'] and 'ink' not in items[name]
    assert {'kind': 'ink', 'count': 2, 'names': ['curve', 'last']} in report['dropped']
    file = tmp_path / 'over-budget.ggb'
    file.write_bytes(data)
    row, = audit([file])['files']
    assert row['picture_full'] is False and row['lost'] == 2


@pytest.mark.parametrize('attrs, field', [
    ('type="0" opacity="NaN"', 'opacity'),
    ('type="NaN" opacity="255"', 'type'),
    ('type="0.5" opacity="255"', 'type'),
])
def test_pen_rejects_explicitly_invalid_line_style(tmp_path, attrs, field):
    body = point('A', 1., 2.) + pen('ink1', 'strokeCoords', '1,2,2,3', layer=0)
    data = ggb_bytes(body.replace('type="0" opacity="204"', attrs))
    _, report = _import(data)
    stroke = _by_name(report)['ink1']
    assert stroke['category'] == 'unsupported' and stroke['reason'] == 'ink_style_invalid'
    assert field in stroke['detail'] and 'ink' not in stroke
    file = tmp_path / 'invalid-style.ggb'
    file.write_bytes(data)
    row, = audit([file])['files']
    assert row['picture_full'] is False and row['lost'] == 1


def test_pen_uses_defaults_when_style_attributes_are_absent():
    body = pen('ink1', 'strokeCoords', '1,2,2,3', layer=0).replace(' type="0" opacity="204"', '')
    _, report = _import(ggb_bytes(body))
    assert _by_name(report)['ink1']['ink']['opacity'] == 1.


def test_empty_and_hidden_strokes_remain_report_only_and_are_distinguished_from_missing_data():
    body = (point('A', 1., 2.) + pen('empty', 'strokeBezierCoords', '')
            + pen('breaks', 'strokeCoords', 'NaN,NaN')
            + pen('private', 'strokeCoords', '3,4,5,6', show=False)
            + pen('visible', 'strokeCoords', '0,1,2,3')
            + element('penstroke', 'missing', extra='<lineStyle thickness="8" type="0"/>'))
    doc, report = _import(ggb_bytes(body))
    rows = _by_name(report)
    assert set(doc['bindings']['legacyNames'].values()) == {'A'}
    assert 'ink' not in doc
    assert rows['empty']['ink']['parts'] == rows['breaks']['ink']['parts'] == []
    assert rows['private']['hidden'] and rows['private']['ink']['parts']
    assert rows['visible']['ink']['parts'] and not rows['visible'].get('hidden')
    assert rows['missing']['category'] == 'unsupported'
    assert 'ink' not in rows['missing'] and not rows['missing']['native_ids']
    assert {'kind': 'ink', 'count': 1, 'names': ['missing']} in report['dropped']
    assert {(w['code'], w['ggb_name']) for w in report['warnings'] if w['code'].startswith('ink_')} == {
        ('ink_empty', 'empty'), ('ink_empty', 'breaks'), ('ink_hidden', 'private'),
        ('ink_geometry_missing', 'missing')}
    assert all(w['detail'] for w in report['warnings'] if w['code'].startswith('ink_'))


def test_resolved_hidden_stroke_has_no_public_drawing_operation():
    data = (element('boolean', 'g', extra='<value val="false"/>')
            + pen('p', 'strokeCoords', '2,4,3,3').replace('</element>', '<condition showObject="g"/></element>'))
    doc, report = _import(ggb_bytes(data), live_controls=True)
    row = _by_name(report)['p']
    assert row['hidden'] and row['category'] == 'ink' and not row['native_ids']
    assert any(w['code'] == 'ink_hidden' and w['ggb_name'] == 'p' for w in report['warnings'])
    assert not doc or 'p' not in doc['bindings']['legacyNames'].values()


@pytest.mark.parametrize('raw,show', [('', True), ('2,5,4,7', False)])
def test_hidden_or_empty_ink_alone_does_not_supply_a_visible_picture(tmp_path, raw, show):
    file = tmp_path / 'no-visible-ink.ggb'
    file.write_bytes(ggb_bytes(pen('p', 'strokeCoords', raw, layer=0, show=show)))
    row, = audit([file])['files']
    assert not row['document'] and row['ink'] == 1 and not row['picture_full']
