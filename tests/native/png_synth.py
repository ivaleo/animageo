"""Tiny in-memory PNGs for geometry and rendering tests."""
import base64
import struct
import zlib

MAGIC = b'\x89PNG\r\n\x1a\n'
RED = bytes((255, 0, 0, 255))
GREEN = bytes((0, 255, 0, 255))
BLUE = bytes((0, 0, 255, 255))
CLEAR = bytes((0, 0, 0, 0))
SQUARE = b'\0' + RED + GREEN + b'\0' + BLUE + CLEAR


def chunk(kind, payload=b''):
    return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', zlib.crc32(kind + payload))


def header(w=2, h=2, *, depth=8, color=6, interlace=0):
    return chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, depth, color, 0, 0, interlace))


def png(w=2, h=2, *, rows=None, before=b'', after=b'', **kwargs):
    if rows is None:
        rows = SQUARE if w == h == 2 else (b'\0' + RED*w)*h
    return MAGIC + header(w, h, **kwargs) + before + chunk(b'IDAT', zlib.compress(rows)) + after + chunk(b'IEND')


def encoded(data=None):
    return base64.b64encode(png() if data is None else data).decode('ascii')
