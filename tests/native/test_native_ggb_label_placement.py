"""GeoGebra label positions, from source screen pixels to a live native view."""
from copy import deepcopy
from io import BytesIO
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZipInfo

import pytest

from animageo import native

NS = '07fe5c42-f438-426b-97cf-f5ebbc977418'
KINDS = {
    'A': 'point', 'B': 'point', 'C_1': 'point', 's': 'segment', 'l': 'line',
    'r': 'ray', 'v': 'vector', 'poly': 'polygon', 'c': 'circle',
    'e': 'conic', 'a': 'arc', 'q': 'sector', 'alpha': 'angle',
}
GOLDEN = Path(__file__).parent / 'import' / 'ggb_label_placement' / 'classic.json'
LEGACY = GOLDEN.with_name('import-default.sha256')
CASES = (
    (16, 45, 16, {'content': {'world_per_style_px': 1 / 45}}),
    (20, 75, 29, {'content': {'world_per_style_px': 1 / 30},
                   'export': {'size': {'width': 960, 'height': 560}}}),
)


def source(font=16, yscale=45, *, thickness=28):
    """Build fresh XML with named labels on each supported geometry family."""
    root = ET.Element('geogebra', format='5.0')
    ET.SubElement(ET.SubElement(root, 'gui'), 'font', size=str(font))
    view = ET.SubElement(root, 'euclidianView')
    ET.SubElement(view, 'size', width='720', height='420')
    ET.SubElement(view, 'coordSystem', xZero='360', yZero='210', scale='45', yscale=str(yscale))
    ET.SubElement(view, 'evSettings', axes='false', grid='false')
    construction = ET.SubElement(root, 'construction')

    def element(kind, name, offset=None, show=True):
        el = ET.SubElement(construction, 'element', type=kind, label=name)
        ET.SubElement(el, 'show', object='true', label=str(show).lower())
        ET.SubElement(el, 'labelMode', val='0')
        ET.SubElement(el, 'objColor', r='0', g='0', b='0', alpha='0')
        ET.SubElement(el, 'lineStyle', type='0', thickness=str(thickness if name == 'v' else 5))
        if offset is not None:
            ET.SubElement(el, 'labelOffset', x=str(offset[0]), y=str(offset[1]))
        return el

    def command(name, args, outputs):
        cmd = ET.SubElement(construction, 'command', name=name)
        for tag, names in (('input', args), ('output', outputs)):
            ET.SubElement(cmd, tag, {f'a{i}': n for i, n in enumerate(names)})

    def geometry(name, args, kind, output, offset=None):
        command(name, args, [output])
        return element(kind, output, offset)

    for name, x, y, size, offset in (
        ('A', -2, -1, 3, None), ('B', 2, -1, 5, (-1, 2)), ('C_1', -2, 3, 9, (-25, 30)),
        ('D', 0, 2, 5, None),
    ):
        point = element('point', name, offset, show=name != 'D')
        ET.SubElement(point, 'coords', x=str(x), y=str(y), z='1')
        ET.SubElement(point, 'pointSize', val=str(size))

    geometry('Segment', ['A', 'B'], 'segment', 's', (91, -15))
    geometry('Line', ['A', 'B'], 'line', 'l', (-12, 4))
    geometry('Ray', ['A', 'C_1'], 'ray', 'r', (-20, 103))
    vector = geometry('Vector', ['A', 'B'], 'vector', 'v', (12, -8))
    ET.SubElement(vector, 'coords', x='4', y='0', z='0')
    ET.SubElement(vector, 'startPoint', exp='A')
    command('Polygon', ['A', 'B', 'C_1'], ['poly', 'sa', 'sb', 'sc'])
    element('polygon', 'poly', (-30, -40))
    for label in ('sa', 'sb', 'sc'):
        element('segment', label, show=False)
    geometry('Circle', ['A', 'B'], 'conic', 'c', (-120, 21))
    geometry('Ellipse', ['A', 'B', 'D'], 'conic', 'e', (10, -20))
    geometry('CircleArc', ['A', 'B', 'C_1'], 'conicpart', 'a', (45, -32))
    geometry('CircleSector', ['A', 'B', 'C_1'], 'conicpart', 'q')
    angle = geometry('Angle', ['B', 'A', 'C_1'], 'angle', 'alpha', (-10, 10))
    ET.SubElement(angle, 'value', val='1.5707963267948966')

    buffer = BytesIO()
    with ZipFile(buffer, 'w') as archive:
        archive.writestr(ZipInfo('geogebra.xml'), ET.tostring(root, encoding='utf-8'))
    return buffer.getvalue()


