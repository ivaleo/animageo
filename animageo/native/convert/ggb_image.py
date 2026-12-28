"""Opt-in, local two-corner images from an already size-checked GGB archive."""
from __future__ import annotations

import copy
import io
import math
import zipfile

from .. import png
from .ggb import _ZIP_ERRORS, _float
from .ggb_inline import HELPER_APPEARANCE
from .keys import element_id, operation_id


def _unsupported(message):
    raise png.PngError(message, 'image_unsupported')


def _filename(node):
    files = node.findall('file')
    name = files[0].get('name', '') if len(files) == 1 else ''
    if (not name.lower().endswith('.png') or any(c in name for c in ('\\', ':', '?', '#', '%'))
            or any(part in ('', '.', '..') for part in name.split('/'))
            or any(ord(c) < 32 or ord(c) == 127 for c in name)):
        raise png.PngError('expected a single local PNG member name')
    return name


def _member(archive, name):
    matches = [i for i in archive.infolist() if i.filename == name]
    if len(matches) != 1 or matches[0].orig_filename != name:
        raise png.PngError('missing or ambiguous PNG archive member')
    member = matches[0]
    if member.file_size > png.MAX_BYTES:
        raise png.PngError('embedded PNG exceeds the byte budget', 'image_budget_exceeded')
    if member.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED) or member.flag_bits & 1:
        _unsupported('unsupported PNG archive compression')
    try:
        with archive.open(member) as stream:
            data = stream.read(png.MAX_BYTES+1)
    except _ZIP_ERRORS:
        raise png.PngError('unreadable PNG archive member') from None
    if len(data) != member.file_size:
        raise png.PngError('PNG archive size mismatch')
    return data


class _Images:
    """Decode each member once. Count each copy in the document budget."""

    def __init__(self, archive):
        self.archive = archive
        self.cache = {}
        self.used_bytes = self.used_pixels = 0
        self.scanned_bytes = self.scanned_pixels = 0

    def _charge_scan(self, size, pixels):
        # Reserve before inflating the scanlines. A bad stream or filter
        # consumes work even though the document will never store it.
        if self.scanned_bytes + size > png.MAX_BYTES or self.scanned_pixels + pixels > png.TOTAL_PIXELS:
            raise png.PngError('image decoding budget exceeded', 'image_budget_exceeded')
        self.scanned_bytes += size
        self.scanned_pixels += pixels

    def take(self, name):
        if name not in self.cache:
            try:
                self.cache[name] = png.read(_member(self.archive, name), clean=True,
                                            remaining_bytes=png.MAX_BYTES-self.used_bytes,
                                            remaining_pixels=png.TOTAL_PIXELS-self.used_pixels,
                                            charge_scan=self._charge_scan)
            except png.PngError as exc:
                # A damaged image used many times should cost one inspection.
                self.cache[name] = (str(exc), exc.code)
        result = self.cache[name]
        if isinstance(result, tuple):
            raise png.PngError(*result)
        if (self.used_bytes + len(result.data) > png.MAX_BYTES
                or self.used_pixels + result.pixels > png.TOTAL_PIXELS):
            raise png.PngError('document image budget exceeded', 'image_budget_exceeded')
        self.used_bytes += len(result.data)
        self.used_pixels += result.pixels
        return result


