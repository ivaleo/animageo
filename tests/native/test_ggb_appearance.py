from copy import deepcopy
from math import nan

import pytest

from animageo import __version__, native
from animageo.native import convert


def record(kind='line', **raw):
    return {'version': 1, 'name': 'L', 'elem_type': kind,
            'classic_style_type': kind, **raw}


COLOR = {'r': 32, 'g': 64, 'b': 96, 'alpha': 0.1}


def test_layer_baseline_maps_font_policy_and_provenance():
    from animageo.style import ggb_import

    r = record(obj_color={**COLOR, 'hex': '#204060'}, line_thickness=5,
               line_type=10, line_opacity=153, font_size_px=16)
    compiled = ggb_import.compile_ggb_import({
        'colors': {'#204060': '#736251 0.4'},
        'line_width': {'5': 8, '2.5': 12},
        'policy': {'base': 'style_only', 'stroke_width_px': 'scale:0.5'},
    })
    result = ggb_import.resolve_ggb_import_layer(r, compiled)
    assert result.values == {
        'label_offset_px': [0, 0], 'label_color': '#204060', 'stroke': '#736251',
        'stroke_opacity': 0.4, 'stroke_width_px': 2.5, 'stroke_dash_ratio': 0.65,
        'font_size_px': 16,
    }
    assert {k: result.sources[k] for k in ('stroke', 'stroke_width_px', 'font_size_px')} == {
        'stroke': 'map.colors', 'stroke_width_px': 'policy', 'font_size_px': 'font',
    }
    assert 'stroke' not in r


def test_record_from_scan_and_classic_keeps_raw_distinctions(tmp_path):
    from zipfile import ZipFile
    from xml.etree.ElementTree import fromstring

    from animageo.native.convert.ggb import scan
    from animageo.native.style_import_cases import write_style_import_ggb

    path = tmp_path / 'case.ggb'
    write_style_import_ggb(path)
    with ZipFile(path) as archive:
        scanned = scan(fromstring(archive.read('geogebra.xml')))
    info = {e['label']: e for e in scanned['elements']}
    build = convert.build_ggb_style_input
    l0 = build(info['L0'], classic_style_type='line', font_size_px=scanned['font_size_px'])
    l1 = build(info['L1'], classic_style_type='line')
    a = build(info['A'], classic_style_type='point')
    b = build(info['B'], classic_style_type='point')
    note = build(info['Note'], classic_style_type='text', font_size_px=16)
    corner = build(info['corner'], classic_style_type='angle')
    assert (l0['version'], l0['name'], l0['line_type'], l0['line_opacity'], l0['font_size_px']) == (1, 'L0', 0, 255, 16)
    assert (l1['line_type'], l1['line_opacity']) == (10, 0)
    assert 'line_type' not in a and 'label_offset_px' not in b
    assert a['label_offset_px'] == [3, -5]
    assert note['text_font_size_px'] == 22 and note['font_size_px'] == 16
    assert corner['arc_size'] == 15
    raw = {'elem_type': 'conicpart', 'obj_color': {**COLOR, 'alpha': 0.123456789123},
           'decoration_flipped': False, 'show_label': False}
    r = build(raw=raw, name='S', classic_style_type='circlesector')
    assert r['obj_color']['alpha'] == 0.123456789123 and r['decoration_flipped'] is False
    assert build({'label': "A'_{1}", 'type': 'point'}, classic_style_type='point')['name'] == 'A_Prime_1'
    assert build(raw={}, name='A', classic_style_type='point') is None


def test_projection_materializes_import_and_named_winners_but_not_type_defaults():
    r = record(obj_color=COLOR, line_thickness=5, line_type=10, line_opacity=0, font_size_px=16)
    style = {'rendering': {'dash_period_px': 12}, 'overlay': {
        'per_type': {'line': {'stroke_width_px': 8}},
        'per_name': {'L': {'stroke_dash_ratio': 0}},
    }}
    original = deepcopy((r, style))
    result = convert.resolve_ggb_appearance(r, style, native_type='line')
    assert result['overrides'] == {
        'stroke': '#204060', 'stroke_opacity': 0, 'font_size_px': 16, 'stroke_dash_ratio': 0,
        'label_color': '#204060',
    }
    assert result['diagnostics'] == []
    assert result['library_version'] == __version__
    assert result['sources'] == {
        'stroke': 'ggb', 'stroke_opacity': 'ggb', 'stroke_width_px': 'style',
        'stroke_linecap': 'style', 'font_size_px': 'ggb', 'label_color': 'ggb',
        'stroke_dash_ratio': 'per_name', 'stroke_dash_period_px': 'style', 'stroke_dash_pattern_px': 'style',
        'parallel_count': 'style', 'parallel_size_px': 'style',
        'parallel_shift_px': 'style', 'parallel_direction': 'style',
        'z_index': 'style', 'z_index_label': 'style',
    }
    assert (r, style) == original