def import_scene(data, **options):
    return native.from_ggb(data, name='labels.ggb', id_namespace=NS, **options)


def ids(report):
    return {entry['ggb_name']: entry['native_ids'][0]
            for entry in report['elements'] if entry['native_ids']}


def style(font):
    return {
        'rendering': {'label_anchor': 'BC'},
        'overlay': {'per_type': {kind: {'font_size_px': font}
                                 for kind in (*KINDS.values(), 'circlesector')}},
    }


def classic(data, font, layout, path, *, svg=None):
    from animageo import AnimaGeoScene
    from animageo import label_anchor
    from animageo.native.rendering import _label_node, _leaf_boxes

    path.write_bytes(data)
    scene = AnimaGeoScene()
    scene.loadGGB(str(path), style=style(font), generate_stubs=False, **layout)
    export = scene.style.export
    if svg is not None:
        scene.exportSVG(str(svg))
    result = {}
    nearest = label_anchor.nearest_point
    attached = []

    def record(*args):
        spot = nearest(*args)
        if spot is not None:
            attached.append(spot)
        return spot

    for name in KINDS:
        elem = scene.element(name)
        attached.clear()
        with patch.object(label_anchor, 'nearest_point', record):
            mob = scene.CreateMObject(elem, z_auto=True)
        label = _label_node(mob)
        assert label is not None, name
        box = _leaf_boxes(mob, labels=True)
        anchor = label._animageo_label_anchor
        result[name] = dict(
            spot=[round(float(v), 10) for v in (attached[0] if attached else anchor)],
            anchor=[round(float(v), 10) for v in anchor],
            box=[round(float(v), 10) for v in box],
        )
    return result, export


def test_default_wire_bytes():
    doc, report = import_scene(source())
    assert report['document_hash'] == native.content_hash(doc)
    assert report['registry'] == native.__registry_version__
    assert report['mapVersion'] == 12
    report['mapVersion'] = 11
    report['registry'] = '1.15'  # Registry recorded by LEGACY.
    # The optional paint rank belongs to the source-drawing contract, not
    # the legacy world-label wire shape checked by this snapshot.
    for element in doc['elements'].values():
        element.pop('paintOrder')
    report['document_hash'] = native.content_hash(doc)
    # The producing library version is informational and changes every release.
    report = {key: value for key, value in report.items() if key != 'library'}
    actual = json.dumps([doc, report], ensure_ascii=False, indent=2, allow_nan=False) + '\n'
    assert hashlib.sha256(actual.encode()).hexdigest() == LEGACY.read_text().strip()


@pytest.mark.parametrize('index', range(len(CASES)))
def test_classic_golden(tmp_path, index):
    pytest.importorskip('manim')
    source_font, sy, current_font, layout = CASES[index]
    got, export = classic(source(source_font, sy), current_font, layout, tmp_path / 'labels.ggb')
    assert export['ptUnit_ggb'] == 45
    expected = json.loads(GOLDEN.read_text())[index]
    assert set(got) == set(expected)
    for name in got:
        for key in got[name]:
            assert got[name][key] == pytest.approx(expected[name][key], abs=1e-8), (name, key)


def test_opt_in_import_and_validation():
    legacy, _ = import_scene(source(font=20, yscale=75))
    doc, report = import_scene(source(font=20, yscale=75), label_placement='ggb')
    named = ids(report)
    assert set(KINDS) <= set(named)
    labels = {name: doc['appearance'][named[name]]['label'] for name in KINDS}
    assert labels['A']['ggbPlacement'] == dict(version=1, offsetPx=[0, 0],
        sourceUnitPxPerWorld=45, sourceFontSizePx=20, sourcePointSizePx=3)
    assert labels['v']['ggbPlacement'] == dict(version=1, offsetPx=[12, 8],
        sourceUnitPxPerWorld=45, sourceFontSizePx=20, sourceLineThickness=28)
    assert labels['l']['ggbPlacement']['offsetPx'] == [-12, -4]
    assert all('offsetWorld' not in label for label in labels.values())
    assert legacy['appearance'][named['l']]['label']['offsetWorld'] == [-12 / 45, -4 / 75]
    assert native.validate(doc) == []
    with pytest.raises(ValueError, match='label_placement'):
        import_scene(source(), label_placement='unknown')


