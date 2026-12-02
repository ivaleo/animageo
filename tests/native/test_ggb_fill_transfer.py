"""Regression tests for the classic-to-native fill and outline channels."""
from copy import deepcopy

import pytest

from animageo import native
from animageo.native.convert import compile_ggb_appearance_style, resolve_ggb_appearance
from animageo.native.style_import_cases import write_style_import_ggb

_NAMESPACE = '393fb499-28cb-4e8d-a913-b07367d15acb'
_LAYOUT = {'content': {'source': 'ggb_view'}}


@pytest.fixture
def input_ggb(tmp_path):
    path = tmp_path / 'shapes.ggb'
    write_style_import_ggb(path)
    return path


def project(path, style):
    from animageo.native.paint import style_type_of

    doc, report = native.from_ggb(path, id_namespace=_NAMESPACE, style_input=True)
    ids = {e['ggb_name']: e['native_ids'][0] for e in report['elements'] if len(e['native_ids']) == 1}
    cfg = compile_ggb_appearance_style(style)
    for e in report['elements']:
        key = ids.get(e['ggb_name'])
        if key is None:
            continue
        patch = resolve_ggb_appearance(e['ggb_style_input'], cfg, native_type=style_type_of(doc, key))
        appearance = doc['appearance'].setdefault(key, {})
        if patch['overrides']:
            appearance.setdefault('overrides', {}).update(patch['overrides'])
        if 'visible' in patch:
            appearance['visible'] = patch['visible']
    return doc, ids, native.resolve_paint(doc, style, export_layout=_LAYOUT)


def test_fill_color_and_alpha_have_independent_winners(input_ggb):
    style = {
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
    }
    doc, ids, paint = project(input_ggb, style)
    elements = paint['elements']
    fill_ids = set(paint['fillOrder'])
    assert doc['appearance'][ids['P0']]['overrides']['fill'] == 'presets.color.tint'
    assert elements[ids['P0']]['fill']['opacity'] == 0
    assert ids['P0'] not in fill_ids
    for name in ('P1', 'O', 'E', 'S'):
        fill = elements[ids[name]]['fill']
        assert (fill['color'], fill['opacity'], fill['isBackground']) == ('#ffffff', 0.4, True)
        assert ids[name] in fill_ids
    assert ids['corner'] not in fill_ids  # background means transparent for an angle only
    assert ids['right'] in fill_ids
    assert elements[ids['P1']]['stroke']['widthPx'] == 0
    assert elements[ids['P1']]['stroke']['color'] == '#765482'
    assert elements[ids['s10']]['stroke']['color'] == '#314253'
    assert elements[ids['s10']]['stroke']['opacity'] == 0.8


def test_fill_policy_constants_diagnosed_without_freezing_shared_style(input_ggb):
    style = {'import': {'policy': {'fill': '#592185', 'fill_opacity': 'const:0',
                                   'stroke': '#721b36', 'stroke_opacity': 'const:0.3'}},
             'overlay': {'per_name': {'S': {'fill_opacity': 0.6}},
                         'per_type': {'polygon': {'fill': 'stroke'}}}}
    doc, ids, paint = project(input_ggb, style)
    for label in ('P1', 'S'):
        overrides = doc['appearance'][ids[label]]['overrides']
        assert not {'fill', 'stroke', 'stroke_opacity'} & overrides.keys()
    assert 'fill_opacity' not in doc['appearance'][ids['P1']]['overrides']
    assert doc['appearance'][ids['S']]['overrides']['fill_opacity'] == 0.6
    assert paint['elements'][ids['S']]['fill']['opacity'] == 0.6  # per-name winner transfers
    assert paint['elements'][ids['S']]['stroke']['opacity'] != 0.3