def test_projection_keeps_paired_color_alpha_and_classic_dash():
    r = record('arc', obj_color=COLOR, line_thickness=5, line_type=30, line_opacity=153)
    c = {'import': {'colors': {'#204060 0.1': '#aa6699 0', '#204060': '#123456'},
                    'policy': {'stroke_dash_period_px': 'const:16'}}}
    patch = convert.resolve_ggb_appearance(r, convert.compile_ggb_appearance_style(c), native_type='arc')
    assert patch['overrides'] == {
        'stroke_width_px': 2.5, 'stroke_opacity': 153 / 255,
        'stroke_dash_ratio': 0.65, 'label_color': '#204060',
    }
    assert patch['sources']['fill_opacity'] == 'table'
    assert patch['sources']['stroke_dash_period_px'] == 'style'
    assert [(d['code'], d['key']) for d in patch['diagnostics']] == [
        ('ggb_style_literal_color_omitted', 'stroke'),
        ('ggb_style_literal_color_omitted', 'fill'),
        ('ggb_style_literal_color_omitted', 'fill_opacity'),
        ('ggb_style_projection', 'stroke_dash_period_px'),
    ]


@pytest.mark.parametrize(('key', 'raw_alpha', 'given'), [('fill', 0.1, 0), ('stroke', 153 / 255, 0.4)])
def test_literal_map_omits_only_its_own_opacity(key, raw_alpha, given):
    r = record('arc', obj_color=COLOR, line_thickness=5, line_type=0, line_opacity=153)
    opacity_key = f'{key}_opacity'
    rule_key = f'#204060 {raw_alpha}'
    style = {'import': {'colors': {rule_key: f'#ab3015 {given}'}}}
    both = convert.resolve_ggb_appearance(r, style, native_type='arc')
    assert key not in both['overrides'] and opacity_key not in both['overrides']
    assert {(d['code'], d['key']) for d in both['diagnostics']} == {
        ('ggb_style_literal_color_omitted', key), ('ggb_style_literal_color_omitted', opacity_key)}

    style['import']['colors'][rule_key] = '#ab3015'
    color_only = convert.resolve_ggb_appearance(r, style, native_type='arc')
    assert key not in color_only['overrides']
    assert color_only['overrides'][opacity_key] == raw_alpha
    assert {(d['code'], d['key']) for d in color_only['diagnostics']} == {
        ('ggb_style_literal_color_omitted', key)}

    style['import']['colors'][rule_key] = f'presets.color.accent {given}'
    token = convert.resolve_ggb_appearance(r, style, native_type='arc')
    assert token['overrides'][key] == 'presets.color.accent'
    assert token['overrides'][opacity_key] == given
    assert token['diagnostics'] == []


def test_literal_color_remap_does_not_drop_a_separate_opacity_rule():
    r = record('arc', obj_color=COLOR, line_thickness=5, line_type=0, line_opacity=153)
    style = {'import': {'policy': {'fill': 'remap:{"#204060":"#990000"}', 'fill_opacity': 'remap:{0.1:0}'}}}
    patch = convert.resolve_ggb_appearance(r, style, native_type='arc')
    assert 'fill' not in patch['overrides']
    assert patch['overrides']['fill_opacity'] == 0
    assert {(d['code'], d['key']) for d in patch['diagnostics']} == {
        ('ggb_style_literal_color_omitted', 'fill')}