def test_cli_opt_in(tmp_path):
    ggb = tmp_path / 'labels.ggb'
    out = tmp_path / 'labels.json'
    ggb.write_bytes(source())
    subprocess.run([sys.executable, '-m', 'animageo.native', 'from-ggb', str(ggb),
                    '--label-placement', 'ggb', '--namespace', NS, '-o', str(out)],
                   check=True, capture_output=True)
    doc, _ = import_scene(source(), label_placement='ggb')
    assert json.loads(out.read_text()) == doc


@pytest.mark.parametrize('key,value', [
    ('version', True), ('version', 2), ('offsetPx', [0]), ('offsetPx', [0, float('inf')]),
    ('offsetPx', [False, 0]), ('sourceUnitPxPerWorld', 0), ('sourceFontSizePx', -1),
    ('sourcePointSizePx', -1), ('sourceLineThickness', float('nan')), ('sourceLineThickness', -1),
])
def test_bad_provenance_fields(key, value):
    doc, report = import_scene(source())
    eid = ids(report)['A']
    label = doc['appearance'][eid]['label']
    label['ggbPlacement'] = {'version': 1, 'offsetPx': [0, 0], 'sourceUnitPxPerWorld': 45, key: value}
    assert any(issue.code == 'schema' and ('/ggbPlacement/' + key) in issue.path
               for issue in native.validate(doc))


def _box_px(world, canvas):
    x0, y0, x1, y1 = world
    u, (ox, oy) = canvas['unit'], canvas['origin']
    return [ox + u * x0, oy - u * y1, ox + u * x1, oy - u * y0]


@pytest.mark.parametrize('index', range(len(CASES)))
def test_native_tex_matches_classic_and_svg(tmp_path, index):
    pytest.importorskip('manim')
    source_font, sy, current_font, options = CASES[index]
    doc, imported = import_scene(source(source_font, sy), label_placement='ggb')
    names = ids(imported)
    config = style(current_font)
    tex = native.layout_labels(doc, style_config=config, export_layout=options, backend='tex')
    svg = native.render(doc, style_config=config, export_layout=options, out=tmp_path / 'native.svg').report
    golden = json.loads(GOLDEN.read_text())[index]
    for name in KINDS:
        eid = names[name]
        expected = _box_px(golden[name]['box'], svg['canvas'])
        assert not tex[eid]['placed'] and not tex[eid]['locked']
        assert tex[eid]['box'] == pytest.approx(expected, abs=0.5), name
        reported = svg['elements'][eid]['label']
        assert reported['box'] == pytest.approx(tex[eid]['box'], abs=0.02), name
        u, (ox, oy) = svg['canvas']['unit'], svg['canvas']['origin']
        sx, sy = golden[name]['spot']
        assert tex[eid]['point'] == pytest.approx([ox + u * sx, oy - u * sy], abs=0.5), name
        assert reported['anchor'] == pytest.approx(tex[eid]['point'], abs=0.02), name


def test_manual_seat_and_solver_home_are_separate():
    config = style(29)
    config['overlay']['label_placement'] = {'respect_current_position': True}
    doc, report = import_scene(source(), label_placement='ggb')
    eid = ids(report)['v']
    layout = native.layout_labels(doc, style_config=config, place=False)
    paint = native.resolve_paint(doc, style_config=config)['elements'][eid]['label']
    from animageo.native.labels import build_document_label_task, solve_label_task

    task = build_document_label_task(doc, style_config=config)
    row = next(row for row in task['labels'] if row['id'] == eid)
    assert paint['anchor'] == layout[eid]['anchor'] == 'MC'
    assert paint['offsetWorld'] == pytest.approx(layout[eid]['offsetWorld'], abs=1e-6)
    assert 'centerWorld' not in row['manual']
    assert row['manual']['anchor'] is None
    assert row['manual']['offsetPx'] == [12, 8]
    assert row['hintPx'] is None
    placed = native.layout_labels(doc, style_config=config, place=True)
    assert placed[eid]['placed'] and not placed[eid]['locked']
    assert solve_label_task(task)[eid]['label_anchor'] == placed[eid]['anchor']
    first_pass = solve_label_task(task, checkpoints=True)['checkpoints'][0]
    assert first_pass['pass'] == 'hints'
    assert first_pass['labels'][ids(report)['A']]['currentCenter'] is None  # zero shift
    assert first_pass['labels'][ids(report)['B']]['currentCenter'] is None  # small nudge
    assert first_pass['labels'][eid]['currentCenter'] is not None
    config['overlay']['label_placement']['respect_current_position'] = False
    assert all('manual' not in row for row in build_document_label_task(doc, style_config=config)['labels'])


