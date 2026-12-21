"""Fixed glyph IDs, metrics and transforms for structured text.

Glyphs are in block em, y down. Each font has its design size, so a script
glyph from cmmi7 at scale 1 occupies 0.7 em. The original 0…276 IDs keep
their v1 meaning. A unit square represents all rules (fractions, roots, …).
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from .tex import metrics

EXTRA_FONTS = ('labx1000', 'lati1000', 'labi1000', 'cmex10', 'cmbx10', 'cmbx7', 'cmbx5', 'cmti10')
# This order is part of the wire format. New fonts must be appended.
FONTS = ('larm1000', 'larm0700', 'larm0500', 'cmmi10', 'cmmi7', 'cmmi5',
         'cmr10', 'cmr7', 'cmr5', 'cmsy10', 'cmsy7', 'cmsy5', 'msam10',
         'msam7', 'msam5', 'msbm10', 'msbm7', 'msbm5', *EXTRA_FONTS)
RULE = 511
_BASE = {name: (256 * (i + 1) if i else 0) for i, name in enumerate(FONTS)}


@lru_cache(maxsize=1)
def _extra_metrics():
    records = json.loads(Path(__file__).with_name('block_metrics.json').read_text(encoding='utf-8'))
    for font in records['fonts'].values():
        font['chars'] = {int(c): info for c, info in font['chars'].items()}
    return records['fonts']


def font_metrics(font):
    """TFM advances and outline boxes in TeX points at the design size."""
    return _extra_metrics()[font] if font in EXTRA_FONTS else metrics()['fonts'][font]


def glyph_code(font, slot):
    """A stable atlas key for a known font slot."""
    return _BASE[font] + slot


def glyph_slot(code):
    """Return a verified (font, slot) for a font glyph in either layout."""
    from ..text_block import GLYPH_FONTS

    if type(code) is int and 0 <= code < (len(FONTS) + 1) * 256:
        page, slot = divmod(code, 256)
        if page == 1:
            if code in GLYPH_FONTS:
                return GLYPH_FONTS[code]
        else:
            font = FONTS[max(0, page - 1)]
            if slot in font_metrics(font)['chars']:
                return font, slot
    raise ValueError(f'text.block: invalid glyph code {code!r}')


def glyph(font, code, x=0.0, y=0.0, scale=1.0):
    record = font_metrics(font)['chars'][code]
    ink = None if len(record) < 8 else [x + record[4] / 10 * scale, y - record[7] / 10 * scale,
                                        x + record[6] / 10 * scale, y - record[5] / 10 * scale]
    return {'code': glyph_code(font, code), 'x': x, 'y': y, 'scaleX': scale, 'scaleY': scale, 'ink': ink}


def rule(x, y, width, height):
    return {'code': RULE, 'x': x, 'y': y, 'scaleX': width, 'scaleY': height,
            'ink': [x, y, x + width, y + height]}


def shifted(item, dx, dy):
    ink = item['ink']
    if ink is not None:
        ink = [ink[0] + dx, ink[1] + dy, ink[2] + dx, ink[3] + dy]
    return dict(item, x=item['x'] + dx, y=item['y'] + dy, ink=ink)


def scaled(item, factor):
    ink = None if item['ink'] is None else [v * factor for v in item['ink']]
    return dict(item, x=item['x'] * factor, y=item['y'] * factor,
                scaleX=item.get('scaleX', 1) * factor, scaleY=item.get('scaleY', 1) * factor, ink=ink)


@lru_cache(maxsize=None)
def outline_limit(code):
    """Point budgets checked again when converting the fixed font outlines."""
    from ..text_block import _ACCENTS, ACCENT_OUTLINE_POINTS, BASE_OUTLINE_POINTS

    if code == RULE:
        return 16
    face, slot = glyph_slot(code)
    if face.startswith('la'):
        if slot in _ACCENTS.values():
            return ACCENT_OUTLINE_POINTS if face == 'larm1000' else 80
        if face in ('lati1000', 'labi1000'):
            # The two most complex italic Cyrillic forms have up to 452 points.
            return 456 if slot in (133, 198) else 352
        if face in ('larm0700', 'larm0500'):
            return 336
    return BASE_OUTLINE_POINTS