def test_literal_map_opacity_keeps_its_origin_when_fill_is_overridden():
    r = record('arc', obj_color=COLOR)
    style = {'import': {'colors': {'#204060 0.1': '#a7bcd1 0'}},
             'overlay': {'per_type': {'arc': {'fill': '#111111'}}}}
    patch = convert.resolve_ggb_appearance(r, style, native_type='arc')
    assert not {'fill', 'fill_opacity'} & patch['overrides'].keys()
    assert patch['sources']['fill_opacity'] == 'table'
    assert [(d['code'], d['key']) for d in patch['diagnostics']] == [
        ('ggb_style_literal_color_omitted', 'fill_opacity')]

    style['overlay']['per_name'] = {'L': {'fill_opacity': 0.3}}
    patch = convert.resolve_ggb_appearance(r, style, native_type='arc')
    assert patch['overrides']['fill_opacity'] == 0.3
    assert patch['sources']['fill_opacity'] == 'per_name'
    assert patch['diagnostics'] == []
    del style['overlay']['per_name']

    style['import']['policy'] = {'fill_opacity': 'remap:{0.1:0.35}'}
    patch = convert.resolve_ggb_appearance(r, style, native_type='arc')
    assert patch['overrides']['fill_opacity'] == 0.35
    assert patch['sources']['fill_opacity'] == 'policy'


@pytest.mark.parametrize('given', [-30, None])
def test_named_label_layer_transfers_but_type_style_is_not_pinned(given):
    r = record('point')
    style = {'overlay': {'per_type': {'point': {'z_index_label': 42}}}}
    default = convert.resolve_ggb_appearance(r, style, native_type='point')
    assert default['sources']['z_index_label'] == 'style'
    assert 'z_index_label' not in default['overrides']
    style['overlay']['per_name'] = {'L': {'z_index_label': given}}
    patch = convert.resolve_ggb_appearance(r, style, native_type='point')
    assert patch['sources']['z_index_label'] == 'per_name'
    assert patch['overrides']['z_index_label'] == given


@pytest.mark.parametrize(('given', 'color'), [('#a3F', '#aa33ff'), ('stroke', 'stroke')])
def test_hatch_color_is_normalized_and_zero_spacing_is_rejected(given, color):
    style = {'overlay': {'per_name': {'L': {'fill_pattern': 'hatch', 'hatch_color': given,
                                            'hatch_spacing_px': 0}}}}
    patch = convert.resolve_ggb_appearance(record('polygon'), style, native_type='polygon')
    assert patch['overrides']['hatch_color'] == color
    assert 'hatch_spacing_px' not in patch['overrides']
    assert [(d['code'], d['key']) for d in patch['diagnostics']] == [
        ('ggb_style_value_invalid', 'hatch_spacing_px')]


def test_polygon_boundary_layer_is_in_the_rendering_contract():
    keys = native.style_keys()['rendering']['keys']
    assert keys['polygon_boundary_layer'] == {'unit': 'enum', 'values': ['top', None], 'default': None}


@pytest.mark.parametrize('r, code', [(None, 'ggb_style_input_missing'),
                                    ({'version': 2}, 'ggb_style_input_version')])
def test_old_and_unknown_record_versions(r, code):
    result = convert.resolve_ggb_appearance(r, {}, native_type='point')
    assert result['overrides'] == {}
    assert [d['code'] for d in result['diagnostics']] == [code]


def test_invalid_raw_and_policy_results_are_diagnosed_without_fake_values():
    r = record('point', point_size=nan, obj_color={**COLOR, 'b': 300}, future=42)
    result = convert.resolve_ggb_appearance(r, {'import': {'policy': {'size_px': 'scale:2'}}},
                                            native_type='point')
    assert result['overrides'] == {}
    assert [(d['code'], d['key']) for d in result['diagnostics']] == [
        ('ggb_style_input_invalid', 'obj_color'), ('ggb_style_input_invalid', 'point_size'),
        ('ggb_style_value_invalid', 'size_px'),
    ]
    assert all(d['name'] == 'L' and d['reason'] for d in result['diagnostics'])


def test_type_alias_diagnoses_a_different_winning_default_without_pinning_it():
    r = record('circle')
    config = {'defaults': {'circle': {'stroke_width_px': 8}, 'conic': {'stroke_width_px': 2}}}
    patch = convert.resolve_ggb_appearance(r, config, native_type='conic')
    assert patch['overrides'] == {}
    assert patch['sources']['stroke_width_px'] == 'style'
    assert ('ggb_style_projection', 'stroke_width_px') in [(d['code'], d['key']) for d in patch['diagnostics']]
    assert patch['diagnostics'][0]['code'] == 'style_type_alias'
    assert convert.resolve_ggb_appearance(r, config, native_type='point')['overrides'] == {}