def test_world_edit_and_explicit_anchors_take_precedence():
    doc, report = import_scene(source(), label_placement='ggb')
    eid = ids(report)['C_1']
    config = style(16)
    from animageo.native.kernel.bridge import build_names

    name = build_names(doc['elements']).by_id[eid]
    manual = native.layout_labels(doc, style_config=config)[eid]
    assert manual['anchor'] == 'MC'
    for with_anchor in (
        {'overrides': {'label_anchor': 'TR'}},
        {'per_type': {'point': {'label_anchor': 'TR'}}},
        {'per_name': {name: {'label_anchor': 'TR'}}},
    ):
        anchored = deepcopy(doc)
        styled = deepcopy(config)
        if 'overrides' in with_anchor:
            anchored['appearance'][eid].update(with_anchor)
        else:
            styled['overlay'].update(with_anchor)
        actual = native.layout_labels(anchored, style_config=styled)[eid]
        assert actual['anchor'] == 'TR' and actual['box'] != manual['box']
    doc['appearance'][eid]['label']['offsetWorld'] = [0.25, -0.5]
    edited = native.layout_labels(doc, style_config=config, place=True)[eid]
    assert edited['locked'] and not edited['placed']
    assert edited['offsetWorld'] == [0.25, -0.5]


def _variants_xml(edit):
    with ZipFile(BytesIO(source(20, 75))) as archive:
        root = ET.fromstring(archive.read('geogebra.xml'))
    edit(root)
    buf = BytesIO()
    with ZipFile(buf, 'w') as archive:
        archive.writestr(ZipInfo('geogebra.xml'), ET.tostring(root))
    return buf.getvalue()


def _svg_agrees(doc, names, config, options, path, *, paint=True):
    pytest.importorskip('manim')
    tex = native.layout_labels(doc, style_config=config, export_layout=options, backend='tex')
    svg = native.render(doc, style_config=config, export_layout=options, out=path).report
    resolved = native.resolve_paint(doc, style_config=config, export_layout=options)['elements'] if paint else None
    u, (ox, oy) = svg['canvas']['unit'], svg['canvas']['origin']
    for eid in names:
        entry, rendered = tex[eid], svg['elements'][eid]['label']
        assert rendered['anchor'] == pytest.approx(entry['point'], abs=0.02)
        assert rendered['box'] == pytest.approx(entry['box'], abs=0.02)
        if resolved is not None:
            detail = resolved[eid]['label']
            sx, sy = detail['spotWorld']
            assert entry['point'] == pytest.approx([ox + u * sx, oy - u * sy], abs=0.08)
            assert detail['offsetWorld'] == pytest.approx(entry['offsetWorld'], abs=0.003)
    return tex, svg


@pytest.mark.parametrize('mode', ['ggb', 'anchor', 'world', 'auto'])
def test_arc_and_sector_spot_in_render_and_canvas(tmp_path, mode):
    doc, report = import_scene(source(), label_placement='ggb')
    config = style(16)
    config['overlay']['label_placement'] = {'enabled': mode == 'auto', 'respect_current_position': True}
    names = [ids(report)[name] for name in ('a', 'q')]
    for eid in names:
        if mode in ('anchor', 'world'):
            doc['appearance'][eid]['overrides'] = {'label_anchor': 'TR'}
        if mode == 'world':
            doc['appearance'][eid]['label']['offsetWorld'] = [0.25, -0.5]
    options = {'content': {'world_per_style_px': 1 / 30}}
    tex, svg = _svg_agrees(doc, names, config, options, tmp_path / 'arc.svg', paint=mode != 'auto')
    assert all(tex[eid]['placed'] == (mode == 'auto') for eid in names)
    if mode == 'auto':
        from animageo.native.labels import build_document_label_task, solve_label_task

        task = build_document_label_task(doc, style_config=config, export_layout=options, backend='tex')
        solved = solve_label_task(task)
        u, (ox, oy) = svg['canvas']['unit'], svg['canvas']['origin']
        for eid in names:
            row = next(r for r in task['labels'] if r['id'] == eid)
            target = [a + off / task['style']['ptUnit_ggb']
                      for a, off in zip(row['anchor'], solved[eid]['offset_ggb'])]
            x, y = tex[eid]['point']
            dx, dy = tex[eid]['offsetWorld']
            assert [(x - ox) / u + dx, (oy - y) / u + dy] == pytest.approx(target, abs=0.001 / u)


