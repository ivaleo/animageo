"""Direct GeoGebra and classic-backed appearance are different import modes."""
from math import pi

import pytest

from animageo import native
from animageo.native.convert import resolve_ggb_appearance
from animageo.native.paint import style_type_of
from animageo.native.style_import_cases import write_style_import_ggb


@pytest.fixture
def imported(tmp_path):
    path = tmp_path / 'marks.ggb'
    write_style_import_ggb(path, fills=True)
    doc, report = native.from_ggb(path, id_namespace='f18e58a8-07a0-4b24-b68a-353f0311b347',
                                  style_input=True)
    return doc, {row['ggb_name']: row for row in report['elements']}


def project(doc, items, style):
    for row in items.values():
        eid, = row['native_ids']
        patch = resolve_ggb_appearance(row['ggb_style_input'], style, native_type=style_type_of(doc, eid))
        doc['appearance'].setdefault(eid, {}).setdefault('overrides', {}).update(patch['overrides'])
    paint = native.resolve_paint(doc, style_config=style)['elements']
    return {name: paint[row['native_ids'][0]] for name, row in items.items()}


def test_direct_report_keeps_exact_dash_and_uses_saved_angle_geometry(imported):
    _, rows = imported
    assert rows['L4']['ggb_style']['stroke_dash_pattern_px'] == [11.5, 4, 3.5, 4]
    assert rows['L0']['ggb_style']['stroke_dash_pattern_px'] == []
    marker = rows['corner']['ggb_style']
    assert marker['arc_size_px'] == 15
    assert marker['angle_range'] == 'reflex'
    assert marker['tick_count'] == 1
    assert marker['arrow_head'] == 'start'


def test_classic_patch_paints_the_saved_marker_and_leaves_the_square_on_its_angle(imported):
    doc, rows = imported
    style = {'defaults': {'angle': {'right_angle_size_px': 22}},
             'rendering': {'angle_marker_fit': {'enabled': True}},
             'overlay': {'angle_radius': {'enabled': True, 'apply_to_right': True,
                                         'min_px': 18, 'max_arm_fraction': 0},
                         'per_name': {'right': {'stroke': '#345678', 'stroke_opacity': 0.6}}}}
    painted = project(doc, rows, style)
    corner, square = painted['corner']['angle'], painted['right']['angle']
    assert corner['arcSizePx'] == 15
    assert corner['range'] == 'reflex'
    assert corner['shownSize'] == pytest.approx(3 * pi / 2)
    assert corner['arcRadiiPx'] == [18]
    assert corner['arrow']['head'] == 'start'
    assert square['right'] is True and square['rightSizePx'] == 18
    assert not any(e['type'] == 'mark' for e in doc['elements'].values())
    assert painted['right']['stroke']['color'] == '#345678'
    assert painted['right']['stroke']['opacity'] == 0.6
    assert painted['right']['stroke']['widthPx'] == 2.5
    assert painted['right']['fill']['color'] == '#204060'
    assert painted['right']['fill']['opacity'] == 0.1


@pytest.mark.parametrize('name', ['P0', 'S', 'corner'])
def test_solid_classic_types_do_not_report_an_unsupported_legacy_dash(imported, name):
    doc, rows = imported
    row = rows[name]
    record = {**row['ggb_style_input'], 'line_type': 20}
    patch = resolve_ggb_appearance(record, {'import': {'policy': {'stroke_dash_ratio': 'scale:0.03'}}},
                                   native_type=style_type_of(doc, row['native_ids'][0]))
    assert 'stroke_dash_ratio' not in patch['overrides']
    assert not any(d['key'] == 'stroke_dash_ratio' for d in patch['diagnostics'])


@pytest.mark.parametrize(('kind', 'code', 'flip', 'expected'), [
    ('segment', 0, False, {'tick_count': 0}),
    ('segment', 3, False, {'tick_count': 3}),
    ('segment', 4, False, {'tick_count': 0, 'parallel_count': 1}),
    ('segment', 6, False, {'tick_count': 0, 'parallel_count': 3}),
    ('angle', 0, False, {'tick_count': 1}),
    ('angle', 2, False, {'tick_count': 3}),
    ('angle', 3, False, {'tick_count': 1, 'arc_tick_count': 1}),
    ('angle', 5, False, {'tick_count': 1, 'arc_tick_count': 3}),
    ('angle', 6, False, {'tick_count': 1, 'arrow_head': 'end'}),
    ('angle', 6, True, {'tick_count': 1, 'arrow_head': 'start'}),
    ('angle', 7, False, {'tick_count': 1, 'arrow_head': 'start'}),
    ('angle', 7, True, {'tick_count': 1, 'arrow_head': 'end'}),
])
def test_classic_decoration_codes_project_to_the_owners_keys(kind, code, flip, expected):
    record = {'version': 1, 'name': 'g', 'elem_type': kind, 'classic_style_type': kind,
              'decoration_lines': code, 'decoration_flipped': flip}
    result = resolve_ggb_appearance(record, {}, native_type=kind)
    assert result['overrides'] == expected
    assert all(result['sources'][k] == 'ggb' for k in expected)