def test_invalid_style_is_not_a_fallback_and_json_input_rejects_functions_and_paths():
    r = record()
    for bad in ('test.json', {'import': {'policy': {'stroke': lambda *_: '#111111'}}},
                {'import': {'policy': {'stroke': 'const:not_a_literal'}}}):
        with pytest.raises((TypeError, ValueError)):
            convert.resolve_ggb_appearance(r, bad, native_type='line')


def test_direct_import_keeps_its_exact_dash_and_report_shape(tmp_path):
    from animageo.native.style_import_cases import write_style_import_ggb

    path = tmp_path / 'input.ggb'
    write_style_import_ggb(path)
    _, report = native.from_ggb(path, id_namespace='f18e58a8-07a0-4b24-b68a-353f0311b347')
    assert all('ggb_style_input' not in entry for entry in report['elements'])
    line = next(e for e in report['elements'] if e['ggb_name'] == 'L4')
    assert line['ggb_style']['stroke_dash_pattern_px'] == [11.5, 4, 3.5, 4]


def test_explicit_solid_pattern_and_hollow_point_are_pinned():
    style = {'overlay': {'per_name': {'L': {'stroke_dash_pattern_px': [], 'point_fill': 'hollow'}}}}
    line = convert.resolve_ggb_appearance(record(), style, native_type='line')
    point = convert.resolve_ggb_appearance(record('point'), style, native_type='point')
    assert line['overrides'] == {'stroke_dash_pattern_px': []}
    assert point['overrides'] == {'point_fill': 'hollow'}


def test_style_constants_are_not_frozen_and_derived_policy_is():
    r = record('point', point_size=5, obj_color=COLOR)
    c = {'defaults': {'point': {'size_px': 8, 'stroke_width_px': 2}}, 'import': {'policy': {
        'size_px': 23, 'stroke_width_px': 'const:0',
        'point_shape': 'circle', 'fill_opacity': 'scale:2',
    }}}
    patch = convert.resolve_ggb_appearance(r, c, native_type='point')
    assert set(patch['overrides']).isdisjoint({'size_px', 'point_shape', 'stroke_width_px'})
    assert patch['overrides']['fill_opacity'] == 0.2
    assert {k: patch['sources'][k] for k in ('size_px', 'point_shape', 'stroke_width_px', 'fill_opacity')} == {
        'size_px': 'style', 'point_shape': 'style', 'stroke_width_px': 'style', 'fill_opacity': 'policy',
    }
    assert {(d['code'], d['key']) for d in patch['diagnostics']} == {
        ('ggb_style_projection', 'size_px'), ('ggb_style_projection', 'stroke_width_px'),
    }


def test_palette_winners_remain_tokens_and_native_paint_resolves_all_three(tmp_path):
    from animageo.native.style_import_cases import write_style_import_ggb

    path = tmp_path / 'input.ggb'
    write_style_import_ggb(path)
    doc, rep = native.from_ggb(path, id_namespace='f18e58a8-07a0-4b24-b68a-353f0311b347')
    style = {'presets': {'color': {'aux': '#1b2c3d', 'main': '#102030', 'accent': '#b76dac'}},
             'import': {'colors': {'#204060': 'presets.color.aux 0.4'},
                        'policy': {'label_color': 'presets.color.accent', 'stroke': 'color.main'}}}
    r = record('conic', classic_style_type='circle', obj_color=COLOR,
               line_type=10, line_thickness=5, line_opacity=255)
    patch = convert.resolve_ggb_appearance(r, style, native_type='circle')
    assert {k: patch['overrides'][k] for k in ('stroke', 'fill', 'label_color')} == {
        'stroke': 'presets.color.main', 'fill': 'presets.color.aux', 'label_color': 'presets.color.accent',
    }
    assert patch['sources']['stroke'] == patch['sources']['label_color'] == 'policy'
    assert patch['sources']['fill'] == 'table'
    eid = next(i['native_ids'][0] for i in rep['elements'] if i['ggb_name'] == 'O')
    doc['appearance'].setdefault(eid, {})['overrides'] = patch['overrides']
    paint = native.resolve_paint(doc, style)['elements'][eid]
    assert (paint['stroke']['color'], paint['fill']['color'], paint['label']['color']) == (
        '#102030', '#1b2c3d', '#b76dac')
    style['presets']['color'].update(aux='#765432', main='#abcdef', accent='#901cde')
    paint = native.resolve_paint(doc, style)['elements'][eid]
    assert (paint['stroke']['color'], paint['fill']['color'], paint['label']['color']) == (
        '#abcdef', '#765432', '#901cde')


