"""``from_ggb``: a ``.ggb`` file → document + ``import_report.v1`` (plan L5 §3.5).

A ``.ggb`` is untrusted input (plan §7): the limits are checked before any
parsing (zip entries ≤ 50, unpacked ≤ 50 MB, ``geogebra.xml`` ≤ 10 MB and
read no further than that, objects ≤ 3000, XML depth ≤ 64), a ``<!DOCTYPE``
or ``<!ENTITY`` refuses the file (``ggb_invalid``, decision 10), nothing is
extracted to disk and scripts are never run. The opt-in button reader
can extract a numeric action from a single supported GGBScript command.
A refusal is :class:`ImportRefused` ``(code, detail)``.

The XML is scanned once: every ``<element>`` gives its label, type, the
command that produced it, style, value, layer and visibility; global
features go to ``dropped``. The construction is parsed by the classic
``ggb_parser.parse_constr`` on the scanned tree and translated by
:func:`~.construction.translate` with keys ``ggb:<label>``; every
``<element>`` of the XML is exactly one entry of the report.
"""
from __future__ import annotations

import hashlib
import io
import lzma
import math
import re
import sys
import zipfile
import zlib
from dataclasses import dataclass, field
from xml.etree import ElementTree

__all__ = ['ImportRefused', 'LIMITS', 'GgbFile', 'read_ggb', 'scan', 'DEFAULT_JS', 'COMMAND_SYNONYMS',
           'canonical_commands']

LIMITS = {
    'file_bytes': 20 * 1024 * 1024,
    'entries': 50,
    'unpacked_bytes': 50 * 1024 * 1024,
    'xml_bytes': 10 * 1024 * 1024,
    'objects': 3000,
    'depth': 64,
    'label_chars': 200,
}

# What a damaged archive raises while an entry is read: a bad header or
# CRC, an unknown or encrypted method, a broken deflate, bzip2 or lzma stream.
_ZIP_ERRORS = (zipfile.BadZipFile, zipfile.LargeZipFile, ValueError, OSError, RuntimeError, EOFError,
               NotImplementedError, zlib.error, lzma.LZMAError, OverflowError, KeyError, IndexError)

# What GeoGebra writes into geogebra_javascript.js when there is no script.
DEFAULT_JS = re.compile(rb'^\s*function\s+ggbOnInit\s*\(\s*\)\s*\{\s*\}\s*$')

TYPES_3D = frozenset({'point3d', 'vector3d', 'segment3d', 'line3d', 'ray3d', 'polygon3d', 'conic3d', 'plane3d',
                      'plane', 'quadric', 'quadricpart', 'quadriclimited', 'polyhedron', 'net', 'surfacecartesian',
                      'surfacecartesian3d', 'implicitsurface', 'curvecartesian3d', 'spacecurve', 'conicpart3d',
                      'polyline3d', 'axis3d'})
TYPES_UI = frozenset({'button', 'textfield', 'boolean', 'dropdown'})
TYPES_FORMULA = frozenset({'function', 'functionnvar', 'implicitpoly', 'curvecartesian', 'inequality',
                           'interval', 'implicitcurve'})
COMMANDS_3D = frozenset({'Sphere', 'Plane', 'Pyramid', 'Prism', 'Cube', 'Cone', 'Cylinder', 'Tetrahedron',
                         'Octahedron', 'Dodecahedron', 'Icosahedron', 'Net', 'Surface', 'PerpendicularPlane',
                         'PlaneBisector', 'Point3D'})
PLACEABLE = ('point', 'segment', 'polygon', 'text')
_PLANE_FIGURES = frozenset({'point', 'line', 'segment', 'ray', 'vector', 'polygon', 'circle', 'conic',
                            'conicpart', 'arc', 'sector', 'circlesegment'})
# a name of a command of the interface of GeoGebra → the internal name its XML has and the classic parser
# knows (1.10.0a3): GeoGebra itself writes the internal one, a hand-made file may not
COMMAND_SYNONYMS = {'AngleBisector': 'AngularBisector'}