def test_solver_lock_does_not_change_source_seat(tmp_path):
    from animageo.native.labels import build_document_label_task

    doc, report = import_scene(source(), label_placement='ggb')
    eid = ids(report)['A']
    config = style(16)
    plain = native.layout_labels(doc, style_config=config)[eid]
    config['overlay']['per_type']['point']['label_placement_locked'] = True
    config['overlay']['label_placement'] = {'enabled': True, 'respect_current_position': True}
    for pinned in (False, True):
        if pinned:
            doc['appearance'][eid]['label']['offsetWorld'] = [0.25, -0.5]
        layout, _ = _svg_agrees(doc, [eid], config, {}, tmp_path / 'lock.svg')
        got = layout[eid]
        assert got['locked'] and not got['placed']
        assert eid not in {row['id'] for row in build_document_label_task(doc, style_config=config)['labels']}
        if pinned:
            assert got['offsetWorld'] == [0.25, -0.5] and got['anchor'] == 'BC'
        else:
            assert got['box'] == pytest.approx(plain['box'], abs=0.08)
            assert got['anchor'] == 'MC'


def test_style_anchor_and_offset_beat_source_offset(tmp_path):
    from animageo.native.labels import build_document_label_task

    doc, report = import_scene(source(20, 75), label_placement='ggb')
    config = style(29)
    eid = ids(report)['A']
    config['overlay']['per_type']['point'].update(label_anchor='TR', label_offset_px=[50, 40])
    config['overlay']['label_placement'] = {'respect_current_position': True}
    view = {'content': {'world_per_style_px': 1 / 30}}
    layout, _ = _svg_agrees(doc, [eid], config, view, tmp_path / 'offset.svg')
    assert layout[eid]['offsetWorld'] == pytest.approx([50 / 45, 40 / 45 + 5 / 30])
    task = build_document_label_task(doc, style_config=config, export_layout=view)
    row = next(row for row in task['labels'] if row['id'] == eid)
    assert row['manual']['offsetPx'] == [50, 40]
    assert row['manual']['anchor'] == 'TR'
    assert row['manual']['sourceUnitPxPerWorld'] == 45
    doc['appearance'][eid]['label']['offsetWorld'] = [0.25, -0.5]
    layout, _ = _svg_agrees(doc, [eid], config, view, tmp_path / 'offset.svg')
    assert layout[eid]['offsetWorld'] == [0.25, -0.5]


@pytest.mark.parametrize('axes', [45, 75])
def test_classic_and_native_solver_hints(tmp_path, axes):
    pytest.importorskip('manim')
    from animageo import AnimaGeoScene
    from animageo.native.labels import build_document_label_task, build_label_task, solve_label_task

    data = source(20, axes)
    doc, report = import_scene(data, label_placement='ggb')
    config = style(29)
    config['overlay']['per_type']['point']['size_px'] = 10
    cfg = {'respect_current_position': True}
    config['overlay']['label_placement'] = cfg
    options = {'content': {'world_per_style_px': 1 / 45}}
    path = tmp_path / 'matrix.ggb'
    path.write_bytes(data)
    scene = AnimaGeoScene()
    scene.loadGGB(str(path), style=config, generate_stubs=False, **options)
    # Native import uses the applet's per-axis world bounds. Compare solver
    # inputs at the same camera bounds, since a line/ray seat follows the view.
    export = scene.style.export
    u, x, y = (export[k] for k in ('ptUnit', 'ptXZero', 'ptYZero'))
    doc['viewDefaults']['bounds'] = [-x / u, (y - export['ptHeight']) / u,
                                     (export['ptWidth'] - x) / u, y / u]
    a = build_label_task(scene, cfg)
    b = build_document_label_task(doc, style_config=config, export_layout=options, backend='tex')
    classic_hints, native_hints = (solve_label_task(task, checkpoints=True)['checkpoints'][0]['labels']
                                   for task in (a, b))
    for name in KINDS:
        aa, bb = classic_hints[name], native_hints[ids(report)[name]]
        assert aa['preferredDirectionIndex'] == bb['preferredDirectionIndex'], name
        for key in ('currentCenter', 'fixedCenter'):
            if aa[key] is None:
                assert bb[key] is None, (name, key)
            else:
                assert bb[key] == pytest.approx(aa[key], abs=0.5 / 45), (name, key)