def test_redundant_palette_token_is_not_materialized():
    r = record('point', point_size=5, obj_color=COLOR)
    c = {'presets': {'color': {'strong': '#596a7b'}},
         'defaults': {'point': {'fill': 'presets.color.strong'}},
         'import': {'colors': {'#204060': 'presets.color.strong'}}}
    patch = convert.resolve_ggb_appearance(r, c, native_type='point')
    assert patch['sources']['fill'] == 'table'
    assert 'fill' not in patch['overrides']


def test_custom_color_policy_and_color_table_both_keep_the_token():
    r = record('point', point_size=5, obj_color=COLOR)
    c = {'presets': {'color': {'custom': '#596a7b'}},
         'import': {'colors': {'#204060': 'color.custom'},
                    'policy': {'label_color': 'presets.color.custom'}}}
    patch = convert.resolve_ggb_appearance(r, c, native_type='point')
    assert patch['overrides']['fill'] == 'presets.color.custom'
    assert patch['overrides']['label_color'] == 'presets.color.custom'
    assert patch['sources']['fill'] == 'table' and patch['sources']['label_color'] == 'policy'


def test_unrenderable_dash_pattern_is_not_written():
    style = {'overlay': {'per_name': {'L': {'stroke_dash_pattern_px': [10001, 4]}}}}
    patch = convert.resolve_ggb_appearance(record(), style, native_type='line')
    assert patch['overrides'] == {}
    assert [(d['code'], d['key']) for d in patch['diagnostics']] == [
        ('ggb_style_value_invalid', 'stroke_dash_pattern_px'),
    ]


def test_invalid_point_code_does_not_discard_other_raw_paint():
    r = record('point', point_style='bad', point_size=5, obj_color=COLOR)
    patch = convert.resolve_ggb_appearance(r, {}, native_type='point')
    assert patch['overrides'] == {'label_color': '#204060', 'size_px': 10}
    assert [d['key'] for d in patch['diagnostics']] == ['point_style']
    r = record('line', point_style='bad', obj_color=COLOR, line_thickness=5,
               line_type=0, line_opacity=255)
    patch = convert.resolve_ggb_appearance(r, {}, native_type='line')
    assert patch['overrides']['stroke'] == '#204060'


@pytest.mark.parametrize(('kind', 'classic_kind', 'xml_kind', 'name'), [
    ('polygon', 'polygon', 'polygon', 'P1'),
    ('sector', 'circlesector', 'conicpart', 'S'),
])
def test_shared_fill_follows_the_projected_stroke(tmp_path, kind, classic_kind, xml_kind, name):
    from animageo.native.style_import_cases import write_style_import_ggb

    style = {'defaults': {classic_kind: {'stroke': '#2a231b'}},
             'overlay': {'per_type': {classic_kind: {'fill': 'stroke'}}}}
    r = record(xml_kind, name=name, classic_style_type=classic_kind, obj_color=COLOR,
               line_type=0, line_thickness=5, line_opacity=255)
    patch = convert.resolve_ggb_appearance(r, style, native_type=kind)
    assert 'fill' not in patch['overrides']
    assert patch['sources']['fill'] == 'style'
    assert patch['overrides']['stroke'] == '#204060'
    assert not any(d['key'] == 'fill' for d in patch['diagnostics'])

    path = tmp_path / 'input.ggb'
    write_style_import_ggb(path)
    doc, rep = native.from_ggb(path, id_namespace='f18e58a8-07a0-4b24-b68a-353f0311b347')
    eid = next(i['native_ids'][0] for i in rep['elements'] if i['ggb_name'] == name)
    assert native.resolve_paint(doc, style)['elements'][eid]['fill']['color'] == '#2a231b'
    doc['appearance'].setdefault(eid, {})['overrides'] = patch['overrides']
    assert native.resolve_paint(doc, style)['elements'][eid]['fill']['color'] == '#204060'