class ImportRefused(Exception):
    """The file is refused before parsing: ``code`` — ``import_too_large``,
    ``import_not_ggb``, ``import_too_many_objects`` or ``ggb_invalid``."""

    def __init__(self, code: str, detail: str = ''):
        super().__init__(f'{code}: {detail}' if detail else code)
        self.code = code
        self.detail = detail[:500]


@dataclass
class GgbFile:
    name: str
    size: int
    sha256: str
    xml: bytes
    macro_xml: bytes | None = None
    javascript: bytes | None = None
    entries: list = field(default_factory=list)
    archive: bytes | None = field(default=None, repr=False)


def _limits(limits):
    out = dict(LIMITS)
    out.update(limits or {})
    return out


def _bounded_read(zf, info, cap: int) -> bytes:
    with zf.open(info) as fh:
        data = fh.read(cap + 1)
    if len(data) > cap:
        raise ImportRefused('import_too_large', f'{info.filename} больше {cap} байт')
    return data


def read_ggb(path_or_bytes, *, name: str | None = None, limits=None, retain_archive=False) -> GgbFile:
    """The parts of a ``.ggb`` the import reads, within the limits."""
    lim = _limits(limits)
    if isinstance(path_or_bytes, (bytes, bytearray, memoryview)):
        raw = bytes(path_or_bytes)
        if len(raw) > lim['file_bytes']:
            raise ImportRefused('import_too_large', f'файл больше {lim["file_bytes"]} байт')
        name = name or 'file.ggb'
    else:
        import os
        path = os.fspath(path_or_bytes)
        size = os.path.getsize(path)
        if size > lim['file_bytes']:
            raise ImportRefused('import_too_large', f'файл больше {lim["file_bytes"]} байт')
        with open(path, 'rb') as fh:
            raw = fh.read(lim['file_bytes'] + 1)
        name = name or os.path.basename(path)
    sha = hashlib.sha256(raw).hexdigest()
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw))
        infos = zf.infolist()
    except _ZIP_ERRORS as exc:
        raise ImportRefused('import_not_ggb', f'не zip-архив: {exc}') from None
    if len(infos) > lim['entries']:
        raise ImportRefused('import_too_large', f'записей в архиве {len(infos)} > {lim["entries"]}')
    total = sum(max(0, int(i.file_size)) for i in infos)
    if total > lim['unpacked_bytes']:
        raise ImportRefused('import_too_large', f'распакованно {total} байт > {lim["unpacked_bytes"]}')
    by_name = {i.filename: i for i in infos}
    xml_info = by_name.get('geogebra.xml')
    if xml_info is None:
        raise ImportRefused('import_not_ggb', 'нет geogebra.xml')
    if xml_info.file_size > lim['xml_bytes']:
        raise ImportRefused('import_too_large', f'geogebra.xml больше {lim["xml_bytes"]} байт')
    try:
        xml = _bounded_read(zf, xml_info, lim['xml_bytes'])
        macro = by_name.get('geogebra_macro.xml')
        macro_xml = _bounded_read(zf, macro, lim['xml_bytes']) if macro is not None else None
        js = by_name.get('geogebra_javascript.js')
        javascript = _bounded_read(zf, js, lim['xml_bytes']) if js is not None else None
    except ImportRefused:
        raise
    except _ZIP_ERRORS as exc:
        raise ImportRefused('import_not_ggb', f'архив повреждён: {exc}') from None
    return GgbFile(name=name, size=len(raw), sha256=sha, xml=xml, macro_xml=macro_xml, javascript=javascript,
                   entries=[i.filename for i in infos], archive=raw if retain_archive else None)


_DTD = re.compile(rb'<!\s*(DOCTYPE|ENTITY)', re.IGNORECASE)