def test_named_hatch_layers_sides_and_visibility(input_ggb):
    style = {
        'rendering': {'polygon_boundary_layer': 'top', 'fill_order': 'construction'},
        'overlay': {'per_type': {'segment': {'z_index': 6}}, 'per_name': {
            'P0': {'fill_pattern': 'crosshatch', 'hatch_color': 'stroke', 'hatch_opacity': 0.6,
                   'hatch_angle_deg': 23, 'hatch_spacing_px': 3, 'hatch_width_px': 0.5,
                   'z_index_fill': -2, 'z_index': 1},
            's10': {'visible': False},
            's00': {'z_index': 8},
            'A': {'point_fill': 'hollow'},
        }},
    }
    doc, ids, paint = project(input_ggb, style)
    by_name = {name: paint['elements'][eid] for name, eid in ids.items()}
    fill = by_name['P0']['fill']
    assert fill['z'] == pytest.approx(-2, abs=1e-4)
    assert fill['opacity'] == 0
    assert fill['hatch'] == {'pattern': 'crosshatch', 'angleDeg': 23, 'spacingPx': 3, 'widthPx': 0.5,
                            'color': by_name['P0']['stroke']['color'], 'opacity': 0.6}
    assert by_name['P0']['stroke']['z'] == pytest.approx(5, abs=1e-4)
    assert by_name['s00']['stroke']['z'] == pytest.approx(10, abs=1e-4)
    assert by_name['s01']['stroke']['z'] == pytest.approx(10, abs=1e-4)
    assert by_name['L0']['stroke']['z'] < by_name['s00']['stroke']['z']
    assert not by_name['s10']['drawn']
    assert by_name['A']['point']['fill'] == 'hollow'
    assert by_name['E']['fill']['z'] == pytest.approx(by_name['E']['z'])
    assert by_name['corner']['fill']['z'] == by_name['corner']['z']
    order = [(part['id'], part['part']) for part in paint['partOrder']]
    assert order.index((ids['P0'], 'fill')) < order.index((ids['P0'], 'stroke'))
    assert order.index((ids['P0'], 'stroke')) < order.index((ids['s00'], 'stroke'))

    edited = deepcopy(doc)
    edited['appearance'][ids['s00']]['overrides']['z_index'] = 7
    edited_paint = native.resolve_paint(edited, style)
    assert edited_paint['elements'][ids['s00']]['stroke']['z'] == pytest.approx(10, abs=1e-4)
    without_top = deepcopy(style)
    del without_top['rendering']['polygon_boundary_layer']
    assert native.resolve_paint(edited, without_top)['elements'][ids['s00']]['z'] == pytest.approx(7, abs=1e-4)

    from animageo import AnimaGeoScene
    from animageo.style.resolver import resolve, resolved_style, trace

    classic = AnimaGeoScene()
    classic.loadGGB(input_ggb, style=style, generate_stubs=False, **_LAYOUT)
    assert trace(classic, classic.geo.element('s00'), 'z_index') == ('elem.style', 10)
    assert trace(classic, classic.geo.element('s01'), 'z_index') == ('elem.style', 10)

    scene = AnimaGeoScene()
    scene.loadDocument(edited, style=style, **_LAYOUT)
    side = scene.geo.element(scene.native_names.by_id[ids['s01']])
    assert resolve(scene, side, 'z_index') == resolved_style(scene, side)['z_index'] == 10
    assert trace(scene, side, 'z_index') == ('rendering.polygon_boundary_layer', 10)
    for name in ('s00', 's01', 'P0', 'E'):
        eid = ids[name]
        obj = scene.mobject(scene.native_names.by_id[eid])
        expected = edited_paint['elements'][eid]
        parts = {p._animageo_part: p.z_index for p in obj.submobjects if hasattr(p, '_animageo_part')}
        assert parts['stroke'] == pytest.approx(expected['stroke']['z'])
        if name in ('P0', 'E'):
            assert parts['fill'] == pytest.approx(expected['fill']['z'])