def test_fill_following_an_unprojected_policy_stroke_keeps_the_diagnostic():
    r = record('polygon', obj_color=COLOR, line_type=0, line_thickness=5, line_opacity=255)
    style = {'overlay': {'per_type': {'polygon': {'fill': 'stroke'}}},
             'import': {'policy': {'stroke': '#204060'}}}
    patch = convert.resolve_ggb_appearance(r, style, native_type='polygon')
    assert set(patch['overrides']).isdisjoint({'stroke', 'fill'})
    assert {(d['code'], d['key']) for d in patch['diagnostics']} == {
        ('ggb_style_projection', 'stroke'), ('ggb_style_projection', 'fill')}


@pytest.mark.parametrize('size', [13.5, 10.5, 16])
def test_text_font_policy_keeps_the_preset_and_matches_classic_paint(tmp_path, size):
    from animageo import AnimaGeoScene
    from animageo.native.style_import_cases import write_style_import_ggb
    from animageo.parsers import ggb_parser
    from animageo.style.resolver import resolve

    style = {'presets': {'font_size': {'main': size}},
             'import': {'policy': {'font_size_px': 'presets.font_size.main'}}}
    patch = convert.resolve_ggb_appearance(
        record('text', name='Note', font_size_px=16, text_font_size_px=22), style, native_type='text',
    )
    assert patch['sources']['font_size_px'] == 'policy'
    assert patch['diagnostics'] == []
    expected = {} if size == 16 else {'font_size_px': 'presets.font_size.main'}
    assert patch['overrides'] == expected

    path = tmp_path / 'input.ggb'
    write_style_import_ggb(path)
    scene = AnimaGeoScene()
    ggb_parser.load(scene.geo, scene.style.export, path)
    scene.applyStyle(style=style, content={'source': 'ggb_view'})
    doc, rep = native.from_ggb(path, id_namespace='f18e58a8-07a0-4b24-b68a-353f0311b347')
    eid = next(i['native_ids'][0] for i in rep['elements'] if i['ggb_name'] == 'Note')
    doc['appearance'].setdefault(eid, {})['overrides'] = patch['overrides']
    paint = native.resolve_paint(doc, style)['elements'][eid]
    assert paint['label']['fontSizePx'] == resolve(scene, scene.geo.element('Note'), 'font_size_px') == size


@pytest.mark.parametrize(('kind', 'key', 'directive', 'token'), [
    ('point', 'size_px', 'presets.point_size.bold', 'presets.point_size.bold'),
    ('line', 'stroke_width_px', "const:'presets.line_width.bold'", 'presets.line_width.bold'),
])
def test_policy_can_keep_presets_from_other_numeric_groups(kind, key, directive, token):
    style = {'import': {'policy': {key: directive}}}
    patch = convert.resolve_ggb_appearance(record(kind), style, native_type=kind)
    assert patch['sources'][key] == 'policy'
    assert patch['overrides'] == {key: token}
    assert patch['diagnostics'] == []


def test_only_the_winning_policy_on_imported_objects_can_keep_a_preset():
    style = {'presets': {'font_size': {'main': 13.5}},
             'import': {'policy': {'font_size_px': 'presets.font_size.main'}},
             'overlay': {'per_type': {'text': {'font_size_px': 10}}}}
    patch = convert.resolve_ggb_appearance(record('text'), style, native_type='text')
    assert patch['overrides'] == {} and patch['sources']['font_size_px'] == 'style'
    del style['overlay']
    style['import']['enabled'] = False
    patch = convert.resolve_ggb_appearance(record('text'), style, native_type='text')
    assert patch['overrides'] == {} and patch['sources']['font_size_px'] == 'style'
    style['import']['enabled'] = True
    assert convert.resolve_ggb_appearance(None, style, native_type='text')['overrides'] == {}


def test_literal_text_color_policy_remains_a_style_diagnostic():
    style = {'presets': {'color': {'strong': '#141a1e'}},
             'import': {'policy': {'label_color': '#000000'}}}
    patch = convert.resolve_ggb_appearance(record('text'), style, native_type='text')
    assert patch['overrides'] == {} and patch['sources']['label_color'] == 'style'
    assert [(d['code'], d['key']) for d in patch['diagnostics']] == [
        ('ggb_style_projection', 'label_color'),
    ]