class _NoDoctype(ElementTree.TreeBuilder):
    """The tree builder of :func:`parse_xml`: a document type declaration
    stops the parser as soon as it starts — before its entities are declared
    or any external part is looked up, whatever the encoding (the byte check
    sees only an ASCII-compatible ``<!DOCTYPE``)."""

    def doctype(self, name, pubid, system):
        raise ImportRefused('ggb_invalid', 'XML с DOCTYPE или ENTITY')


def parse_xml(data: bytes, *, depth: int = 64):
    """The root of a GGB XML document; DTD and entities refuse it."""
    if _DTD.search(data):
        raise ImportRefused('ggb_invalid', 'XML с DOCTYPE или ENTITY')
    try:
        parser = ElementTree.XMLParser(target=_NoDoctype())
        parser.feed(data)
        root = parser.close()
    except ImportRefused:
        raise
    except (ElementTree.ParseError, ValueError, LookupError, UnicodeError) as exc:
        # ValueError: an encoding expat does not take ("multi-byte encodings are not supported")
        raise ImportRefused('ggb_invalid', f'XML не разбирается: {exc}') from None
    stack = [(root, 1)]
    while stack:
        node, d = stack.pop()
        if d > depth:
            raise ImportRefused('ggb_invalid', f'вложенность XML больше {depth}')
        stack.extend((child, d + 1) for child in node)
    return root


def output_ordinals(node):
    """Sparse zero-based XML output slots, including oversize rejections.

    A slot beyond the platform's maximum sequence length cannot refer to
    an output. Keep it out of range for each command's capacity check
    without converting an unbounded string or compacting the slots.
    """
    result = {}
    for attr in node.attrib:
        digits = attr[1:]
        if attr.startswith('a') and digits.isascii() and digits.isdigit():
            digits = digits.lstrip('0') or '0'
            result[attr] = int(digits) if len(digits) <= len(str(sys.maxsize)) else sys.maxsize
    return result


def command_arguments(node):
    """Return inputs in ordinal order, or ``None`` for a malformed index set."""
    attrs = node.attrib if node is not None else {}
    keys = [f'a{i}' for i in range(len(attrs))]
    if not all(key in attrs for key in keys):
        return None
    return [attrs[key] for key in keys]


def canonical_commands(root) -> None:
    """Rename in place every ``<command>`` of :data:`COMMAND_SYNONYMS` in the
    parsed XML (``geogebra.xml`` or ``geogebra_macro.xml``) — the import only;
    the classic ``loadGGB`` reads the file as it is. A bare ``pi`` (``π``)
    argument becomes its number literal. Reorder valid inputs for the
    classic parser, which reads attributes in their insertion order."""
    for node in root.iter('command'):
        name = node.attrib.get('name')
        if name in COMMAND_SYNONYMS:
            node.attrib['name'] = COMMAND_SYNONYMS[name]
        inp = node.find('input')
        if inp is not None:
            args = command_arguments(inp)
            if args is not None:
                inp.attrib = {f'a{i}': repr(math.pi) if arg in ('pi', 'π') else arg for i, arg in enumerate(args)}