def _corners(node, info, by_name, doc):
    if (info.get('command') is not None or info.get('is3d')
            or any(node.find(tag) is not None for tag in ('absoluteScreenLocation', 'crop', 'imageCrop'))
            or any(tag.get('val') != 'false' for kind in ('inBackground', 'centered', 'isAbsoluteScreenLocActive')
                   for tag in node.findall(kind))
            or info.get('style_alpha') not in (None, 1.)):
        _unsupported('expected an opaque foreground PNG with two construction anchors')
    points = node.findall('startPoint')
    if len(points) != 2 or {p.get('number') for p in points} != {'0', '1'}:
        _unsupported('expected exactly corners 0 and 1')
    corners, dependencies = [], []
    for point in sorted(points, key=lambda p: p.get('number')):
        label = point.get('exp')
        if label is not None:
            anchor = by_name.get(label)
            if (anchor is None or any(k in point.attrib for k in 'xyz') or anchor['status'] != 'translated'
                    or len(anchor['native_ids']) != 1 or anchor['value_check'] != 'passed'):
                _unsupported('unverified PNG point reference')
            eid, = anchor['native_ids']
            if doc['elements'][eid]['type'] != 'point':
                _unsupported('the PNG anchor must be a point')
            dependencies.append(label)
            corners.append(eid)
        else:
            x, y, z = (_float(point.get(k)) for k in 'xyz')
            if x is None or y is None or not z or not all(math.isfinite(n/z) for n in (x, y)):
                _unsupported('expected finite homogeneous PNG coordinates')
            corners.append([x/z, y/z])
    return corners, list(dict.fromkeys(dependencies))


def _anchor(doc, ns, owner, number, coords):
    key = f'image-anchor:{owner}:{number}'
    eid, oid = element_id(ns, key), operation_id(ns, key)
    doc['operations'][oid] = {'id': oid, 'op': 'point.free', 'args': {},
                              'outputs': [{'slot': 'point', 'elementId': eid}]}
    doc['elements'][eid] = {'id': eid, 'type': 'point', 'displayName': '',
                            'producer': {'operationId': oid, 'slot': 'point'},
                            'origin': {'kind': 'auto', 'source': owner}}
    doc['inputs'][eid] = {'kind': 'point', 'value': coords}
    doc['appearance'][eid] = copy.deepcopy(HELPER_APPEARANCE)
    return eid


def promote_images(doc, entries, ns, root, archive_bytes, helpers):
    """Commit a supported image only after both anchors and pixels verify."""
    pending = [e for e in entries if e['info']['type'] == 'image']
    if not pending:
        return []
    by_name = {e['name']: e for e in entries}
    nodes = {}
    for node in root.findall('./construction/element'):
        name = node.get('label')
        nodes[name] = node if name not in nodes else None

    warnings = []
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        images = _Images(archive)
        for entry in pending:
            info, label = entry['info'], entry['name']
            node = nodes.get(label)
            key = 'ggb:' + label
            eid, oid = element_id(ns, key), operation_id(ns, key)
            try:
                if node is None or eid in doc['elements'] or oid in doc['operations']:
                    raise png.PngError('ambiguous image source')
                name = _filename(node)
                corners, dependencies = _corners(node, info, by_name, doc)
                image = images.take(name)
            except png.PngError as exc:
                warnings.append({'code': exc.code, 'ggb_name': label, 'detail': str(exc)})
                continue
            args = {'widthPx': {'kind': 'number', 'value': image.width},
                    'heightPx': {'kind': 'number', 'value': image.height}}
            for i, corner in enumerate(corners):
                if isinstance(corner, list):
                    corner = _anchor(doc, ns, oid, i, corner)
                    helpers.setdefault(eid, set()).add(corner)
                args['ab'[i]] = {'kind': 'ref', 'elementId': corner}
            doc['operations'][oid] = {'id': oid, 'op': 'image.by_corners', 'args': args,
                                      'outputs': [{'slot': 'image', 'elementId': eid}]}
            doc['elements'][eid] = {'id': eid, 'type': 'image', 'displayName': label,
                                    'producer': {'operationId': oid, 'slot': 'image'}}
            app = {'png': image.encode(), 'visible': info.get('show_object') is not False,
                   'label': {'mode': 'none'}, 'overrides': {'z_index': 0}}
            if any(tag.get('val') == 'true' for tag in node.findall('fixed')):
                app['locked'] = True
            doc['appearance'][eid] = app
            entry.pop('rec', None)
            entry.update(status='translated', reason=None, detail=None, depends_on=dependencies,
                         free=False, value_check='passed', native_ids=[eid])
    return warnings
