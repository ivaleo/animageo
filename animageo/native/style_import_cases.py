"""Synthetic GeoGebra inputs for the style import parity fixtures."""
from io import BytesIO
from xml.etree.ElementTree import Element, SubElement, tostring
from zipfile import ZipFile


def coincident_strokes_ggb(*, accent_last, hide_accent=False):
    root = Element('geogebra', format='5.0', app='geometry')
    view = SubElement(root, 'euclidianView')
    SubElement(view, 'size', width='400', height='320')
    SubElement(view, 'coordSystem', xZero='200', yZero='160', scale='50', yscale='50')
    construction = SubElement(root, 'construction')

    def obj(kind, label, visible):
        elem = SubElement(construction, 'element', type=kind, label=label)
        SubElement(elem, 'show', object='true' if visible else 'false', label='false')
        SubElement(elem, 'layer', val='0')
        return elem

    def command(name, args, outputs):
        node = SubElement(construction, 'command', name=name)
        for tag, labels in (('input', args), ('output', outputs)):
            SubElement(node, tag, {f'a{i}': label for i, label in enumerate(labels)})

    def stroke(kind, label, rgb, thickness, visible=True):
        elem = obj(kind, label, visible)
        SubElement(elem, 'objColor', dict(zip('rgb', map(str, rgb))), alpha='0')
        SubElement(elem, 'lineStyle', thickness=str(thickness), type='0', opacity='255')

    def polygon():
        command('Polygon', ('A', 'B', 'C'), ('triangle', 'edge', 'right', 'left'))
        stroke('polygon', 'triangle', (0, 0, 0), 0)
        stroke('segment', 'edge', (45, 75, 150), 8)
        stroke('segment', 'right', (0, 0, 0), 0, False)
        stroke('segment', 'left', (0, 0, 0), 0, False)

    def accent():
        command('Segment', ('B', 'A'), ('accent',))
        stroke('segment', 'accent', (196, 67, 40), 8, not hide_accent)

    for label, x, y in (('A', -2, 0), ('B', 2, 0), ('C', 0, 2)):
        SubElement(obj('point', label, False), 'coords', x=str(x), y=str(y), z='1')
    for make in ((polygon, accent) if accent_last else (accent, polygon)):
        make()
    buf = BytesIO()
    with ZipFile(buf, 'w') as archive:
        archive.writestr('geogebra.xml', tostring(root, encoding='utf-8'))
    return buf.getvalue()


STYLES = {
    'disabled': {'import': {'enabled': False, 'policy': {'size_px': 59}}},
    'faithful': {},
    'styled': {
        'overlay': {'per_type': {
            kind: {'stroke_width_px': 1.75} for kind in
            ('line', 'segment', 'polygon', 'circle', 'conic', 'arc', 'circlesector')
        }},
        'import': {'policy': {
            'size_px': 'const:8', 'font_size_px': 'const:18',
            'point_shape': 'circle', 'stroke_opacity': 'const:1',
            'stroke': '#314159', 'fill': '#527192', 'label_color': '#241815',
        }},
    },
    'mixed': {
        'overlay': {
            'per_type': {'point': {'size_px': 12}, 'line': {'stroke_width_px': 3}},
            'per_name': {'A': {'size_px': 14, 'fill': '#045678'},
                         'L1': {'stroke_width_px': 2.5, 'stroke_dash_ratio': 0},
                         'P0': {'fill': 'stroke'}, 'E': {'fill_opacity': 0}},
        },
    },
    'references': {
        'presets': {
            'color': {'custom': '#b94410'}, 'line_width': {'custom': 4.5},
            'point_size': {'custom': 11},
            'tick': {'custom': {'stroke': 'color.custom', 'stroke_width_px': 'line_width.custom'}},
        },
        'import': {
            'colors': {'#204060': 'color.custom'},
            'point_size': {'5': 'point_size.custom'},
            'line_width': {'7': 'line_width.custom'},
            'policy': {'label_color': 'color.custom'},
        },
        'overlay': {'per_type': {'segment': {'$include': 'tick.custom'}}},
    },
    'maps': {
        'import': {
            'colors': {'#204060': '#123456', '#204060 0.1': '#aa6699 0.4',
                       '#204060 0': '#7183ac 0.25', '#123456': '#a1b2c3',
                       '#204060 0.91': '#000102'},
            'point_size': {'5': 13, '10': 19},
            'line_width': {'5': 3, '2.5': 6, '3.5': 4},
        },
    },
    'policy': {
        'rendering': {'dash_period_px': 12},
        'import': {
            'point_size': {'5': 14}, 'line_width': {'5': 8},
            'policy': {'base': 'style_only', 'size_px': 'quantize:[3,7]',
                       'stroke_width_px': 'scale:0.5',
                       'stroke': 'remap:{"#204060":"#402060","#000001":"#c01234"}',
                       'stroke_dash_period_px': 'const:16', 'font_size_px': 'const:19',
                       'fill_opacity': 'remap:{0:0.2,0.1:0.35}'},
        },
    },
    'no_raw': {'import': {'policy': {'size_px': 'const:16', 'font_size_px': 25}}},
}
LAYOUTS = {
    'source': ({'source': 'ggb_view'}, {'size': [440, 320]}),
    'cropped': ({'source': 'rendered_bounds', 'padding': 14}, {'size': [720, 480]}),
}