@pytest.mark.parametrize(('kind', 'section', 'key', 'target', 'expected'), [
    ('line', 'line_width', 'stroke_width_px', 'presets.line_width.bold', 'presets.line_width.bold'),
    ('line', 'line_width', 'stroke_width_px', 'presets.line_width.main', None),
    ('point', 'point_size', 'size_px', 'point_size.main', None),
    ('point', 'point_size', 'size_px', 'bold', 'presets.point_size.bold'),
])
def test_numeric_maps_keep_only_nonredundant_tokens(kind, section, key, target, expected):
    r = record(kind, obj_color=COLOR, line_thickness=5, line_type=0, line_opacity=255, point_size=5)
    patch = convert.resolve_ggb_appearance(r, {'import': {section: {'5': target}}}, native_type=kind)
    assert patch['overrides'].get(key) == expected
    assert patch['sources'][key] == 'table'


@pytest.mark.parametrize(('key', 'rule', 'expected'), [
    ('stroke', 'remap:{"#204060":"presets.color.custom"}', 'presets.color.custom'),
    ('stroke_width_px', 'remap:{5:"presets.line_width.bold"}', 'presets.line_width.bold'),
    ('stroke_width_px', 'remap:{5:"presets.line_width.main"}', None),
])
def test_remap_keeps_tokens_only_when_native_differs(key, rule, expected):
    r = record(obj_color=COLOR, line_thickness=5, line_type=0, line_opacity=255)
    style = {'presets': {'color': {'custom': '#596a7b'}}, 'import': {'policy': {key: rule}}}
    patch = convert.resolve_ggb_appearance(r, style, native_type='line')
    assert patch['overrides'].get(key) == expected
    assert patch['sources'][key] == 'policy'


@pytest.mark.parametrize(('section', 'expected_source'), [
    ({'colors': {'#204060': '#990000'}}, 'table'),
    ({'policy': {'stroke': 'remap:{"#204060":"#990000"}'}}, 'policy'),
])
def test_literal_stroke_targets_are_not_pinned(section, expected_source):
    r = record(obj_color=COLOR, line_thickness=5, line_type=0, line_opacity=255)
    patch = convert.resolve_ggb_appearance(r, {'import': section}, native_type='line')
    assert 'stroke' not in patch['overrides']
    assert patch['overrides']['stroke_opacity'] == 1
    assert patch['sources']['stroke'] == expected_source
    assert [(d['code'], d['key']) for d in patch['diagnostics']] == [('ggb_style_literal_color_omitted', 'stroke')]


def test_color_remap_miss_keeps_raw_color():
    r = record(obj_color=COLOR, line_thickness=5, line_type=0, line_opacity=255)
    style = {'import': {'policy': {'stroke': 'remap:{"#102030":"#990000"}'}}}
    patch = convert.resolve_ggb_appearance(r, style, native_type='line')
    assert patch['overrides']['stroke'] == '#204060'
    assert patch['diagnostics'] == []


@pytest.mark.parametrize(('style', 'source_background'), [
    ({'presets': {'color': {'background': '#ffeeaa'}}, 'rendering': {'background': '#abcdef'},
      'import': {'policy': {'stroke': 'presets.color.background'}}}, None),
    ({'import': {'policy': {'stroke': "const:'presets.color.background'"}}}, '#11ccaa'),
])
def test_token_must_resolve_to_the_classic_value_in_the_native_stack(style, source_background):
    compiled = convert.compile_ggb_appearance_style(style, source_background=source_background)
    patch = convert.resolve_ggb_appearance(record(), compiled, native_type='line')
    assert 'stroke' not in patch['overrides']
    assert patch['sources']['stroke'] == 'policy'
    assert [(d['code'], d['key']) for d in patch['diagnostics']] == [('ggb_style_projection', 'stroke')]


@pytest.mark.parametrize(('key', 'rule'), [('stroke', 'scale:2.5'), ('fill', 'quantize:[3,7]')])
def test_compiler_rejects_numeric_directives_on_color_input(key, rule):
    from animageo.style.schema import StyleSchemaError

    with pytest.raises(StyleSchemaError, match=rf'import\.policy\.{key}'):
        convert.compile_ggb_appearance_style({'import': {'policy': {key: rule}}})
