"""A bounded, self-contained PNG profile for document images.

Only RGBA8 scanlines enter the renderer. Verify the complete compressed
stream before handing the cleaned bytes to any graphics library.
"""
from __future__ import annotations

import base64
import struct
import zlib
from dataclasses import dataclass

MAX_SIDE = 4096
MAX_PIXELS = 4 * 1024 * 1024
TOTAL_PIXELS = 8 * 1024 * 1024
MAX_BYTES = 768 * 1024
MAX_TEXT = 4 * ((MAX_BYTES + 2) // 3)
_MAGIC = b'\x89PNG\r\n\x1a\n'


class PngError(ValueError):
    def __init__(self, message='invalid embedded PNG', code='image_invalid'):
        super().__init__(message)
        self.code = code


def _budget():
    raise PngError('embedded PNG exceeds the byte or pixel budget', 'image_budget_exceeded')


def valid_size(w, h):
    return (all(isinstance(k, (int, float)) and not isinstance(k, bool) and 1 <= k <= MAX_SIDE
                and int(k) == k for k in (w, h)) and w*h <= MAX_PIXELS)


@dataclass(frozen=True)
class Png:
    width: int
    height: int
    data: bytes

    @property
    def pixels(self):
        return self.width*self.height

    def encode(self):
        return base64.b64encode(self.data).decode('ascii')


def _chunk(kind, data):
    return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))


def _chunks(data):
    pos = len(_MAGIC)
    while pos < len(data):
        if len(data) - pos < 12:
            raise PngError()
        length, kind = struct.unpack_from('>I4s', data, pos)
        pos += 8
        if length > len(data)-pos-4 or not kind.isalpha() or not kind[2:3].isupper():
            raise PngError()
        payload = data[pos:pos+length]
        pos += length
        crc, = struct.unpack_from('>I', data, pos)
        if crc != zlib.crc32(kind + payload):
            raise PngError('invalid PNG checksum')
        pos += 4
        yield kind, payload


def _scanlines(data, w, h):
    stride = 4*w + 1
    size = stride*h
    stream = zlib.decompressobj()
    try:
        rows = stream.decompress(data, size+1)
    except zlib.error:
        raise PngError('invalid PNG compression') from None
    if (not stream.eof or stream.unused_data or stream.unconsumed_tail
            or len(rows) != size or max(rows[::stride]) > 4):
        raise PngError('invalid PNG scanlines')


def read(data, *, clean=False, remaining_bytes=MAX_BYTES, remaining_pixels=TOTAL_PIXELS, charge_scan=None):
    """Accept a single fixed document profile. On import, also strip metadata
    and merge consecutive image data chunks without re-encoding the pixels.
    """
    if not isinstance(data, bytes) or not data.startswith(_MAGIC):
        raise PngError()
    if len(data) > MAX_BYTES:
        _budget()
    chunks = _chunks(data)
    kind, header = next(chunks, (None, None))
    if kind != b'IHDR' or len(header) != 13:
        raise PngError()
    w, h, depth, color, method, filtering, interlace = struct.unpack('>IIBBBBB', header)
    if not w or not h:
        raise PngError()
    if not valid_size(w, h) or w*h > remaining_pixels:
        _budget()
    if (depth, color, method, filtering, interlace) != (8, 6, 0, 0, 0):
        raise PngError('expected non-interlaced RGBA8 PNG', 'image_unsupported')

    compressed = bytearray()
    started = finished = False
    for kind, payload in chunks:
        if kind == b'IEND':
            if payload or next(chunks, None) is not None:
                raise PngError()
            break
        if kind == b'IDAT':
            if finished or (started and not clean):
                raise PngError()
            started = True
            compressed.extend(payload)
        elif kind in (b'acTL', b'fcTL', b'fdAT'):
            raise PngError('animated PNG is outside the document profile', 'image_unsupported')
        elif clean and kind[:1].islower():
            finished = started
        else:
            raise PngError('unexpected PNG chunk')
    else:
        raise PngError('missing PNG end marker')
    if not compressed:
        raise PngError('missing PNG pixels')
    size = len(compressed) + 57  # signature + 13-byte header + three chunk envelopes
    if size > remaining_bytes:
        _budget()
    if charge_scan is not None:
        charge_scan(size, w*h)
    _scanlines(compressed, w, h)
    if clean:
        data = _MAGIC + _chunk(b'IHDR', header) + _chunk(b'IDAT', bytes(compressed)) + _chunk(b'IEND', b'')
    return Png(w, h, data)


def decode(text, *, remaining_bytes=MAX_BYTES, remaining_pixels=TOTAL_PIXELS):
    if not isinstance(text, str):
        raise PngError('expected a base64 PNG string')
    if len(text) > 4*((remaining_bytes+2)//3):
        _budget()
    try:
        data = base64.b64decode(text, validate=True)
    except ValueError:
        raise PngError('invalid PNG base64') from None
    if base64.b64encode(data).decode('ascii') != text:
        raise PngError('non-canonical PNG base64')
    return read(data, remaining_bytes=remaining_bytes, remaining_pixels=remaining_pixels)


def _dimensions(record):
    args = record.get('args')
    if record.get('op') != 'image.by_corners' or not isinstance(args, dict):
        raise PngError('expected an image.by_corners operation')
    size = []
    for key in ('widthPx', 'heightPx'):
        item = args.get(key)
        if not isinstance(item, dict) or item.get('kind') != 'number':
            raise PngError('expected literal pixel dimensions')
        size.append(item.get('value'))
    if not valid_size(*size):
        raise PngError('invalid image dimensions')
    return tuple(size)


def document_images(document):
    """Verify all embedded assets together and return them by element ID.

    Structural validation and the renderer share this check. It also
    protects rendering after a caller mutates an already loaded document.
    """
    elements = document.get('elements')
    if not isinstance(elements, dict):
        return {}
    operations = document.get('operations')
    appearance = document.get('appearance')
    appearance = appearance if isinstance(appearance, dict) else {}
    images = {}
    remaining_bytes, remaining_pixels = MAX_BYTES, TOTAL_PIXELS
    for key, entry in appearance.items():
        if isinstance(entry, dict) and 'png' in entry:
            el = elements.get(key)
            if not isinstance(el, dict) or el.get('type') != 'image':
                raise DocumentImageError(key, 'png requires an image element')
    for key, el in elements.items():
        if not isinstance(el, dict) or el.get('type') != 'image':
            continue
        entry = appearance.get(key)
        producer = el.get('producer')
        operation_id = producer.get('operationId') if isinstance(producer, dict) else None
        op = operations.get(operation_id) if isinstance(operations, dict) and isinstance(operation_id, str) else None
        if not isinstance(op, dict) or not isinstance(entry, dict) or 'png' not in entry:
            raise DocumentImageError(key, 'an image needs a producer and an embedded PNG')
        try:
            size = _dimensions(op)
            image = decode(entry['png'], remaining_bytes=remaining_bytes, remaining_pixels=remaining_pixels)
        except PngError as error:
            raise DocumentImageError(key, str(error)) from None
        if (image.width, image.height) != size:
            raise DocumentImageError(key, 'PNG dimensions disagree with the image operation')
        remaining_bytes -= len(image.data)
        remaining_pixels -= image.pixels
        images[key] = image
    return images


class DocumentImageError(ValueError):
    def __init__(self, key, message):
        super().__init__(message)
        self.key = key