def write_style_import_ggb(path, *, fills=False, marks=False):
    """Assemble a small construction that exercises every import channel."""
    root = Element('geogebra', format='5.0')
    SubElement(SubElement(root, 'gui'), 'font', size='16')
    view = SubElement(root, 'euclidianView')
    SubElement(view, 'size', width='440', height='320')
    SubElement(view, 'coordSystem', xZero='220', yZero='160', scale='46', yscale='46')
    SubElement(view, 'evSettings', axes='false', grid='false')
    c = SubElement(root, 'construction')

    def command(name, args, outputs):
        cmd = SubElement(c, 'command', name=name)
        for tag, values in [('input', args), ('output', outputs)]:
            SubElement(cmd, tag, {f'a{i}': v for i, v in enumerate(values)})

    def obj(kind, name, *, alpha=0, thickness=None, dash=0, opacity=None, mode=None):
        e = SubElement(c, 'element', type=kind, label=name)
        SubElement(e, 'show', object='true', label='true' if mode is not None else 'false')
        r, g, b = ('90', '56', '28') if name == 'L4' else ('32', '64', '96')
        SubElement(e, 'objColor', r=r, g=g, b=b, alpha=str(alpha))
        if thickness is not None:
            line = SubElement(e, 'lineStyle', thickness=str(thickness), type=str(dash))
            if opacity is not None:
                line.set('opacity', str(opacity))
        if mode is not None:
            SubElement(e, 'labelMode', val=str(mode))
            if mode in (3, 9):
                SubElement(e, 'caption', val='K')
        return e

    for name, x, y, code, mode in [
        ('A', -1, 0, 0, 0), ('B', 0, 0, 1, 2),
        ('C', 0, 1, 2, 3), ('D', 1, -1, 99, 9),
    ]:
        e = obj('point', name, mode=mode)
        SubElement(e, 'coords', x=str(x), y=str(y), z='1')
        SubElement(e, 'pointStyle', val=str(code))
        SubElement(e, 'pointSize', val='5')
        if name in ('A', 'C'):
            SubElement(e, 'labelOffset', x='3', y='-5')

    for i, (args, dash, opacity) in enumerate([
        (('A', 'B'), 0, None), (('A', 'C'), 10, 0), (('C', 'D'), 15, 153),
        (('B', 'D'), 20, None), (('A', 'D'), 30, 153),
    ]):
        name = f'L{i}'
        command('Line', args, [name])
        obj('line', name, thickness=5 if i < 3 else 7, dash=dash, opacity=opacity)

    for i, points in enumerate([('A', 'B', 'C'), ('A', 'B', 'D')]):
        name = f'P{i}'
        edges = [f's{i}{j}' for j in range(3)]
        command('Polygon', points, [name, *edges])
        obj('polygon', name, alpha=i * 0.1, thickness=5, dash=10, opacity=153)
        for edge in edges:
            obj('segment', edge, thickness=7, dash=30)
    command('Circle', ('B', 'C'), ['O'])
    obj('conic', 'O', alpha=0.1, thickness=5, dash=10)
    command('Ellipse', ('A', 'B', 'C'), ['E'])
    obj('conic', 'E', alpha=0.1, thickness=7, dash=15, opacity=153)
    command('CircleSector', ('B', 'D', 'C'), ['S'])
    obj('conicpart', 'S', alpha=0.1, thickness=7, dash=20)
    command('Angle', ('C', 'B', 'A'), ['corner'])
    angle = obj('angle', 'corner', alpha=0.1, thickness=5, opacity=153)
    SubElement(angle, 'arcSize', val='15')
    SubElement(angle, 'angleStyle', val='2')
    SubElement(angle, 'decoration', type='6')
    command('Angle', ('C', 'B', 'A'), ['right'])
    angle = obj('angle', 'right', alpha=0.1, thickness=5)
    SubElement(angle, 'arcSize', val='15')
    SubElement(angle, 'angleStyle', val='0')
    if marks:
        start = obj('point', 'R')
        SubElement(start, 'coords', x='-8', y='0', z='1')
        start.find('show').set('object', 'false')
        command('Ray', ('R', 'B'), ['markedRay'])
        obj('ray', 'markedRay', thickness=5, dash=10)
        command('Vector', ('A', 'C'), ['markedVector'])
        obj('vector', 'markedVector', thickness=5, dash=10)
        for code in range(1, 7):
            name = f'markedSegment{code}'
            command('Segment', ('A', 'C'), [name])
            segment = obj('segment', name, thickness=5, dash=30, opacity=153)
            SubElement(segment, 'decoration', type=str(code))
        for code in (1, 2, 3, 4, 5, 7):
            name = f'markedAngle{code}'
            command('Angle', ('A', 'B', 'D'), [name])
            angle = obj('angle', name, alpha=0.1, thickness=5, opacity=153)
            SubElement(angle, 'arcSize', val='26')
            SubElement(angle, 'angleStyle', val='1')
            SubElement(angle, 'decoration', type=str(code))
        for element in c.findall('element'):
            element.find('show').set('label', 'false')
        # A redundant 90-degree decoration tests that the marker is still
        # part of the original angle, not a second manual mark.
        SubElement(c.find("./element[@label='right']"), 'decoration', type='0')
    SubElement(c, 'expression', label='Note', exp='"Note"')
    note = obj('text', 'Note', thickness=None)
    if marks:
        note.find('show').set('object', 'false')
    SubElement(note, 'startPoint', x='1', y='1', z='1')
    SubElement(note, 'font', sizeM='1.25', size='2')
    if fills:
        command('CircleArc', ('B', 'D', 'C'), ['arc'])
        obj('conicpart', 'arc', alpha=0.1, thickness=3, opacity=153)
        SubElement(c, 'expression', label='f', exp='f: y = x^2/2', type='function')
        obj('function', 'f', alpha=0.7, thickness=3)
        # This fixture compares geometry paint only. No font renderer is needed.
        for element in c.findall('element'):
            element.find('show').set('label', 'false')
    with ZipFile(path, 'w') as archive:
        archive.writestr('geogebra.xml', tostring(root, encoding='utf-8'))
