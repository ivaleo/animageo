"""Bounded literal text-block documents and deterministic RusTex glyph layout.

No renderer or external font measurement is imported here. Coordinates are em
of the selected size, with a top-left origin and baselines increasing downward.
Glyphs use the bundled T2A font at its design size; explicit positions disable
TeX ligature substitution, so literal punctuation is never reinterpreted.
School symbols (``° ∠ △ ⊥ … √``) take glyphs of the label template's TeX fonts,
placed by the TeX rules of the commands they stand for (:data:`SYMBOL_TEX`).
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

import regex

from .canonical import sha256_of
from .labels.tex import TEXT_CODES as _LABEL_CODES, metrics

MAX_CODEPOINTS = 20_000
MAX_PARAGRAPHS = 200
MAX_FORMULAS = 100
MAX_SCENE_CODEPOINTS = 32_000
MAX_SCENE_GLYPHS = 60_000
MAX_SCENE_BLOCKS = 200
MAX_SCENE_OUTLINE_POINTS = 8_500_000
# Conservative per-glyph control-point maxima for the fixed Latin/Cyrillic
# outlines and supported accent slots. The atlas checks these on load.
BASE_OUTLINE_POINTS = 312
ACCENT_OUTLINE_POINTS = 56
FONT = 'larm1000'
EM_PT = 10.0
LINE_HEIGHT = 1.32
# T2A's text symbols and extended Cyrillic alphabet (t2aenc.def). Keep the
# historical label mapper unchanged: blocks have a separate literal profile.
TEXT_CODES = dict(_LABEL_CODES, **{'“': 16, '”': 17, '„': 189, '‘': 96, '’': 39,
    '§': 159, '¤': 158, '‹': 14, '›': 15, 'ı': 25, 'ȷ': 26, 'І': 73, 'і': 105,
    'Ј': 74, 'ј': 106})
for _i, _upper in enumerate('ҐҒЂЋҺҖҘЉЇҚҠҜӔҢҤЅӨҪЎҮҰҲЏҸҶЄӘЊ'):
    TEXT_CODES[_upper] = 128 + _i
    TEXT_CODES[_upper.lower()] = 160 + _i
_INVALID = re.compile(r'[\x00\ud800-\udfff]')
_NON_LITERAL = re.compile(r'[\x00\r\n\t\ud800-\udfff]')
_GRAPHEMES = regex.compile(r'\X')
_ACCENTS = {'\u0300': 0, '\u0301': 1, '\u0302': 2, '\u0303': 3,
            '\u0308': 4, '\u030a': 6, '\u030c': 7, '\u0306': 8,
            '\u0304': 9, '\u0307': 10}
# Glyphs of other fonts of the label template (metrics.v1.json) have IDs from
# 256 in this fixed order; an ID names one glyph of one font at its design size.
FONT_SIZES = {'larm1000': 10, 'larm0700': 7, 'cmsy10': 10, 'cmsy7': 7, 'cmmi10': 10, 'cmr10': 10,
              'msam10': 10}
GLYPH_FONTS = {256 + i: glyph for i, glyph in enumerate((
    ('cmsy10', 0x00), ('cmsy10', 0x01), ('cmsy10', 0x02), ('cmsy10', 0x0E), ('cmsy10', 0x14),
    ('cmsy10', 0x15), ('cmsy10', 0x19), ('cmsy10', 0x31), ('cmsy10', 0x32), ('cmsy10', 0x34),
    ('cmsy10', 0x36), ('cmsy10', 0x3F), ('cmsy10', 0x6B), ('cmsy10', 0x70), ('cmsy7', 0x0E),
    ('cmsy7', 0x30), ('cmmi10', 0x19), ('cmr10', 0x3D), ('msam10', 0x5C), ('larm0700', 0x32),
    ('larm0700', 0x33)))}
_GLYPH_IDS = {glyph: gid for gid, glyph in GLYPH_FONTS.items()}
# How each symbol is set, as the TeX it stands for: ``math`` — the characters
# of ``$…$`` in text style, with italic corrections; ``sup`` — a superscript
# of an empty nucleus (Appendix G, rule 18); ``dots`` — LaTeX's T2A
# ``\textellipsis``; ``radical`` — the radical ``\sqrt`` puts over a digit of
# the block font (rule 11), without its bar.
SYMBOL_TEX = {
    '−': ('math', '-', (('cmsy10', 0x00),)), '·': ('math', r'\cdot', (('cmsy10', 0x01),)),
    '×': ('math', r'\times', (('cmsy10', 0x02),)), '∘': ('math', r'\circ', (('cmsy10', 0x0E),)),
    '≤': ('math', r'\le', (('cmsy10', 0x14),)), '≥': ('math', r'\ge', (('cmsy10', 0x15),)),
    '≈': ('math', r'\approx', (('cmsy10', 0x19),)), '∞': ('math', r'\infty', (('cmsy10', 0x31),)),
    '∈': ('math', r'\in', (('cmsy10', 0x32),)), '△': ('math', r'\bigtriangleup', (('cmsy10', 0x34),)),
    '⊥': ('math', r'\perp', (('cmsy10', 0x3F),)), '∥': ('math', r'\parallel', (('cmsy10', 0x6B),)),
    '≠': ('math', r'\neq', (('cmsy10', 0x36), ('cmr10', 0x3D))), 'π': ('math', r'\pi', (('cmmi10', 0x19),)),
    '∠': ('math', r'\angle (amssymb glyph)', (('msam10', 0x5C),)),
    '°': ('sup', r'^\circ', (('cmsy7', 0x0E),)), '′': ('sup', "'", (('cmsy7', 0x30),)),
    '″': ('sup', "''", (('cmsy7', 0x30), ('cmsy7', 0x30))),
    '²': ('sup', r'\textsuperscript{2}', (('larm0700', 0x32),)),
    '³': ('sup', r'\textsuperscript{3}', (('larm0700', 0x33),)),
    '…': ('dots', r'\textellipsis', ((FONT, 0x2E),)), '√': ('radical', r'\sqrt{0}', (('cmsy10', 0x70),)),
}


class UnsupportedGlyphError(ValueError):
    """A character of the content without a glyph: ``code``
    (``unsupported_glyph``), ``char`` and ``index``, the code-point offset of
    its grapheme in :func:`text_block_plain_text`."""

    code = 'unsupported_glyph'

    def __init__(self, char, index):
        self.char, self.index = char, index
        super().__init__(f'content: unsupported glyph U+{ord(char):04X} {char!r} at index {index} in {FONT}')

    def to_dict(self):
        return {'code': self.code, 'char': self.char, 'codepoint': f'U+{ord(self.char):04X}', 'index': self.index}


def _paragraphs(text):
    result = []
    for paragraph in text.split('\n\n'):
        runs = []
        for i, line in enumerate(paragraph.split('\n')):
            if i:
                runs.append({'kind': 'break'})
            if line:
                runs.append({'kind': 'text', 'text': line})
        result.append({'runs': runs})
    return result


def _record(value, keys, field):
    if not isinstance(value, dict) or set(value) != set(keys):
        raise ValueError(f'{field}: expected fields {", ".join(keys)}')


class TextBlockError(ValueError):
    """A structured block refusal with a JSON pointer and optional source offset."""

    def __init__(self, message, *, code='invalid_text_block', paragraph_index=None, run_index=None,
                 field=None, index=None):
        self.code, self.index = code, index
        self.paragraph_index, self.run_index = paragraph_index, run_index
        self.path = '' if paragraph_index is None else f'/paragraphs/{paragraph_index}'
        if run_index is not None:
            self.path += f'/runs/{run_index}'
        if field is not None:
            self.path += '/' + field
        location = '' if index is None else f' at index {index}'
        super().__init__(f'content{self.path}{location}: {message}')

    def to_dict(self):
        result = {'code': self.code, 'path': self.path, 'message': str(self)}
        for key, value in (('paragraphIndex', self.paragraph_index), ('runIndex', self.run_index),
                           ('index', self.index)):
            if value is not None:
                result[key] = value
        return result


def _formula(latex, paragraph_index=None, run_index=None):
    from .labels.block_math import FormulaError, validate_text_formula as validate
    try:
        return validate(latex)
    except FormulaError as exc:
        raise TextBlockError(str(exc), code='invalid_formula', field='latex', index=exc.index,
                             paragraph_index=paragraph_index, run_index=run_index) from exc


def validate_text_formula(latex):
    """Return unchanged source in the block math profile, or raise TextBlockError."""
    return _formula(latex)


def _validate_run(run, pi, ri):
    def invalid(message, field=None):
        raise TextBlockError(message, paragraph_index=pi, run_index=ri, field=field)

    if not isinstance(run, dict):
        invalid('expected a run object')
    kind = run.get('kind')
    if kind == 'break':
        if len(run) != 1:
            invalid('a break accepts only kind')
        return 1
    if kind == 'text':
        if run.keys() - {'kind', 'text', 'bold', 'italic', 'size'}:
            invalid('expected kind, text and optional bold, italic, size')
        text = run.get('text')
        if not isinstance(text, str) or not text or len(text) > MAX_CODEPOINTS or _NON_LITERAL.search(text):
            invalid('expected 1 to 20000 characters without NUL, CR, LF, tabs or surrogates', 'text')
        for key in ('bold', 'italic'):
            if key in run and not isinstance(run[key], bool):
                invalid('expected a boolean', key)
    elif kind in ('inline_math', 'display_math'):
        if run.keys() - {'kind', 'latex', 'size'}:
            invalid('expected kind, latex and optional size')
        text = _formula(run.get('latex'), pi, ri)
    else:
        invalid('expected text, break, inline_math or display_math', 'kind')
    if 'size' in run:
        try:
            _dimension(run['size'], 0.5, 4, 'size')
        except ValueError as exc:
            invalid(str(exc), 'size')
    return len(text)


def _validate_v2(paragraphs):
    """Keep authored run boundaries, optional defaults and source spelling intact."""
    if not isinstance(paragraphs, list) or not 1 <= len(paragraphs) <= MAX_PARAGRAPHS:
        raise TextBlockError('expected 1 to 200 paragraphs', field='paragraphs')
    count = 2 * (len(paragraphs) - 1)
    runs_count = formulas = 0
    result = []
    for pi, paragraph in enumerate(paragraphs):
        if not isinstance(paragraph, dict) or paragraph.keys() != {'runs'} or not isinstance(paragraph['runs'], list):
            raise TextBlockError('expected an object with a runs array', paragraph_index=pi)
        runs = paragraph['runs']
        runs_count += len(runs)
        if runs_count > MAX_CODEPOINTS:
            raise TextBlockError('at most 20000 runs', paragraph_index=pi, field='runs')
        for ri, run in enumerate(runs):
            count += _validate_run(run, pi, ri)
            if count > MAX_CODEPOINTS:
                raise TextBlockError('at most 20000 Unicode code points', paragraph_index=pi, run_index=ri)
            if run['kind'] in ('inline_math', 'display_math'):
                formulas += 1
                if formulas > MAX_FORMULAS:
                    raise TextBlockError('at most 100 formulas', paragraph_index=pi, run_index=ri)
        result.append({'runs': [dict(run) for run in runs]})
    return {'version': 'text-block/v2', 'paragraphs': result}


def text_block_plain_text(content):
    """Read validated content in source order. Math contributes its bare source."""
    def plain(run):
        if run['kind'] == 'break':
            return '\n'
        return run['text'] if run['kind'] == 'text' else run['latex']

    return '\n\n'.join(''.join(plain(r) for r in p['runs']) for p in content['paragraphs'])


def validate_text_block(content):
    """Validate literal or structured content and return a detached copy."""
    version = content.get('version') if isinstance(content, dict) else None
    if version == 'text-block/v2':
        if content.keys() != {'version', 'paragraphs'}:
            raise TextBlockError('expected fields version, paragraphs')
        return _validate_v2(content['paragraphs'])
    if isinstance(version, str) and version != 'text-block/v1':
        raise TextBlockError('expected text-block/v1 or text-block/v2', code='needs_newer_registry', field='version')
    _record(content, ('version', 'paragraphs'), 'content')
    if version != 'text-block/v1':
        raise TextBlockError('expected a version string', field='version')
    paragraphs = content['paragraphs']
    if not isinstance(paragraphs, list) or not 1 <= len(paragraphs) <= MAX_PARAGRAPHS:
        raise ValueError('content.paragraphs: 1 to 200 required')
    count, runs_count = 2 * (len(paragraphs) - 1), 0
    for paragraph in paragraphs:
        _record(paragraph, ('runs',), 'content.paragraph')
        runs = paragraph['runs']
        if not isinstance(runs, list) or len(runs) > MAX_CODEPOINTS:
            raise ValueError('content.paragraph.runs: at most 20000 required')
        runs_count += len(runs)
        if runs_count > MAX_CODEPOINTS:
            raise ValueError('content.runs: at most 20000 required')
        for run in runs:
            if not isinstance(run, dict):
                raise ValueError('content.run: text or break required')
            if run.get('kind') == 'break':
                _record(run, ('kind',), 'content.break')
                count += 1
            elif run.get('kind') == 'text':
                _record(run, ('kind', 'text'), 'content.text')
                text = run['text']
                if not isinstance(text, str) or len(text) > MAX_CODEPOINTS or _NON_LITERAL.search(text):
                    raise ValueError('content.text: normalized Unicode text without NUL, CR, LF, tabs or surrogates required')
                count += len(text)
            else:
                raise ValueError('content.run.kind: text or break required')
            if count > MAX_CODEPOINTS:
                raise ValueError('content: at most 20000 Unicode code points')
    plain = text_block_plain_text(content)
    canonical = _paragraphs(plain)
    if paragraphs != canonical:
        raise ValueError('content.paragraphs: canonical plain structure required; normalize plain input')
    return {'version': 'text-block/v1', 'paragraphs': canonical}


def normalize_text_block(text):
    """Normalize plain input as the web draft does; never interpret templates/TeX."""
    if not isinstance(text, str):
        raise ValueError('text: string required')
    if len(text) > MAX_CODEPOINTS * 2 or _INVALID.search(text):
        raise ValueError('content: at most 20000 Unicode code points without NUL or surrogates')
    text = text.replace('\r\n', '\n').replace('\r', '\n').replace('\t', '    ')
    if len(text) > MAX_CODEPOINTS:
        raise ValueError('content: at most 20000 Unicode code points')
    return validate_text_block({'version': 'text-block/v1', 'paragraphs': _paragraphs(text)})


def _dimension(value, lo, hi, field):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not lo <= value <= hi:
        raise ValueError(f'{field}: finite number from {lo} to {hi} required')
    return float(value)


def block_parameters(widthEm=30, size=1, align='left'):
    """Validate operation/layout parameters using one common set of bounds."""
    width = _dimension(widthEm, 4, 120, 'widthEm')
    size = _dimension(size, 0.5, 4, 'size')
    if not isinstance(align, str) or align not in ('left', 'center', 'right'):
        raise ValueError('align: left, center or right required')
    return width, size, align


def glyph_font(gid):
    """``(font, code)`` of a layout glyph ID."""
    return GLYPH_FONTS.get(gid, (FONT, gid))


def _glyph_metrics(gid):
    font, code = glyph_font(gid)
    return metrics()['fonts'][font]['chars'].get(code)


def _symbol(kind, parts, fonts):
    """``(advance, height, ((gid, dx, dy), …))`` in points of one symbol."""
    chars = {glyph: fonts[glyph[0]]['chars'][glyph[1]] for glyph in parts}
    ids = [_GLYPH_IDS.get(glyph, glyph[1]) for glyph in parts]
    sy = fonts['cmsy10']['params']
    if kind == 'dots':
        step = chars[parts[0]][0] + fonts[FONT]['params'][2]
        return 3 * step, chars[parts[0]][1], tuple((ids[0], k * step, 0.0) for k in range(3))
    placed, x = [], 0.0
    for gid, glyph in zip(ids, parts):
        info = chars[glyph]
        placed.append((gid, x, 0.0))
        # A math font (no interword space) adds the italic correction (rule 17).
        x += info[0] + (info[3] if not fonts[glyph[0]]['params'][1] else 0.0)
    height = max(chars[g][1] for g in parts)
    raise_ = 0.0
    if kind == 'sup':
        # Text style, not cramped: u = max(sigma14, d(x) + |sigma5| / 4).
        depth = max(0.0, *(chars[g][2] for g in parts))
        raise_ = max(sy[13], depth + abs(sy[4]) / 4)
        x += metrics()['scriptSpace']
    elif kind == 'radical':
        theta = fonts['cmex10']['params'][7]
        digit = fonts[FONT]['chars'][0x30][1]
        clear = theta + abs(theta) / 4
        excess = chars[parts[0]][2] - (digit + clear)
        if excess > 0:
            clear += excess / 2
        raise_ = digit + clear
    return x, height + raise_, tuple((gid, dx, -raise_) for gid, dx, _ in placed)


@lru_cache(maxsize=1)
def _profile():
    data = metrics()
    font = data['fonts'][FONT]
    symbols = {ch: _symbol(kind, parts, data['fonts']) for ch, (kind, _tex, parts) in SYMBOL_TEX.items()}
    version = sha256_of({'font': FONT, 'metrics': {'chars': {str(c): v for c, v in font['chars'].items()},
                                    'params': font['params']}, 'template': data['template'],
                         'profile': 'literal-glyphs/v1', 'wrap': 'greedy-hanging-space/v1', 'lineHeight': LINE_HEIGHT,
                         'graphemes': regex.__version__, 'unicode': unicodedata.unidata_version, 'characters': TEXT_CODES,
                         'symbols': {ch: list(value) for ch, value in symbols.items()},
                         'glyphs': {str(gid): [*glyph, _glyph_metrics(gid)] for gid, glyph in GLYPH_FONTS.items()}})
    ascent = max(c[1] for c in font['chars'].values()) / EM_PT
    descent = max(c[2] for c in font['chars'].values()) / EM_PT
    return font, version, ascent, descent, symbols


def _glyph(code, x, y):
    info = _glyph_metrics(code)
    if info is None:
        raise ValueError(f'content: unsupported glyph {code} in {FONT}')
    ink = [info[4] / EM_PT + x, -info[7] / EM_PT + y,
           info[6] / EM_PT + x, -info[5] / EM_PT + y] if len(info) == 8 else None
    return {'code': code, 'x': x, 'y': y, 'ink': ink}


def _glyph_chars(text):
    # NFC selects glyphs only; the artifact preserves the input spelling.
    for ch in unicodedata.normalize('NFC', text):
        yield from (ch if ch in TEXT_CODES or ch in SYMBOL_TEX or 0x21 <= ord(ch) <= 0x7e
                    else unicodedata.normalize('NFD', ch))


def _check_outline_budget(glyphs, points):
    if glyphs > MAX_SCENE_GLYPHS:
        raise ValueError(f'text.block: scene render limit is {MAX_SCENE_GLYPHS} glyphs')
    if points > MAX_SCENE_OUTLINE_POINTS:
        raise ValueError(f'text.block: scene render limit is {MAX_SCENE_OUTLINE_POINTS} outline points')


def check_render_budget(doc, block_ops):
    """Bound aggregate block work before constructing a scene or opening output."""
    if len(block_ops) > MAX_SCENE_BLOCKS:
        raise ValueError(f'text.block: scene render limit is {MAX_SCENE_BLOCKS} blocks')
    codepoints = glyphs = 0
    outline_points = 0
    symbols = _profile()[4]
    for op_id in sorted(block_ops):
        content = doc.operations[op_id]['args']['content']['value']
        plain = text_block_plain_text(content)
        codepoints += len(plain)
        if codepoints > MAX_SCENE_CODEPOINTS:
            raise ValueError(f'text.block: scene render limit is {MAX_SCENE_CODEPOINTS} Unicode code points')
        if content['version'] == 'text-block/v2':
            from .text_block_layout import render_cost
            count, points = render_cost(content)
            glyphs += count
            outline_points += points
            _check_outline_budget(glyphs, outline_points)
        else:
            for match in _GRAPHEMES.finditer(plain):
                raw = match.group()
                if raw not in (' ', '\u00a0', '\n'):
                    for char in _glyph_chars(raw):
                        count = len(symbols[char][2]) if char in symbols else 1
                        glyphs += count
                        limit = ACCENT_OUTLINE_POINTS if char in _ACCENTS else BASE_OUTLINE_POINTS
                        outline_points += count * limit
                    _check_outline_budget(glyphs, outline_points)


def _cluster(text, font, symbols, index, make_glyph=_glyph):
    chars = font['chars']
    if text in (' ', '\u00a0'):
        return font['params'][1] / EM_PT, []
    glyphs, width = [], 0.0
    base_x = base_width = base_height = 0.0
    for ch in _glyph_chars(text):
        if ch in _ACCENTS:
            code = _ACCENTS[ch]
            accent = chars[code]
            x = base_x + (base_width - accent[0] / EM_PT) / 2
            y = -(base_height - font['params'][4] / EM_PT)
            glyphs.append(make_glyph(code, x, y))
            continue
        if ch in symbols:
            advance, height, parts = symbols[ch]
            base_x, base_width, base_height = width, advance / EM_PT, height / EM_PT
            glyphs.extend(make_glyph(gid, width + dx / EM_PT, dy / EM_PT) for gid, dx, dy in parts)
            width += base_width
            continue
        code = TEXT_CODES.get(ch, ord(ch) if 0x21 <= ord(ch) <= 0x7e else None)
        if code is None or code not in chars:
            raise UnsupportedGlyphError(ch, index)
        info = chars[code]
        base_x, base_width, base_height = width, info[0] / EM_PT, info[1] / EM_PT
        glyphs.append(make_glyph(code, width, 0.0))
        width += base_width
    return width, glyphs


def _wrap(text, width, font, symbols, start):
    """Bounded linear greedy wrapping; words are measured only once."""
    clusters = []
    for match in _GRAPHEMES.finditer(text):
        raw = match.group()
        advance, glyphs = _cluster(raw, font, symbols, start + match.start())
        if advance > width + 1e-9:
            raise ValueError('widthEm: a single grapheme exceeds block width')
        clusters.append((raw, advance, glyphs))
    if not clusters:
        return [[]]
    lines, current, used = [], [], 0.0
    # Split before each word; spaces remain literal and may themselves wrap.
    index = 0
    while index < len(clusters):
        end = index + 1
        whitespace = clusters[index][0] == ' '
        while end < len(clusters) and (clusters[end][0] == ' ') == whitespace:
            end += 1
        token = clusters[index:end]
        token_width = sum(c[1] for c in token)
        if not whitespace and current and used + token_width > width + 1e-9:
            lines.append(current)
            current, used = [], 0.0
        if whitespace:
            # A separator belongs to its preceding line, even when its blank
            # advance hangs past the edge. It must never create a new row.
            current.extend(token)
            used += token_width
            index = end
            continue
        for cluster in token:
            if current and used + cluster[1] > width + 1e-9:
                lines.append(current)
                current, used = [], 0.0
            current.append(cluster)
            used += cluster[1]
        index = end
    if current:
        lines.append(current)
    return lines


def block_font_size(value):
    return _dimension(value, 0.01, 10000, 'text_style.font_size_px')


def layout_text_block(content, widthEm=30, size=1, align='left', *, text_style=None):
    """Return canonical positioned lines/glyphs; see ``docs/native/ops/text.block.md``."""
    content = validate_text_block(content)
    width, size, align = block_parameters(widthEm, size, align)
    style = {} if text_style is None else text_style
    if not isinstance(style, dict) or set(style) - {'font_size_px'}:
        raise ValueError('text_style: only font_size_px is supported')
    font_size = block_font_size(style.get('font_size_px', 16))
    if content['version'] == 'text-block/v2':
        from .text_block_layout import layout_v2
        return layout_v2(content, width, size, align, font_size)
    font, version, ascent, descent, symbols = _profile()
    lines = []
    start = 0
    for hard_line in text_block_plain_text(content).split('\n'):
        wrapped = _wrap(hard_line, width, font, symbols, start)
        start += len(hard_line) + 1
        for clusters in wrapped:
            advance = min(width, sum(c[1] for c in clusters))
            x = (width - advance) * {'left': 0, 'center': 0.5, 'right': 1}[align]
            baseline = ascent + LINE_HEIGHT * len(lines)
            glyphs, offset = [], 0.0
            for _raw, step, group in clusters:
                for glyph in group:
                    g = dict(glyph, x=glyph['x'] + offset)
                    if g['ink'] is not None:
                        a, b, c, d = g['ink']
                        g['ink'] = [a + offset, b, c + offset, d]
                    glyphs.append(g)
                offset += step
            lines.append({'text': ''.join(c[0] for c in clusters), 'x': x,
                          'baseline': baseline, 'width': advance, 'glyphs': glyphs})
    result = {'format': 'animageo-text-block-layout/v1', 'lines': lines, 'width': width,
              'height': ascent + descent + LINE_HEIGHT * (len(lines) - 1),
              'metricsVersion': version, 'size': size, 'fontSizePx': font_size}
    result['hash'] = sha256_of(result)
    return result


def drawing_glyphs(line):
    """Yield unique positioned outlines. Identical overprinted accents draw once."""
    seen = set()
    for glyph in line['glyphs']:
        key = glyph['code'], glyph['x'], glyph['y'], glyph.get('scaleX', 1), glyph.get('scaleY', 1)
        if glyph['ink'] is not None and key not in seen:
            seen.add(key)
            yield glyph


@lru_cache(maxsize=1)
def text_block_glyph_codes():
    """Drawable integer codes for either version. No TeX or Manim is needed."""
    from .labels.block_fonts import FONTS, RULE, font_metrics, glyph_code

    return frozenset(glyph_code(face, slot) for face in FONTS
                     for slot, record in font_metrics(face)['chars'].items()
                     if len(record) == 8).union(GLYPH_FONTS, (RULE,))


def text_block_glyph_paths(codes):
    """Absolute M/C path data keyed by decimal code, in em with y down."""
    allowed = text_block_glyph_codes()
    selected = set()
    for code in codes:
        if type(code) is not int or code not in allowed:
            raise ValueError('text.block: invalid glyph code')
        selected.add(code)
    if not selected:
        return {}
    from ..text_block_render import glyph_path
    return {str(code): glyph_path(code) for code in sorted(selected)}


def line_tex(line):
    """A zero-width line at 1 TeX point per em, with explicit glyph positions."""
    # A kern separates every pair of glyphs, preventing TeX ligatures. Using
    # relative kerns instead of an rlap box per glyph keeps the page node list
    # inside pdfTeX's default memory even with 60,000 visible glyphs.
    glyphs, fonts = [], {}
    cursor = 0
    for glyph in drawing_glyphs(line):
        x = round(glyph['x'] * 65536)
        font, code = glyph_font(glyph['code'])
        literal = rf'\char{code}\relax'
        if font != FONT:
            name = fonts.setdefault(font, 'tbfont' + 'abcdefghijklmnop'[list(FONT_SIZES).index(font)])
            literal = rf'{{\{name}{literal}}}'
        dy = round(-glyph['y'] * 65536)
        if dy:
            literal = rf'\raise{dy}sp\hbox{{{literal}}}'
        glyphs.append(rf'\kern{x - cursor}sp{literal}')
        cursor = x + int(_glyph_metrics(glyph['code'])[0] / EM_PT * 65536)
    glyphs.append(rf'\kern{-cursor}sp')
    # Each font at 1 TeX point per em of the block font (a 7 pt font at 0.7 pt).
    loads = ''.join(rf'\font\{name}={font} at {FONT_SIZES[font] / EM_PT:g}pt' for font, name in fonts.items())
    return rf'{{\font\tbfont={FONT} at 1pt{loads}\tbfont\hbox{{' + '%\n'.join(glyphs) + '}}'


def layout_ink(layout):
    """Union of positioned glyph ink boxes in layout coordinates, or None."""
    boxes = [[g['ink'][0] + l['x'], g['ink'][1] + l['baseline'],
              g['ink'][2] + l['x'], g['ink'][3] + l['baseline']]
             for l in layout['lines'] for g in l['glyphs'] if g['ink'] is not None]
    if not boxes:
        return None
    return [min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes)]