def _float(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _slider_number(text, kind):
    """Bare angle settings are radians. A degree suffix is literal-only."""
    if kind == 'angle' and (value := text.strip()).endswith('°'):
        from .ggb_expr import MAX_CHARS, REAL_LITERAL
        literal = value[:-1]
        if len(literal) > MAX_CHARS or not re.fullmatch(REAL_LITERAL, literal):
            return None
        degrees = _float(literal.replace('−', '-'))
        return math.radians(degrees) if degrees is not None else None
    return _float(text)


def _bool(v):
    return None if v is None else v == 'true'


def _empty_figure_handlers(info, scripts):
    """GeoGebra sometimes serializes unset click and update handlers."""
    if info['type'] not in _PLANE_FIGURES or info.get('is3d'):
        return False
    return all(s.tag == 'ggbscript' and s.attrib and s.attrib.keys() <= {'val', 'onUpdate'}
               and not any(s.attrib.values()) and not s.text and not len(s) and not (s.tail or '').strip()
               for s in scripts)


def scan(root, *, live_controls=False) -> dict:
    """``{elements: [info], dropped: {kind: [labels]}, view, app, version,
    decimals, font_size_px, outputs: [labels], duplicates: [labels]}`` of the GGB XML root
    (``outputs`` — the labels commands and expressions define, with an
    ``<element>`` or not; ``duplicates`` — the labels defined twice: a second
    ``<element>``, expression or command output, the first one stands)."""
    constr = root.find('construction')
    if constr is None:
        raise ImportRefused('import_not_ggb', 'нет <construction>')
    elements = []
    producer: dict = {}         # label → (command name, inputs, positioned text, paint position)
    dropped: dict = {}
    seen_labels = set()
    duplicates: list = []

    def duplicate(label):
        if label not in duplicates:
            duplicates.append(label)

    def drop(kind, label=None):
        dropped.setdefault(kind, [])
        if label is not None and label not in dropped[kind]:
            dropped[kind].append(label)
        elif label is None:
            dropped[kind].append(None)

    for pos, node in enumerate(constr):
        tag = node.tag
        if tag == 'command':
            name = node.attrib.get('name', '')
            inp = node.find('input')
            out = node.find('output')
            inputs = command_arguments(inp)
            positioned_text = (name == 'Text' and inputs is not None and len(inputs) == 2
                               and out is not None and set(out.attrib) == {'a0'})
            for attr, label in (out.attrib.items() if out is not None else ()):
                if label:
                    # a label defined twice (a damaged file): the first definition stands, as in the translator
                    if label in producer:
                        duplicate(label)
                    slot = attr[1:] if attr.startswith('a') and attr[1:].isascii() and attr[1:].isdigit() else ''
                    # Length then lexical order compares decimal ordinals without an integer size limit.
                    slot = slot.lstrip('0')
                    producer.setdefault(label, (name, inputs, positioned_text, (pos, len(slot), slot)))
        elif tag == 'expression':
            label = node.attrib.get('label')
            if label:
                if label in producer:
                    duplicate(label)
                producer.setdefault(label, ('Expression', [node.attrib.get('exp', '')], False, (pos, 0, '')))
        elif tag == 'cascell':
            drop('cas')
        elif tag == 'element':
            label = node.attrib.get('label')
            if label in seen_labels:
                duplicate(label)
            if not label or label in seen_labels:
                continue
            seen_labels.add(label)
            type_ = node.attrib.get('type', '')
            info = {'label': label, 'type': type_, 'order': pos, 'paint_position': (pos, 0, '')}
            if type_ in _PLANE_FIGURES and any(item.get('val') == 'true' for item in node.findall('fixed')):
                info['fixed'] = True
            if type_ in ('arc', 'conicpart', 'ray'):
                outlying = node.find('outlyingIntersections')
                if outlying is not None:
                    info['outlying_intersections'] = outlying.get('val') != 'false'
            prod = producer.get(label)
            if prod is not None:
                info['command'] = prod[0]
                info['inputs'] = prod[1] or []
                info['paint_position'] = prod[3]
                if prod[1] is None:
                    info['invalid_inputs'] = True
                if prod[2]:
                    info['positioned_text'] = True
            show = node.find('show')
            if show is not None:
                info['show_object'] = _bool(show.attrib.get('object'))
                info['show_label'] = _bool(show.attrib.get('label'))
            lm = node.find('labelMode')
            if lm is not None:
                mode = lm.get('val', '')
                match = re.fullmatch(r'(-?)0*([0-9]{1,9})', mode)
                if match:
                    info['label_mode'] = int(match[1]+match[2])
                else:
                    info['label_mode_invalid'] = True
            offset = node.find('labelOffset')
            if offset is not None:
                info['label_offset'] = [_float(offset.attrib.get(k)) for k in ('x', 'y')]
            dynamic_caption = node.find('dynamicCaption')
            if dynamic_caption is not None:
                info['dynamic_caption'] = dynamic_caption.attrib.get('val', '')
            cap = node.find('caption')
            if cap is not None:
                info['caption'] = cap.attrib.get('val', '')
            col = node.find('objColor')
            if col is not None:
                try:
                    info['color'] = {'rgb': [int(col.attrib['r']), int(col.attrib['g']), int(col.attrib['b'])],
                                     'alpha': _float(col.attrib.get('alpha', '0')) or 0.0}
                    # Preserve alpha presence for the versioned raw style record.
                    info['style_alpha'] = _float(col.get('alpha'))
                except (KeyError, ValueError):
                    pass
            ls = node.find('lineStyle')
            if ls is not None:
                if type_ == 'penstroke':
                    try:
                        line_type = int(ls.get('type', '0'))
                    except ValueError:
                        line_type = None
                else:
                    line_type = int(_float(ls.get('type')) or 0)
                info['line_style'] = {'thickness': _float(ls.get('thickness')), 'type': line_type}
                if type_ != 'penstroke' or 'opacity' in ls.attrib:
                    info['line_style']['opacity'] = _float(ls.get('opacity'))
                info['style_line_type'] = _float(ls.get('type'))
                if 'opacity' in ls.attrib:
                    info['style_line_opacity'] = _float(ls.get('opacity'))
            arc_size = node.find('arcSize')
            if type_ == 'angle' and arc_size is not None:
                info['arc_size'] = _float(arc_size.get('val'))
            text_font = node.find('font')
            if type_ == 'text' and text_font is not None:
                size_m = _float(text_font.get('sizeM', '1'))
                delta = _float(text_font.get('size', '0'))
                info['text_font_size_px'] = None if size_m is None or delta is None else 16.0 * size_m + delta
            for key, tagname in (('point_size', 'pointSize'), ('point_style', 'pointStyle'),
                                 ('decoration', 'decoration'), ('angle_style', 'angleStyle')):
                sub = node.find(tagname)
                if sub is not None:
                    v = _float(sub.attrib.get('val', sub.attrib.get('type')))
                    if v is not None and (key != 'angle_style' or v.is_integer()):
                        info[key] = int(v) if key != 'point_size' else v
            layer = node.find('layer')
            if layer is not None:
                level = _float(layer.attrib.get('val'))
                if level is None or level not in range(10):
                    info['layer_invalid'] = layer.attrib.get('val', '')[:80]
                    drop('layers', label)
                elif level:
                    info['layer'] = int(level)
            coords = node.find('coords')
            if coords is not None:
                c = {k: _float(v) for k, v in coords.attrib.items()}
                info['coords'] = c
                if 'w' in c:
                    info['is3d'] = True
            value = node.find('value')
            if value is not None:
                saved = value.attrib.get('val')
                if type_ == 'boolean' and saved in ('true', 'false'):
                    info['boolean_value'] = saved == 'true'
                info['value'] = _float(saved)
                if saved is not None and saved.strip().lower() == 'nan':
                    info['value_undefined'] = True
            matrix = node.find('matrix')
            if matrix is not None:
                entries = [matrix.attrib.get(f'A{i}') for i in range(6)]
                info['matrix'] = [_float(v) for v in entries]
                if all(v is not None and v.strip().lower() == 'nan' for v in entries):
                    info['matrix_undefined'] = True
            slider = node.find('slider')
            if slider is not None:
                info['slider'] = {k: _slider_number(slider.attrib[k], type_) for k in ('min', 'max', 'step')
                                  if k in slider.attrib}
                info['slider_raw'] = dict(slider.attrib)
            if type_ == 'penstroke':
                for tag_name in ('strokeBezierCoords', 'strokeCoords'):
                    stroke = node.find(tag_name)
                    if stroke is not None:
                        if 'val' in stroke.attrib:
                            info['stroke'] = tag_name, stroke.attrib['val']
                        break
            sp = node.find('startPoint')
            if sp is not None:
                if 'exp' in sp.attrib:
                    info['start_ref'] = sp.attrib['exp']
                else:
                    info['start'] = [_float(sp.attrib.get('x')), _float(sp.attrib.get('y'))]
            screen = node.find('absoluteScreenLocation')
            if screen is not None:
                info['screen'] = [_float(screen.attrib.get('x')), _float(screen.attrib.get('y'))]
            latex = node.find('isLaTeX')
            info['latex'] = latex is not None and latex.attrib.get('val') == 'true'
            scripts = [s for s in node if s.tag in ('javascript', 'ggbscript')]
            if scripts and not _empty_figure_handlers(info, scripts):
                info['script'] = True
                if live_controls and type_ == 'button':
                    from .ggb_buttons import read_action
                    info['button_action'] = read_action(scripts)
                drop('script', label)
            condition = node.find('condition')
            if condition is not None:
                info['condition'] = condition.get('showObject', '')
                drop('conditional_visibility', label)
            if node.find('dynamicColor') is not None:
                drop('dynamic_color', label)
            anim = node.find('animation')
            if anim is not None:
                info['animation'] = dict(anim.attrib)
                if slider is not None and 'step' in anim.attrib:
                    info['slider']['step'] = _slider_number(anim.attrib['step'], type_)
                if anim.attrib.get('playing') == 'true':
                    drop('animation', label)
            bp = node.find('breakpoint')
            if bp is not None and bp.attrib.get('val') == 'true':
                info['breakpoint'] = True
            aux = node.find('auxiliary')
            if aux is not None and aux.attrib.get('val') == 'true':
                info['auxiliary'] = True
            if type_ == 'image':
                drop('image', label)
            if type_.lower() in TYPES_3D or info.get('is3d') or info.get('command') in COMMANDS_3D:
                drop('3d', label)
            elements.append(info)
    head = {k: root.attrib.get(k) for k in ('version', 'app', 'format')}
    if (head.get('app') or '').lower() == '3d':
        drop('3d')
    view = root.find('euclidianView')
    if view is None:
        view = root.find('euclideanView')
    kernel = root.find('kernel')
    decimals = None
    if kernel is not None and kernel.find('decimals') is not None:
        decimals = _float(kernel.find('decimals').attrib.get('val'))
    font = root.find('gui/font')
    font_size_px = None if font is None else _float(font.get('size', '16'))
    return {'elements': elements, 'dropped': dropped, 'view': view, 'app': head.get('app'),
            'font_size_px': font_size_px,
            'version': head.get('version'), 'decimals': decimals, 'outputs': list(producer),
            'duplicates': duplicates}


def view_bounds(view):
    """``[xmin, ymin, xmax, ymax]`` of the saved graphics view (``None`` — no view)."""
    if view is None:
        return None
    size, cs = view.find('size'), view.find('coordSystem')
    if size is None or cs is None:
        return None
    w, h = _float(size.attrib.get('width')), _float(size.attrib.get('height'))
    x0, y0 = _float(cs.attrib.get('xZero')), _float(cs.attrib.get('yZero'))
    sx = _float(cs.attrib.get('scale'))
    sy = _float(cs.attrib.get('yscale')) or sx
    if None in (w, h, x0, y0, sx, sy) or sx <= 0 or sy <= 0 or w <= 0 or h <= 0:
        return None
    bounds = [-x0 / sx, -(h - y0) / sy, (w - x0) / sx, y0 / sy]
    if not all(math.isfinite(v) for v in bounds) or bounds[0] >= bounds[2] or bounds[1] >= bounds[3]:
        return None             # a degenerate or overflowing view: the document takes its default
    return bounds


def screen_to_world(view, x, y):
    """The drawing coordinates of the pixel ``(x, y)`` of the saved graphics
    view (``None`` — no view or no pixel)."""
    cs = view.find('coordSystem') if view is not None else None
    if cs is None or x is None or y is None:
        return None
    x0, y0 = _float(cs.attrib.get('xZero')), _float(cs.attrib.get('yZero'))
    sx = _float(cs.attrib.get('scale'))
    sy = _float(cs.attrib.get('yscale')) or sx
    if None in (x0, y0, sx, sy) or sx <= 0 or sy <= 0:
        return None
    out = [(x - x0) / sx, (y0 - y) / sy]
    return out if all(math.isfinite(v) for v in out) else None


# what GeoGebra prints for an object in a text, by its type (the classic ``format_object_value``)
TEXT_INSERTS = {'point': 'point', 'numeric': 'number', 'angle': 'angle', 'segment': 'length', 'polygon': 'area'}


def text_extras(info: dict, by_label: dict, point_of, view, decimals, classic_of=None, split=None) -> dict:
    """The anchor and the ``text.free`` template of a text (1.10.0a2,
    ``has("import_report.text_template")``), keys of its ``ggb_value``:

    - ``anchor`` for every text that has one: the start point; the saved
      position of the point it is attached to (``anchor_ref`` — that point);
      a text fixed on the screen — its pixel in drawing coordinates
      (``screen: true``);
    - ``template``, ``refs``, ``decimals`` of a text that is a ``+`` of
      literals and objects: the template of ``text.free`` (``{k}`` — item ``k``
      of ``refs``, literal braces doubled), ``refs`` — ``{ggb_name, as}``
      with ``as`` what GeoGebra prints: ``point``, ``number``, ``angle``
      (degrees), ``length`` (of a segment), ``area`` (of a polygon);
      ``shown`` — the text as the file shows it, from the saved values
      (the length of a side of a polygon from the classic object,
      ``classic_of(label)``). ``split`` — the classic ``split_text_parts``
      (``from_ggb`` passes it: this module does not import the classic)."""
    out = {}
    if info.get('start') is None:
        ref = (info.get('start_ref') or '').strip()
        if ref in by_label and by_label[ref].get('type') == 'point':
            out['anchor_ref'] = ref
            p = point_of(ref) if point_of is not None else None
            if p is not None:
                out['anchor'] = p
        elif info.get('screen') is not None:
            p = screen_to_world(view, *info['screen'])
            if p is not None:
                out['anchor'], out['screen'] = p, True
    if info.get('positioned_text'):
        from .ggb_text import literal_anchor, positioned_anchor, positioned_literal
        if 'anchor' not in out and 'start_ref' in info:
            saved = literal_anchor(info['start_ref'].strip())
            if saved is not None:
                out['anchor'] = saved
        literal = positioned_literal(info)
        if literal is None:
            return out
        out['shown'] = literal
        anchor = positioned_anchor(info, by_label, point_of)
        if anchor is None:
            return out
        out.update(anchor)
        parts = [('str', literal)]
    elif info.get('command') == 'Expression' and info.get('inputs') and split is not None:
        parts = split(info['inputs'][0])
    else:
        return out
    from ..expr.template import format_value, template_problems
    pieces, shown, refs, index = [], [], [], {}
    places = 2 if decimals is None or not 0 <= decimals <= 10 else int(decimals)
    for kind, piece in parts:
        if kind == 'str':
            pieces.append(piece.replace('{', '{{').replace('}', '}}'))
            if shown is not None:
                shown.append(piece)
            continue
        name = piece.strip()
        as_ = TEXT_INSERTS.get((by_label.get(name) or {}).get('type'))
        if as_ is None:
            return out
        if name not in index:
            index[name] = len(refs)
            refs.append({'ggb_name': name, 'as': as_})
        pieces.append('{%d}' % index[name])
        if shown is not None:
            value = _shown_value(by_label[name], as_, point_of, places, format_value, classic_of)
            shown = None if value is None else shown + [value]
    template = ''.join(pieces)
    if template_problems(template, len(refs)):
        return out
    out.update(template=template, refs=refs, decimals=places)
    if shown is not None:
        out['shown'] = ''.join(shown)
    return out


def _shown_value(info, as_, point_of, places, format_value, classic_of=None):
    """An insert as the file shows it (``None`` — no saved value)."""
    v = ggb_value(info, point_of)
    value = v.get('value') if v else None
    try:
        if as_ == 'length' and (v or {}).get('kind') != 'segment' and classic_of is not None:
            ends = getattr(classic_of(info['label']), 'endpoints', None)
            if ends is not None:
                v, value = {'kind': 'segment'}, [[float(c) for c in ends[0][:2]], [float(c) for c in ends[1][:2]]]
        if as_ == 'point' and value is not None:
            return f'({format_value(value[0], places)}, {format_value(value[1], places)})'
        if as_ == 'number' and value is not None:
            return format_value(value, places)
        if as_ == 'angle' and value is not None:
            return format_value(info.get('shown_angle', value) * 180.0 / math.pi, places) + '°'
        if as_ == 'length' and v['kind'] == 'segment':
            (x1, y1), (x2, y2) = value
            return format_value(math.hypot(x2 - x1, y2 - y1), places)
        if as_ == 'area' and v['kind'] == 'polygon':
            area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(value, value[1:] + value[:1])) / 2
            return format_value(abs(area), places)
    except (TypeError, ValueError, KeyError, IndexError):
        return None
    return None


