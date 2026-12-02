"""Generate a synthetic GGB-to-label fixture for Python and TS parity."""
from __future__ import annotations

from io import BytesIO
from types import SimpleNamespace
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZipInfo

_NAMESPACE = 'ce0ac305-7682-4581-80fc-f6d02f749d07'
_TYPES = ('point', 'segment', 'angle', 'polygon', 'conic', 'numeric', 'text')
_CAPTIONS = {
    'NameInsert': ('geogebra-caption', 'Point NameInsert'),
    'ValueInsert': ('geogebra-caption', 'ValueInsert: (1, 2) / 1 / 2 / 0'),
    'PercentPairs': ('geogebra-caption', r'\%\%n / \%\%v / \%q / PercentPairs'),
    'MixedTex': ('import-policy', r'Сумма $\frac{1}{2}$ и $b$'),
    'Undefined': ('geogebra-caption', 'angle ?'),
    'VectorComponents': ('geogebra-caption', '1/1/0'),
    'CyclicSource': ('import-policy', None),
}


def _source():
    root = ET.fromstring('''<geogebra format="5.0">
      <euclidianView><size width="800" height="600"/>
        <coordSystem xZero="400" yZero="300" scale="50" yscale="50"/>
      </euclidianView>
      <kernel><decimals val="1"/></kernel><construction/>
    </geogebra>''')
    body = root.find('construction')
    wanted = {}

    def add(kind, label, mode=0, caption=None, show=(True, True), wanted_label=True):
        node = ET.SubElement(body, 'element', type=kind, label=label)
        if show is not None:
            ET.SubElement(node, 'show', object=str(show[0]).lower(), label=str(show[1]).lower())
        ET.SubElement(node, 'labelMode', val=str(mode))
        if caption is not None:
            ET.SubElement(node, 'caption', val=caption)
        if wanted_label:
            wanted[label] = 'classic'
        return node

    def point(label, x, y, **kw):
        ET.SubElement(add('point', label, **kw), 'coords', x=str(x), y=str(y), z='1')

    def cmd(name, args, outputs):
        node = ET.SubElement(body, 'command', name=name)
        for tag, parts in (('input', args), ('output', outputs)):
            ET.SubElement(node, tag, {f'a{i}': part for i, part in enumerate(parts)})

    def geometry(kind, label, mode, caption):
        kw = {'mode': mode, 'caption': caption}
        if kind == 'point':
            point(label, 1, 2, **kw)
        elif kind == 'segment':
            cmd('Segment', ['A', 'B'], [label])
            add(kind, label, **kw)
        elif kind == 'angle':
            cmd('Angle', ['B', 'A', 'C'], [label])
            ET.SubElement(add(kind, label, **kw), 'value', val='0.7853981633974483')
        elif kind == 'polygon':
            sides = [label + letter for letter in 'abc']
            cmd('Polygon', ['A', 'B', 'C'], [label, *sides])
            add(kind, label, **kw)
            for s in sides:
                add('segment', s, show=(True, False), wanted_label=False)
        elif kind == 'conic':
            cmd('Circle', ['A', 'B'], [label])
            ET.SubElement(add(kind, label, **kw), 'matrix',
                          A0='1', A1='1', A2='-2', A3='0', A4='0', A5='0')
        elif kind == 'numeric':
            ET.SubElement(add(kind, label, **kw), 'value', val='1.41421356')
        elif kind == 'text':
            ET.SubElement(body, 'expression', label=label, exp='"message"')
            ET.SubElement(add(kind, label, **kw), 'startPoint', x='1', y='2', z='1')

    for label, x, y in (('A', 0, 0), ('B', 1, 1), ('C', 0, 2)):
        point(label, x, y, show=(True, False), wanted_label=False)
    for mode in range(10):
        for kind in _TYPES:
            geometry(kind, f'{kind}{mode}', mode, 'caption')
    point('MissingShow', 1, 2, show=None)
    point('HiddenLabel', 1, 2, show=(True, False))
    point('HiddenPoint', 1, 2, show=(False, True))
    point('DefaultCaption', 1, 2, mode=3)
    geometry('segment', 'NamedValue', 9, None)

    geometry('text', 'texSource', 0, None)
    expr = body.find("expression[@label='texSource']")
    expr.set('exp', r'"\[\beta\]"')
    source = body.find("element[@label='texSource']")
    ET.SubElement(source, 'isLaTeX', val='true')
    source.find('show').attrib.update(object='false', label='false')
    for index, (mode, ref) in enumerate(((3, 'texSource'), (9, 'texSource'), (3, 'missing'))):
        label = f'captionOwner{index}'
        geometry('segment', label, mode, 'fallback')
        ET.SubElement(body.find(f"element[@label='{label}']"), 'dynamicCaption', val=ref)

    for label, caption in (
        ('NameInsert', 'Point %n'), ('ValueInsert', '%n: %v / %x / %y / %z'),
        ('PercentPairs', '%%n / %%v / %q / %n'), ('MixedTex', r'Сумма $\frac{1}{2}$ и $b$'),
    ):
        point(label, 1, 2, mode=3, caption=caption)

    cmd('Angle', ['B', 'A', 'C'], ['Undefined'])
    ET.SubElement(add('angle', 'Undefined', 3, 'angle %v'), 'value', val='NaN')
    cmd('Vector', ['A', 'B'], ['VectorComponents'])
    ET.SubElement(add('vector', 'VectorComponents', 3, '%x/%y/%z'), 'coords', x='1', y='1', z='0')

    ET.SubElement(body, 'expression', label='cycleLeft', exp='"Left " + cycleRight')
    add('text', 'cycleLeft', show=(False, False), wanted_label=False)
    ET.SubElement(body, 'expression', label='cycleRight', exp='"Right " + cycleLeft')
    add('text', 'cycleRight', show=(False, False), wanted_label=False)
    ET.SubElement(add('point', 'CyclicSource', 3), 'coords', x='1', y='2', z='1')
    ET.SubElement(body.find("element[@label='CyclicSource']"), 'dynamicCaption', val='cycleLeft')
    wanted.update({label: ref for label, (ref, _) in _CAPTIONS.items()})
    return root, wanted


