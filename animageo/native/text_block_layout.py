"""Line breaking and source selection for text-block/v2, in em, y down."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from functools import lru_cache
from itertools import groupby
from pathlib import Path

from .canonical import sha256_of
from .labels.block_fonts import FONTS, font_metrics, glyph, outline_limit, scaled, shifted
from .labels.block_math import FormulaError, typeset_math
from .text_block import (EM_PT, FONT, LINE_HEIGHT, TextBlockError, UnsupportedGlyphError,
                         _GRAPHEMES, _cluster, _glyph, _profile)

_FACES = {(False, False): FONT, (True, False): 'labx1000',
          (False, True): 'lati1000', (True, True): 'labi1000'}


@lru_cache(maxsize=1)
def _metrics_version():
    directory = Path(__file__).with_name('labels')
    files = {name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
             for name in ('metrics.v1.json', 'block_metrics.json', 'block_commands.json')}
    return sha256_of({'fonts': list(FONTS), 'files': files, 'literalProfile': _profile()[1],
                      'math': 'animageo-text-math/v1', 'layout': 'animageo-text-block-layout/v2'})


@dataclass(slots=True)
class _Piece:
    """One indivisible grapheme, formula or hard break."""
    run: int
    kind: str
    start: int
    text: str
    width: float
    ascent: float
    descent: float
    glyphs: list

    @property
    def group(self):
        if self.kind == 'text':
            return 'space' if self.text == ' ' else 'word'
        return self.run


@lru_cache(maxsize=4)
def _face_profile(name):
    face = font_metrics(name)
    chars = face['chars']
    return face, max(c[1] for c in chars.values()) / EM_PT, max(c[2] for c in chars.values()) / EM_PT


def _pieces(pi, runs, width, warnings):
    symbols = _profile()[4]
    for ri, run in enumerate(runs):
        kind = run['kind']
        size = run.get('size', 1)
        if kind == 'break':
            yield _Piece(ri, kind, 0, '\n', 0, 0, 0, [])
        elif kind == 'text':
            face = _FACES[run.get('bold', False), run.get('italic', False)]
            font, ascent, descent = _face_profile(face)

            def make_glyph(code, x, y):
                # School symbols have their own design sizes and offsets.
                return glyph(face, code, x, y) if code < 256 else _glyph(code, x, y)

            for match in _GRAPHEMES.finditer(run['text']):
                raw, start = match.group(), match.start()
                try:
                    advance, glyphs = _cluster(raw, font, symbols, start, make_glyph)
                except UnsupportedGlyphError as exc:
                    raise TextBlockError(str(exc), code=exc.code, paragraph_index=pi, run_index=ri,
                                         field='text', index=exc.index) from exc
                if advance * size > width + 1e-9:
                    raise TextBlockError('a single grapheme exceeds widthEm', paragraph_index=pi,
                                         run_index=ri, field='text', index=start)
                yield _Piece(ri, kind, start, raw, advance * size, ascent * size, descent * size,
                             [scaled(g, size) for g in glyphs])
        else:
            try:
                advance, ascent, descent, glyphs = typeset_math(run['latex'], display=kind == 'display_math')
            except FormulaError as exc:
                raise TextBlockError(str(exc), code='invalid_formula', paragraph_index=pi,
                                     run_index=ri, field='latex', index=exc.index) from exc
            if advance * size > width + 1e-9:
                warnings.append({'code': 'formula_too_wide', 'paragraphIndex': pi, 'runIndex': ri,
                                 'width': advance * size, 'widthEm': width})
            yield _Piece(ri, kind, 0, run['latex'], advance * size, ascent * size, descent * size,
                         [scaled(g, size) for g in glyphs])


def render_cost(content):
    """Charge actual glyphs, including formula rules, before allocating vectors."""
    glyphs = points = 0
    for pi, paragraph in enumerate(content['paragraphs']):
        for piece in _pieces(pi, paragraph['runs'], 120, []):
            glyphs += len(piece.glyphs)
            points += sum(outline_limit(g['code']) for g in piece.glyphs)
    return glyphs, points


def _wrap(pieces, width):
    """Join words across styling boundaries. Keep display formulas on their own line."""
    row, used = [], 0.0
    for group, items in groupby(pieces, key=lambda piece: piece.group):
        token = list(items)
        kind = token[0].kind
        if kind == 'break':
            row.extend(token)
            yield row
            row, used = [], 0.0
            continue
        advance = sum(p.width for p in token)
        if row and (row[0].kind == 'display_math' or kind == 'display_math'
                    or (group != 'space' and used + advance > width + 1e-9)):
            yield row
            row, used = [], 0.0
        # The advance of a separator may hang past the edge, as in v1.
        for piece in token:
            if row and group == 'word' and used + piece.width > width + 1e-9:
                yield row
                row, used = [], 0.0
            row.append(piece)
            used += piece.width
    yield row


def _union(a, b):
    if a is None or b is None:
        return a if b is None else b
    return [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]


def _line(pi, row, width, align, top):
    """Pack a row once. The editor receives one fragment per run on this line."""
    # Only an indivisible formula can enlarge a line. Trailing spaces hang
    # past the logical edge without moving a right- or center-aligned formula.
    limit = max(width, row[0].width) if row else width
    advance = min(sum(piece.width for piece in row), limit)
    x = (width - advance) * {'left': 0, 'center': 0.5, 'right': 1}[align]
    ascent, descent = _profile()[2:4]
    offset = 0.0
    glyphs, fragments = [], []
    for ri, items in groupby(row, key=lambda piece: piece.run):
        origin, ink = offset, None
        pieces = list(items)
        for piece in pieces:
            ascent, descent = max(ascent, piece.ascent), max(descent, piece.descent)
            for item in piece.glyphs:
                g = shifted(item, offset, 0)
                ink = _union(ink, g['ink'])
                glyphs.append(g)
            offset += piece.width
        if ink is not None:
            ascent, descent = max(ascent, -ink[1]), max(descent, ink[3])
        first, last = pieces[0], pieces[-1]
        fragments.append({'paragraphIndex': pi, 'runIndex': ri, 'kind': first.kind,
                          'start': first.start, 'end': last.start + len(last.text),
                          'bounds': [x + origin, top, x + offset, top], 'ink': ink})
    baseline = top + ascent
    for fragment in fragments:
        fragment['baseline'] = baseline
        fragment['bounds'][3] = baseline + descent
        if fragment['ink'] is not None:
            a, b, c, d = fragment['ink']
            fragment['ink'] = [x + a, baseline + b, x + c, baseline + d]
            fragment['bounds'] = _union(fragment['bounds'], fragment['ink'])
    return {'text': ''.join(p.text for p in row if p.kind != 'break'), 'paragraphIndex': pi,
            'x': x, 'baseline': baseline, 'width': advance, 'ascent': ascent, 'descent': descent,
            'fragments': fragments, 'glyphs': glyphs}


def layout_v2(content, width, size, align, font_size):
    """Build a fresh JSON artifact. Only source-independent font data is cached globally."""
    _, _, ascent, descent, _ = _profile()
    leading = LINE_HEIGHT - ascent - descent
    lines, warnings = [], []
    bottom = 0.0
    for pi, paragraph in enumerate(content['paragraphs']):
        for row in _wrap(_pieces(pi, paragraph['runs'], width, warnings), width):
            line = _line(pi, row, width, align, bottom + leading if lines else 0.0)
            lines.append(line)
            bottom = line['baseline'] + line['descent']
    result = {'format': 'animageo-text-block-layout/v2', 'width': width, 'height': bottom,
              'size': size, 'fontSizePx': font_size, 'align': align, 'lines': lines, 'warnings': warnings,
              'metricsVersion': _metrics_version(), 'contentHash': sha256_of(content)}
    result['hash'] = sha256_of(result)
    return result