def test_mark_overlays_and_policy_keep_their_own_precedence(imported):
    _, rows = imported
    record = rows['corner']['ggb_style_input']
    style = {'import': {'policy': {'arc_size_px': 'scale:2', 'tick_count': 'const:3'}},
             'overlay': {'per_name': {'corner': {'angle_range': 'minor', 'arrow_head': 'both'}}}}
    patch = resolve_ggb_appearance(record, style, native_type='angle')
    assert patch['overrides']['arc_size_px'] == 30
    assert patch['sources']['arc_size_px'] == 'policy'
    assert patch['overrides']['angle_range'] == 'minor'
    assert patch['overrides']['arrow_head'] == 'both'
    assert patch['sources']['arrow_head'] == 'per_name'
    assert 'tick_count' not in patch['overrides']
    assert patch['sources']['tick_count'] == 'style'
    assert any(d['key'] == 'tick_count' and d['code'] == 'ggb_style_projection' for d in patch['diagnostics'])
    disabled = resolve_ggb_appearance(record, {'import': {'enabled': False}}, native_type='angle')
    assert not disabled['overrides']


@pytest.mark.parametrize(('name', 'style', 'pattern'), [
    ('L0', {'defaults': {'line': {'stroke_dash_ratio': 0.4}}}, [4, 6]),
    ('L2', {'rendering': {'dash_period_px': 20}}, [13, 7]),
    ('L2', {'overlay': {'per_name': {'L2': {'stroke_dash_pattern_px': [3, 5, 1, 5]}}}}, [3, 5, 1, 5]),
    ('L2', {'overlay': {'per_type': {'line': {'stroke_dash_pattern_px': []}}}}, None),
])
def test_classic_dash_precedence_and_zero_code(imported, name, style, pattern):
    doc, rows = imported
    painted = project(doc, rows, style)[name]
    dash = painted['stroke']['dash']
    actual = None if dash is None else dash.get('patternPx', [dash.get('onPx'), dash.get('offPx')])
    assert actual == pattern


@pytest.mark.parametrize('kind, code', [('angle', 8), ('segment', 7), ('angle', 999999)])
def test_unknown_saved_decorations_do_not_create_native_marks(kind, code):
    record = {'version': 1, 'name': 'g', 'elem_type': kind, 'classic_style_type': kind,
              'decoration_lines': code}
    patch = resolve_ggb_appearance(record, {}, native_type=kind)
    assert 'tick_count' not in patch['overrides']
    assert {'code': 'ggb_style_input_invalid', 'key': 'decoration_lines', 'name': 'g',
            'reason': 'unsupported decoration code'} in patch['diagnostics']


def test_count_policy_carries_the_integral_count_classic_draws(imported):
    doc, rows = imported
    row = rows['corner']
    style = {'import': {'policy': {'tick_count': 'scale:0.25'}}}
    patch = resolve_ggb_appearance(row['ggb_style_input'], style, native_type='angle')
    assert patch['overrides']['tick_count'] == 1
    assert patch['sources']['tick_count'] == 'policy'


def test_explicit_native_mark_keeps_its_color_separate_from_imported_angle(imported):
    from tests.native.conftest import DocBuilder

    doc, rows = imported
    angle = rows['right']['native_ids'][0]
    other = rows['corner']['native_ids'][0]
    builder = DocBuilder()
    builder.doc = doc
    builder.equal_angles('manual', angle, other, count=2)
    doc['appearance']['manual'] = {'overrides': {'stroke': '#9743a2'}}
    painted = project(doc, rows, {})['right']
    assert painted['angle']['right']
    assert painted['stroke']['color'] == '#204060'
    assert painted['fill']['color'] == '#204060'
    assert painted['decoration']['kind'] == 'square'
    assert painted['decoration']['color'] == '#9743a2'
    assert painted['decoration']['owner'] == 'manual'