def build_import_fixture():
    from ...geo.construction import Construction, is_drawn
    from ...labels import resolve_label_text
    from ...parsers.ggb_parser import parse_constr
    from ...style.config import StyleConfig
    from ...style.resolver import resolve
    from ... import __version__
    from .. import from_ggb, resolve_paint

    root, wanted = _source()
    xml = ET.tostring(root, encoding='unicode')
    archive = BytesIO()
    with ZipFile(archive, 'w') as stream:
        stream.writestr(ZipInfo('geogebra.xml'), xml)
    classic = Construction()
    classic.ggb_decimals = 1
    parse_constr(classic, root.find('construction'))
    scene = SimpleNamespace(geo=classic, style_config=StyleConfig.load())
    doc, report = from_ggb(archive.getvalue(), id_namespace=_NAMESPACE)
    paint = resolve_paint(doc)['elements']

    def painted(element_id, frame):
        label = frame[element_id].get('label', {})
        shown = bool(label.get('shown'))
        return {'visible': shown, 'text': label.get('text') if shown else None}

    rows = []
    items = {e['ggb_name']: e for e in report['elements']}
    for name, reference in wanted.items():
        elem = classic.objectByName(classic.name_mapping[name])
        visible = (is_drawn(elem.data) and type(elem.data).__name__ != 'Text'
                   and bool(resolve(scene, elem, 'visible', default=True))
                   and resolve(scene, elem, 'label_visible', default=False) is True)
        before = {'visible': visible, 'text': resolve_label_text(scene, elem) if visible else None}
        eid, = items[name]['native_ids']
        result = painted(eid, paint)
        if reference == 'classic':
            assert before == result, (name, before, result)
        else:
            expected = _CAPTIONS[name][1]
            assert result == {'visible': expected is not None, 'text': expected}, (name, result)
        mode = doc['appearance'][eid]['label']['mode']
        warnings = [w['code'] for w in report['warnings'] if w.get('ggb_name') == name]
        rows.append({'name': name, 'elementId': eid, 'reference': reference,
                     'classic': before, 'native': {'mode': mode, **result}, 'warnings': warnings})
    inputs = {items['B']['native_ids'][0]: {'kind': 'point', 'value': [3., 0.]}}
    moved = resolve_paint(doc, inputs=inputs)['elements']
    moved_labels = []
    for name, expected in (('NamedValue', '$NamedValue = 3$'), ('VectorComponents', '1/1/0')):
        eid, = items[name]['native_ids']
        result = painted(eid, moved)
        assert result == {'visible': True, 'text': expected}, (name, result)
        moved_labels.append({'name': name, 'elementId': eid, **result})
    return {'format': 'animageo-ggb-label-parity/v1', 'id': 'ggb_import', 'generatedBy': f'animageo {__version__}',
            'sourceXml': xml, 'document': doc, 'labels': rows,
            'frames': [{'name': 'moved', 'inputs': inputs, 'labels': moved_labels}]}
