"""Strict, bounded PNG import and document decoding without native codecs."""
import base64
import random
import zlib

import pytest

from tests.native.png_synth import MAGIC, SQUARE, chunk, encoded, header, png


def test_clean_import_drops_metadata_and_combines_idat_in_memory():
    from animageo.native.png import decode, read
    data = zlib.compress(SQUARE)
    src = (MAGIC + header() + chunk(b'tEXt', b'note\x00ignored') + chunk(b'IDAT', data[:2])
           + chunk(b'IDAT', data[2:]) + chunk(b'iTXt', b'unused') + chunk(b'IEND'))
    clean = read(src, clean=True)
    assert (clean.width, clean.height) == (2, 2)
    assert clean.data == png()
    assert decode(encoded(clean.data)) == clean
    assert read(clean.data) == clean


@pytest.mark.parametrize('data', [
    b'', b'<svg/>', b'\x89PNG\r\n', png()[:-1], png() + b'unused', png()[:-3] + b'bad',
    png(before=header()), png(before=chunk(b'ABCD')), png(before=chunk(b'A1CD')),
    png(before=chunk(b'iggn')), png(before=chunk(b'acTL')), png(before=chunk(b'fcTL')),
    png(after=chunk(b'fdAT')), png(interlace=1), png(depth=16), png(color=2),
    MAGIC + header(0, 1) + chunk(b'IEND'), MAGIC + header(4097, 1) + chunk(b'IEND'),
    MAGIC + header(4096, 1025) + chunk(b'IEND'), MAGIC + header() + chunk(b'IEND'),
    MAGIC + chunk(b'IDAT') + header() + chunk(b'IEND'), png(rows=b''), png(rows=SQUARE[:-1]),
    png(rows=SQUARE+b'x'), png(rows=b'\x05'+SQUARE[1:]), png(rows=SQUARE[:9]+b'\xff'+SQUARE[10:]),
    png(rows=b'x'*(2**20)), png(after=chunk(b'tEXt')+chunk(b'IDAT')),
    MAGIC + header() + chunk(b'IDAT', zlib.compress(SQUARE)[:-1]) + chunk(b'IEND'),
    MAGIC + header() + chunk(b'IDAT', zlib.compress(SQUARE)*2) + chunk(b'IEND'),
    MAGIC + header() + chunk(b'IDAT', b'bad') + chunk(b'IEND'),
    png()[:-12] + chunk(b'IEND', b'bad'),
], ids=lambda b: f'{len(b)}bytes')
def test_invalid_chunks_streams_filters_and_unsupported_profiles_are_rejected(data):
    from animageo.native.png import PngError, read
    with pytest.raises(PngError):
        read(data, clean=True)


@pytest.mark.parametrize('text', [
    '', 'http://example.invalid/a.png', 'data:image/png;base64,' + encoded(),
    encoded() + ' ', encoded() + '\n', 'é', 'AA==', encoded() + '===',
    encoded(png(before=chunk(b'tEXt'))), encoded(png(after=chunk(b'IDAT'))), None, 1, {},
], ids=str)
def test_document_accepts_only_canonical_base64_and_clean_png(text):
    from animageo.native.png import PngError, decode
    with pytest.raises(PngError):
        decode(text)


def test_limits_are_checked_before_inflation_and_include_each_png():
    from animageo.native.png import MAX_BYTES, PngError, decode, read
    for call in (lambda: read(png(), remaining_pixels=3), lambda: read(png(), remaining_bytes=len(png())-1),
                 lambda: decode('A'*(MAX_BYTES*4//3+4)),
                 lambda: read(png(before=chunk(b'iTXt', b'.'*MAX_BYTES)), clean=True)):
        with pytest.raises(PngError) as err:
            call()
        assert err.value.code == 'image_budget_exceeded'
    for width, height in ((370, 488), (1416, 130), (749, 132), (4096, 1024)):
        raw = png(width, height)
        assert read(raw).data == raw


def test_random_binary_mutations_cannot_survive_the_chunk_checksums():
    from animageo.native.png import PngError, decode
    rng = random.Random(749)
    for _ in range(100):
        mutated = bytearray(png())
        mutated[rng.randrange(len(mutated))] ^= 1 << rng.randrange(8)
        with pytest.raises(PngError):
            decode(base64.b64encode(mutated).decode('ascii'))