def ggb_value(info: dict, point_of=None):
    """The value of a scanned element in report form (``None`` — none)."""
    from .values import circle_from_matrix, finite_xy, line_coefficients
    type_ = info.get('type')
    c = info.get('coords')
    if type_ == 'vector' and c is not None:
        x, y, z = c.get('x'), c.get('y'), c.get('z', 0.)
        value = None if None in (x, y, z) or z != 0 else [[0., 0.], [x, y]]
        return {'kind': 'vector', 'value': value, 'components': True}
    if type_ == 'point' and c is not None:
        x, y, z = c.get('x'), c.get('y'), c.get('z', 1.0)
        if None in (x, y, z):
            return {'kind': 'point', 'value': None}
        if z == 0:
            return {'kind': 'point', 'value': None}
        return {'kind': 'point', 'value': finite_xy((x / z, y / z))}
    if type_ == 'segment' and point_of is not None and len(info.get('inputs') or ()) == 2:
        if 'saved_segment' in info:
            return info['saved_segment']
        ends = [point_of(label) for label in info['inputs']]
        if all(p is not None for p in ends):
            return {'kind': 'segment', 'value': ends}
    if type_ in ('line', 'segment', 'ray') and c is not None:
        if None in (c.get('x'), c.get('y'), c.get('z')):
            return {'kind': 'line', 'value': None}
        return {'kind': 'line', 'value': line_coefficients(c['x'], c['y'], c['z'])}
    if type_ == 'numeric' and 'value' in info:
        return {'kind': 'number', 'value': info['value']}
    if type_ == 'angle' and 'value' in info:
        rng = {1: 'minor', 2: 'reflex'}.get(info.get('angle_style'))
        return {'kind': 'angle', 'value': info['value'], **({'range': rng} if rng else {})}
    if type_ in ('conic', 'conicpart') and info.get('matrix') and None not in info['matrix']:
        circle = circle_from_matrix(info['matrix'])
        if circle is not None:
            return {'kind': 'circle', 'value': circle}
        return {'kind': 'conic', 'value': list(info['matrix'])}
    if type_ == 'polygon' and point_of is not None and info.get('inputs'):
        pts = [point_of(label) for label in info['inputs']]
        if pts and all(p is not None for p in pts):
            return {'kind': 'polygon', 'value': pts}
    if type_ == 'text':
        return {'kind': 'text', 'text': info.get('text', ''), 'anchor': info.get('start')}
    return None