def test_native_conic_fill_follows_live_body_layer_in_construction_order(input_ggb):
    style = {'rendering': {'fill_order': 'construction'}, 'defaults': {'conic': {'z_index': 7}}}
    original, _ = native.from_ggb(input_ggb, id_namespace=_NAMESPACE, style_input=True)
    doc, ids, paint = project(input_ggb, style)
    eid = ids['E']
    conic = paint['elements'][eid]
    assert conic['fill']['z'] == conic['stroke']['z'] == pytest.approx(7, abs=1e-4)
    bare = native.resolve_paint(original, style)['elements'][eid]
    assert bare['fill']['z'] == bare['stroke']['z'] == conic['stroke']['z']
    assert 'z_index_fill' not in doc['appearance'][eid]['overrides']
    style['defaults']['conic']['z_index'] = 8
    paint = native.resolve_paint(doc, style)['elements'][eid]
    assert paint['fill']['z'] == paint['stroke']['z'] == pytest.approx(8, abs=1e-4)

    # No other figure requires the structural fill plan in this style.
    from animageo import AnimaGeoScene
    scene = AnimaGeoScene()
    scene.loadDocument(doc, style=style, **_LAYOUT)
    fill, outline, *_ = scene.mobject(scene.native_names.by_id[eid]).submobjects
    assert fill.z_index == outline.z_index == pytest.approx(paint['fill']['z'])
    family = scene._ordered_display_family()
    assert family.index(fill) < family.index(outline)
    style['rendering']['fill_order'] = 'area'
    assert native.resolve_paint(doc, style)['elements'][eid]['fill']['z'] == 0.01


def test_projection_preserves_the_saved_ggb_conic_fill_layer(input_ggb):
    from xml.etree import ElementTree as ET
    from zipfile import ZipFile

    with ZipFile(input_ggb) as archive:
        tree = ET.fromstring(archive.read('geogebra.xml'))
    ET.SubElement(tree.find(".//element[@label='E']"), 'layer', val='2')
    with ZipFile(input_ggb, 'w') as archive:
        archive.writestr('geogebra.xml', ET.tostring(tree))

    style = {'rendering': {'fill_order': 'construction'}}
    doc, ids, paint = project(input_ggb, style)
    eid = ids['E']
    assert doc['appearance'][eid]['overrides']['z_index_fill'] == 200.01
    conic = paint['elements'][eid]
    assert conic['fill']['z'] == pytest.approx(200.01, abs=1e-4)
    assert conic['stroke']['z'] == pytest.approx(204, abs=1e-4)


def test_native_region_and_circle_segment_keep_split_fill_channels():
    from animageo.native.paint_fixtures import _Doc, _ref
    from tests.native.test_native_region_paint import area_doc

    d = _Doc('segment_fill').free('O', 0, 0).free('A', 2, 0).free('B', 0, 2).arc('arc', 'O', 'A', 'B')
    d.op('sector.segment', {'arc': _ref('arc')}, [('segment', 'S', 'circlesegment')])
    for doc in (d.doc, area_doc()):
        style = {'fill': '#ffffff', 'fill_opacity': 0.4, 'stroke': '#345678', 'stroke_opacity': 0.6,
                 'stroke_width_px': 1.5, 'z_index_fill': -4}
        doc.setdefault('appearance', {})['S'] = {'overrides': style}
        solid = native.resolve_paint(doc)
        fill = solid['elements']['S']['fill']
        assert (fill['color'], fill['opacity'], fill['isBackground']) == ('#ffffff', 0.4, True)
        assert fill['z'] == pytest.approx(-4, abs=1e-4)
        assert 'S' in solid['fillOrder']
        style['fill_opacity'] = 0
        transparent = native.resolve_paint(doc)
        assert 'S' not in transparent['fillOrder']
        assert transparent['elements']['S']['stroke'] == solid['elements']['S']['stroke']
        style.update(fill_pattern='hatch', hatch_spacing_px=2, hatch_opacity=0.3)
        hatch = native.resolve_paint(doc)
        assert 'S' in hatch['fillOrder']
        assert hatch['elements']['S']['fill']['hatch']['opacity'] == 0.3