@pytest.mark.parametrize('key,value', [
    ('offsetPx', [1e155, 0]), ('offsetPx', [1e308, 1e308]),
    ('sourceFontSizePx', 5e-324), ('sourceUnitPxPerWorld', 5e-324),
    ('sourceLineThickness', 1e308), ('sourcePointSizePx', 1e308),
])
def test_out_of_range_provenance_never_reaches_arithmetic(key, value):
    from animageo.native.document import LoadError

    doc, report = import_scene(source(), label_placement='ggb')
    target = doc['appearance'][ids(report)['s']]['label']['ggbPlacement']
    target[key] = value
    assert any(('/ggbPlacement/' + key) in i.path for i in native.validate(doc))
    for place in (True, False):
        with pytest.raises(LoadError, match=key):
            native.layout_labels(doc, place=place)


def test_provenance_bounds_are_inclusive_and_finite_in_json():
    doc, report = import_scene(source(), label_placement='ggb')
    target = doc['appearance'][ids(report)['v']]['label']['ggbPlacement']
    target.update(offsetPx=[1e6, -1e6], sourceFontSizePx=1e-6, sourceUnitPxPerWorld=1e-6,
                  sourceLineThickness=1e4)
    assert native.validate(doc) == []
    config = {'overlay': {'label_placement': {'respect_current_position': True}}}
    for place in (True, False):
        result = native.layout_labels(doc, place=place, style_config=config)
        json.dumps(result, allow_nan=False)
    json.dumps(native.resolve_paint(doc), allow_nan=False)


def test_opt_in_text_offset_and_unsupported_function_label(tmp_path):
    pytest.importorskip('manim')
    from animageo import AnimaGeoScene
    from animageo.native.rendering import _leaf_boxes

    def edit(root):
        c = root.find('construction')
        ET.SubElement(c, 'expression', label='f', exp='x^2', type='function')
        f = ET.SubElement(c, 'element', type='function', label='f')
        ET.SubElement(f, 'show', object='true', label='true')
        ET.SubElement(f, 'labelOffset', x='90', y='75')
        ET.SubElement(c, 'expression', label='T', exp='"hello"')
        text = ET.SubElement(c, 'element', type='text', label='T')
        ET.SubElement(text, 'show', object='true', label='false')
        ET.SubElement(text, 'startPoint', x='-1', y='1', z='1')
        ET.SubElement(text, 'labelOffset', x='90', y='75')

    data = _variants_xml(edit)
    doc, report = import_scene(data, label_placement='ggb')
    names = ids(report)
    view = {'content': {'world_per_style_px': 1 / 45}}
    config = style(20)
    ggb = tmp_path / 'text.ggb'
    ggb.write_bytes(data)
    scene = AnimaGeoScene()
    scene.loadGGB(str(ggb), style=config, generate_stubs=False, **view)
    rendered = native.render(doc, style_config=config, export_layout=view, out=tmp_path / 'text.svg').report
    bounds = _leaf_boxes(scene.mobject(scene.element('T').name), labels=False)
    assert doc['appearance'][names['T']]['label']['offsetWorld'] == [2, -75 / 45]
    assert rendered['elements'][names['T']]['box'][:2] == pytest.approx(_box_px(bounds, rendered['canvas'])[:2],
                                                                       abs=0.05)
    assert rendered['elements'][names['f']]['label'] is None
    assert not native.resolve_paint(doc)['elements'][names['f']].get('label', {}).get('shown')
    assert names['f'] not in native.layout_labels(doc)
    assert any(w['ggb_name'] == 'f' and w['code'] == 'label_type_unsupported' for w in report['warnings'])


def test_offset_warning_uses_selected_view_scale():
    def edit(root):
        root.find('euclidianView/coordSystem').set('yscale', '0')

    data = _variants_xml(edit)
    for mode, dropped in (('world', True), ('ggb', False)):
        _, report = import_scene(data, label_placement=mode)
        assert any(w['code'] == 'label_offset_dropped' and w['ggb_name'] == 'B'
                   for w in report['warnings']) == dropped
