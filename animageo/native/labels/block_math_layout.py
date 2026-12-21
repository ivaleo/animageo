"""Lay out the text-block math profile using the native TeX font metrics.

Dimensions are in em. Vertical glyph coordinates increase downward from the
baseline. The math classes, style indices and TFM parameters have the same
meaning as in the native label measurer.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from itertools import groupby

from .block_fonts import font_metrics, glyph, rule, shifted
from .block_math import _Atom, _CYRILLIC
from .tex import (BIN, CLOSE, FAMILIES, INNER, MATH_CHARS, MATH_SPACES, MATH_SYMBOLS,
                  OPEN, OP, ORD, PUNCT, REL, SCRIPT_STYLE, SIZE_INDEX, SPACING, TEXT_STYLE,
                  TEXT_CODES, THICK_MU, THIN_MU, MED_MU, lig_kern, metrics)

_FAMILIES = {**FAMILIES, 'bold': ('cmbx10', 'cmbx7', 'cmbx5'), 'italic': ('cmti10',) * 3}
_ALPHABETS = {'mathrm': 'rm', 'mathit': 'italic', 'mathbf': 'bold', 'mathcal': 'sy', 'mathbb': 'bm'}
_SYMBOLS = {
    **MATH_SYMBOLS,
    'angle': (ORD, 'am', 0x5C), 'triangle': (ORD, 'sy', 0x34),
    'star': (BIN, 'mi', 0x3F), 'prec': (REL, 'sy', 0x1E), 'succ': (REL, 'sy', 0x1F),
    'uparrow': (REL, 'sy', 0x22), 'downarrow': (REL, 'sy', 0x23),
    '_': (ORD, 'text', 0x5F),
}
_LITERAL = {**MATH_CHARS, "'": (ORD, 'sy', 0x30, False)}
# Standalone small glyph and the natural larger variants in cmex10.
_FENCES = {
    '(': (OPEN, 'rm', 0x28, (0x00, 0x10, 0x12, 0x20)),
    ')': (CLOSE, 'rm', 0x29, (0x01, 0x11, 0x13, 0x21)),
    '[': (OPEN, 'rm', 0x5B, (0x02, 0x68, 0x14, 0x22)),
    ']': (CLOSE, 'rm', 0x5D, (0x03, 0x69, 0x15, 0x23)),
    r'\{': (OPEN, 'sy', 0x66, (0x08, 0x6E, 0x1A, 0x28)),
    r'\}': (CLOSE, 'sy', 0x67, (0x09, 0x6F, 0x1B, 0x29)),
    r'\langle': (OPEN, 'sy', 0x68, (0x0A, 0x44, 0x1C, 0x2A)),
    r'\rangle': (CLOSE, 'sy', 0x69, (0x0B, 0x45, 0x1D, 0x2B)),
    '|': (ORD, 'sy', 0x6A, ()),
    r'\Vert': (ORD, 'sy', 0x6B, ()),
}
for _name, _base, _cls in [
    (r'\lbrace', r'\{', OPEN), (r'\rbrace', r'\}', CLOSE),
    ('<', r'\langle', OPEN), ('>', r'\rangle', CLOSE),
    (r'\vert', '|', ORD), (r'\|', r'\Vert', ORD),
    (r'\lvert', '|', OPEN), (r'\rvert', '|', CLOSE),
    (r'\lVert', r'\Vert', OPEN), (r'\rVert', r'\Vert', CLOSE),
]:
    _FENCES[_name] = (_cls, *_FENCES[_base][1:])

# TFM extensible recipes: top, repeat, bottom, optional middle. The repeat
# pieces have straight sides, so one stretched piece has the same weight as
# a stack of repeats. Curved caps and the corners keep their design size.
_EXTENSIBLE = {
    0x20: (0x30, 0x42, 0x40), 0x21: (0x31, 0x43, 0x41),
    0x22: (0x32, 0x36, 0x34), 0x23: (0x33, 0x37, 0x35),
    0x28: (0x38, 0x3E, 0x3A, 0x3C), 0x29: (0x39, 0x3E, 0x3B, 0x3D),
    0x73: (0x76, 0x75, 0x74),
}

_FUNCTIONS = frozenset('sin cos tan cot arcsin arccos arctan sec csc sinh cosh tanh exp ln log lim min max deg'.split())
_LARGE_OPS = {'sum': (0x50, 0x58), 'prod': (0x51, 0x59), 'oint': (0x48, 0x49),
              'int': (0x52, 0x5A), 'iint': (0x52, 0x5A), 'iiint': (0x52, 0x5A)}
_DISPLAY_LIMITS = frozenset({'sum', 'prod', 'lim', 'min', 'max'})
_ACCENTS = {'bar': ('rm', 0x16), 'dot': ('rm', 0x5F), 'ddot': ('rm', 0x7F),
            'hat': ('rm', 0x5E), 'tilde': ('rm', 0x7E), 'vec': ('mi', 0x7E)}
_WIDE_ACCENTS = {'widehat': (0x62, 0x63, 0x64), 'widetilde': (0x65, 0x66, 0x67)}
_EM_SCALE = (1.0, 0.7, 0.5)


@dataclass(slots=True)
class _Box:
    width: float = 0.0
    height: float = 0.0
    depth: float = 0.0
    glyphs: list[dict] = field(default_factory=list)
    italic: float = 0.0


def _compose(width, parts):
    result = _Box(width)
    for box, x, y in parts:
        result.height = max(result.height, box.height - y)
        result.depth = max(result.depth, box.depth + y)
        result.glyphs.extend(shifted(g, x, y) for g in box.glyphs)
    return result


def _char(font, code, scale=1.0):
    w, h, d, ic, *_ = font_metrics(font)['chars'][code]
    k = scale / 10
    g = glyph(font, code, scale=scale)
    return _Box(w * k, h * k, d * k, [g] if g['ink'] is not None else [], ic * k)


def _family(font, code, style):
    i = SIZE_INDEX[style]
    if font == 'cyrillic_tx':
        return _char(FAMILIES['tx'][i], code)
    if font in ('cyrillic_bold', 'cyrillic_italic'):
        face = 'labx1000' if font == 'cyrillic_bold' else 'lati1000'
        return _char(face, code, _EM_SCALE[i])
    if font == 'text':
        return _char('larm1000', code, _EM_SCALE[i])
    return _char(_FAMILIES[font][i], code, _EM_SCALE[i] if font == 'italic' else 1.0)


def _param(font, number):
    return font_metrics(font)['params'][number - 1] / 10


def _sy(style, number):
    return _param(FAMILIES['sy'][SIZE_INDEX[style]], number)


def _theta(style):
    return _param('cmex10', 8) * _EM_SCALE[SIZE_INDEX[style]]


def _space(name, style):
    if name == 'enspace':
        return 0.5
    amount = MATH_SPACES[name]
    if isinstance(amount, tuple):
        unit, value = amount
        return value * (_param('larm1000', 2) if unit == 'space' else 1)
    return amount * _sy(style, 6) / 18


def _classes(atoms):
    """TeX's binary-operator suppression before math spacing."""
    classes = [_atom_class(atom) for atom in atoms]
    previous = None
    for i, cls in enumerate(classes):
        if cls is None:
            continue
        last = OP if previous is None else classes[previous]
        if cls == BIN and last in (BIN, OP, REL, OPEN, PUNCT):
            classes[i] = ORD
        if cls in (REL, CLOSE, PUNCT) and last == BIN:
            classes[previous] = ORD
        previous = i
    if previous is not None and classes[previous] == BIN:
        classes[previous] = ORD
    return classes


def _atom_class(atom):
    if atom.kind == 'space':
        return None
    if atom.kind == 'fence':
        return _FENCES[atom.token][0]
    if atom.kind == 'literal':
        return ORD if atom.token in _CYRILLIC else _LITERAL[atom.token][0]
    if atom.kind == 'sized':
        return INNER
    if atom.kind == 'function' and atom.token in _FRACTIONS:
        return INNER
    if atom.kind == 'command':
        name = atom.token
        if name in _FUNCTIONS or name in _LARGE_OPS:
            return OP
        if name in ('ne', 'neq', 'notin', 'mapsto', 'cong'):
            return REL
        if name in ('ldots', 'cdots', 'ddots'):
            return INNER
        return _SYMBOLS.get(name, (ORD,))[0]
    return ORD


def _place_primes(atoms):
    # The editor treats an apostrophe as an atom. Fold runs of primes into
    # the preceding atom's scripts when all their scripts can be preserved.
    def is_prime(atom):
        return atom.kind == 'literal' and atom.token == "'"

    result = []
    for primes, group in groupby(atoms, key=is_prime):
        if not primes:
            result.extend(group)
            continue
        run = tuple(group)
        base = result[-1] if result else None
        subs = [atom.sub for atom in run if atom.sub]
        if base is None or base.kind == 'space' or len(subs) + bool(base.sub) > 1:
            result.extend(run)
            continue
        sup = [*base.sup]
        for atom in run:
            sup.append(_Atom('command', 'prime'))
            sup.extend(atom.sup)
        result[-1] = replace(base, sup=tuple(sup), sub=subs[0] if subs else base.sub)
    return result


def _math_list(atoms, style, alphabet):
    if any(atom.kind == 'literal' and atom.token == "'" for atom in atoms):
        atoms = _place_primes(atoms)
    classes = _classes(atoms)
    dimension = _sy(style, 6) / 18
    pen, previous, parts = 0.0, None, []
    for i, (atom, cls) in enumerate(zip(atoms, classes)):
        if cls is None:
            pen += _space(atom.token, style)
            continue
        if previous is not None:
            code = SPACING[previous][cls]
            if code == '2' or (code == '1' and style < SCRIPT_STYLE):
                pen += dimension * THIN_MU
            elif code in ('3', '4') and style < SCRIPT_STYLE:
                pen += dimension * (MED_MU if code == '3' else THICK_MU)
        nxt = atoms[i + 1] if i + 1 < len(atoms) else None
        kern = _math_kern(atom, cls, nxt, style, alphabet)
        box, char = _nucleus(atom, style, alphabet)
        if atom.sup or atom.sub:
            box = _scripts(atom, box, char, style, alphabet)
        else:
            box.width += box.italic
        parts.append((box, pen, 0))
        pen += box.width + kern
        previous = cls
    # Keep signed TeX advance until the box is positioned against its ink.
    # Clamping here would turn a leading negative kern into trailing blank
    # width and create an artificially long accent, root or fraction rule.
    return _compose(pen, parts)


def _char_spec(atom, alphabet):
    if atom.kind == 'literal':
        if atom.token in _CYRILLIC:
            family = alphabet if alphabet in ('bold', 'italic') else 'tx'
            return 'cyrillic_' + family, TEXT_CODES[atom.token]
        _, family, code, letter = _LITERAL[atom.token]
        if ((letter or atom.token.isdigit()) and alphabet in ('rm', 'bold', 'italic')) or (
                letter and alphabet in ('sy', 'bm') and atom.token.isupper()):
            family = alphabet
        return family, code
    if atom.kind == 'command' and atom.token in _SYMBOLS:
        return _SYMBOLS[atom.token][1:]
    return None


def _math_kern(atom, cls, nxt, style, alphabet):
    if cls != ORD or nxt is None or atom.sup or atom.sub:
        return 0.0
    pair = _char_spec(atom, alphabet), _char_spec(nxt, alphabet)
    if None in pair or pair[0][0] != pair[1][0]:
        return 0.0
    family, left = pair[0]
    if family in ('bold', 'italic', 'text') or family.startswith('cyrillic_'):
        return 0.0
    match = lig_kern(FAMILIES[family][SIZE_INDEX[style]], left, pair[1][1])
    return match[1] / 10 if match and match[0] == 'k' else 0.0


def _nucleus(atom, style, alphabet):
    spec = _char_spec(atom, alphabet)
    if spec is not None:
        return _family(*spec, style), True
    if atom.kind == 'fence':
        _, family, code, _ = _FENCES[atom.token]
        return _family(family, code, style), True
    if atom.kind == 'group':
        return _math_list(atom.args[0], style, alphabet), False
    if atom.kind == 'sized':
        box = _extent(_math_list(atom.args[0], style, alphabet))
        return _fenced(box, atom.token, atom.pair, style), False
    if atom.kind == 'function':
        return _extent(_construct(atom, style, alphabet)), False
    return _symbol(atom.token, style), False


def _scripts(atom, base, char, style, alphabet):
    sup_style = 2 * (style // 4) + 4 + style % 2
    sub_style = 2 * (style // 4) + 5
    sup = _math_list(atom.sup, sup_style, alphabet) if atom.sup else None
    sub = _math_list(atom.sub, sub_style, alphabet) if atom.sub else None
    if atom.kind == 'command' and atom.token in _DISPLAY_LIMITS and style < TEXT_STYLE:
        return _limits(base, sub, sup)
    height = 0.0 if char else base.height - _sy(sup_style, 18)
    depth = 0.0 if char else base.depth + _sy(sub_style, 19)
    x_height = abs(_sy(style, 5))
    space = metrics()['scriptSpace'] / 10
    pen = base.width
    boxes = [(base, 0.0, 0.0)]
    if sup is not None:
        shift = 15 if style % 2 else 13 if style < TEXT_STYLE else 14
        height = max(height, _sy(style, shift), sup.depth + x_height / 4)
    if sub is not None:
        if sup is None:
            depth = max(depth, _sy(style, 16), sub.height - 0.8 * x_height)
        else:
            depth = max(depth, _sy(style, 17))
            clearance = (height - sup.depth) - (sub.height - depth)
            if clearance < 4 * _theta(style):
                depth += 4 * _theta(style) - clearance
                extra = max(0.0, 0.8 * x_height - (height - sup.depth))
                height += extra
                depth -= extra
        boxes.append((sub, pen, depth))
    if sup is not None:
        boxes.append((sup, pen + base.italic, -height))
    return _compose(max(x + box.width for box, x, _ in boxes[1:]) + space, boxes)


def _limits(base, sub, sup):
    width = max(box.width for box in (base, sub, sup) if box is not None)
    parts = [(base, (width - base.width) / 2, 0)]
    if sub is not None:
        gap = max(_param('cmex10', 10), _param('cmex10', 12) - sub.height)
        parts.append((sub, (width - sub.width) / 2, base.depth + gap + sub.height))
    if sup is not None:
        gap = max(_param('cmex10', 9), _param('cmex10', 11) - sup.depth)
        parts.append((sup, (width - sup.width) / 2, -base.height - gap - sup.depth))
    result = _compose(width, parts)
    padding = _param('cmex10', 13)
    result.height += padding if sup is not None else 0
    result.depth += padding if sub is not None else 0
    return result


def _stretch(item, scale_x=1.0, scale_y=1.0):
    x0, y0, x1, y1 = item['ink']
    return dict(item, x=item['x'] * scale_x, y=item['y'] * scale_y,
                scaleX=item['scaleX'] * scale_x, scaleY=item['scaleY'] * scale_y,
                ink=[x0 * scale_x, y0 * scale_y, x1 * scale_x, y1 * scale_y])


def _ink(box):
    if not box.glyphs:
        return 0.0, -box.height, box.width, box.depth
    bounds = [g['ink'] for g in box.glyphs]
    return (min(b[0] for b in bounds), min(b[1] for b in bounds),
            max(b[2] for b in bounds), max(b[3] for b in bounds))


def _extent(box):
    """Include ink that crosses its nominal TeX dimensions."""
    x0, y0, x1, y1 = _ink(box)
    left = min(0.0, x0)
    result = _compose(max(box.width, x1) - left, [(box, -left, 0)]) if left else box
    result.width = max(result.width, x1 - left)
    result.height = max(result.height, -y0)
    result.depth = max(result.depth, y1)
    return result


def _extensible_glyph(recipe, size, target):
    top, repeat, bottom, *mid = (_char('cmex10', code, size) for code in recipe)
    fixed = sum(piece.height + piece.depth for piece in (top, bottom, *mid))
    fill = max(0.0, target - fixed) / (1 + len(mid))
    if fill > 1e-9:
        stretch = fill / (repeat.height + repeat.depth)
        stem = _Box(repeat.width, repeat.height * stretch, repeat.depth * stretch,
                    [_stretch(g, scale_y=stretch) for g in repeat.glyphs])
        pieces = (top, stem, *mid, stem, bottom) if mid else (top, stem, bottom)
    else:
        pieces = (top, *mid, bottom)
    y, parts = 0.0, []
    width = max(piece.width for piece in pieces)
    for piece in pieces:
        parts.append((piece, (width - piece.width) / 2, y + piece.height))
        y += piece.height + piece.depth
    return _compose(width, parts)


def _sized_glyph(base, extended, style, target):
    """Choose a natural size, an extensible recipe or a scaled delimiter."""
    scale = _EM_SCALE[SIZE_INDEX[style]]
    _, top, _, bottom = _ink(base)
    # Font ink bounds are rounded to the outlines' control points.
    tolerance = 0.02 * scale
    if bottom - top >= target - tolerance:
        return base
    for code in extended:
        base = _char('cmex10', code, scale)
        _, top, _, bottom = _ink(base)
        if bottom - top >= target - tolerance:
            return base
    recipe = _EXTENSIBLE.get(extended[-1]) if extended else None
    if recipe is not None:
        return _extensible_glyph(recipe, scale, target)
    factor = target / (bottom - top)
    return _Box(base.width, base.height * factor, base.depth * factor,
                [_stretch(g, scale_y=factor) for g in base.glyphs])


def _delimiter(token, style, target):
    if token == '.':
        return _Box(0.12)
    _, family, code, extended = _FENCES[token]
    box = _sized_glyph(_family(family, code, style), extended, style, target)
    _, top, _, bottom = _ink(box)
    return _compose(box.width, [(box, 0, -_sy(style, 22) - (top + bottom) / 2)])


def _fenced(body, left, right, style):
    axis = _sy(style, 22)
    _, top, _, bottom = _ink(body)
    target = 2 * max(-top - axis, bottom + axis)
    lhs = _delimiter(left, style, target)
    rhs = _delimiter(right, style, target)
    return _compose(lhs.width + body.width + rhs.width,
                    [(lhs, 0, 0), (body, lhs.width, 0), (rhs, lhs.width + body.width, 0)])


_FRACTIONS = {prefix + name for prefix in ('', 'd', 't') for name in ('frac', 'binom')}


def _construct(atom, style, alphabet):
    args, name = atom.args, atom.token
    if name in _ALPHABETS:
        return _math_list(args[0], style, _ALPHABETS[name])
    if name in _FRACTIONS:
        return _fraction(args, name, style, alphabet)
    if name == 'sqrt':
        return _radical(args, style, alphabet)
    return _accent(name, _extent(_math_list(args[0], style, alphabet)), style)


def _fraction(args, name, style, alphabet):
    if name.startswith('d'):
        style = 0
    elif name.startswith('t'):
        style = TEXT_STYLE
    is_binomial = name.endswith('binom')
    display = style < TEXT_STYLE
    child_style = min(6, (style // 2) * 2 + 2)
    num = _extent(_math_list(args[0], child_style + style % 2, alphabet))
    den = _extent(_math_list(args[1], child_style + 1, alphabet))
    theta = _theta(style)
    axis = _sy(style, 22)
    up = _sy(style, 8 if display else 10 if is_binomial else 9)
    down = _sy(style, 11 if display else 12)
    if is_binomial:
        gap = up - num.depth + down - den.height
        extra = max(0, (7 if display else 3) * theta - gap) / 2
        up += extra
        down += extra
    else:
        gap = (3 if display else 1) * theta + theta / 2
        up = max(up, axis + gap + num.depth)
        down = max(down, gap + den.height - axis)
    width = max(num.width, den.width)
    parts = [(num, (width - num.width) / 2, -up), (den, (width - den.width) / 2, down)]
    if is_binomial:
        return _fenced(_compose(width, parts), '(', ')', style)
    fraction = _compose(width + 0.24, [(box, x + 0.12, y) for box, x, y in parts])
    if width > 0:
        fraction.glyphs.insert(len(num.glyphs), rule(0.12, -axis - theta / 2, width, theta))
    return fraction


def _radical(args, style, alphabet):
    body = _extent(_math_list(args[0], style | 1, alphabet))
    roof = _theta(style)
    gap = roof + abs(_sy(style, 5)) / 4 if style < TEXT_STYLE else 1.25 * roof
    top = -body.height - gap - roof
    radical = _sized_glyph(_family('sy', 0x70, style), range(0x70, 0x74), style, body.depth - top)
    _, top_ink, end_ink, _ = _ink(radical)
    parts = [(radical, 0, top - top_ink), (body, radical.width, 0)]
    width = radical.width + body.width
    if len(args) == 2:
        degree = _extent(_math_list(args[1], 6, alphabet))
        x_end = radical.width * 0.55
        shift = max(0.0, degree.width - x_end)
        parts = [(degree, shift + x_end - degree.width, top * 0.55 - degree.depth),
                 *((box, x + shift, y) for box, x, y in parts)]
        width += shift
    else:
        shift = 0.0
    result = _compose(width, parts)
    start = shift + min(radical.width, end_ink) - roof / 2
    if width > start:
        result.glyphs.append(rule(start, top, width - start, roof))
    return result


def _accent(name, body, style):
    theta = _theta(style)
    if name in ('overline', 'underline'):
        if body.width <= 0:
            return body
        top = -body.height - 4 * theta if name == 'overline' else body.depth + 3 * theta
        ink = rule(0, top, body.width, theta)
        return _compose(body.width, [(body, 0, 0), (_Box(glyphs=[ink]), 0, 0)])
    if name in _ACCENTS:
        accent = _family(*_ACCENTS[name], style)
    elif name in _WIDE_ACCENTS:
        k = _EM_SCALE[SIZE_INDEX[style]]
        for code in _WIDE_ACCENTS[name]:
            accent = _char('cmex10', code, k)
            if accent.width >= body.width:
                break
    elif name in ('overleftarrow', 'overrightarrow'):
        accent = _family('sy', 0x20 if name == 'overleftarrow' else 0x21, style)
    else:
        raise RuntimeError(f'Missing math accent layout for {name!r}.')
    x0, y0, x1, y1 = _ink(accent)
    wide = name in _WIDE_ACCENTS or name in ('overrightarrow', 'overleftarrow')
    factor = max(1.0, body.width / (x1 - x0)) if wide else 1.0
    if factor > 1:
        accent.glyphs = [_stretch(g, scale_x=factor) for g in accent.glyphs]
    accent.width = (x1 - x0) * factor
    width = max(body.width, accent.width)
    return _compose(width, [(body, (width - body.width) / 2, 0),
                            (accent, (width - accent.width) / 2 - x0 * factor,
                             -body.height - theta - y1)])


def _horizontal(boxes, kern=0.0):
    pen, parts = 0.0, []
    for box in boxes:
        parts.append((box, pen, 0))
        pen += box.width + kern
    return _compose(pen - kern if boxes else 0.0, parts)


def _symbol(name, style):
    if name in _FUNCTIONS:
        return _horizontal([_family('rm', ord(c), style) for c in name])
    if name in _LARGE_OPS:
        size = _EM_SCALE[SIZE_INDEX[style]]
        box = _char('cmex10', _LARGE_OPS[name][int(style < TEXT_STYLE)], size)
        _, top, _, bottom = _ink(box)
        result = _compose(box.width, [(box, 0, -_sy(style, 22) - (top + bottom) / 2)])
        result.italic = box.italic
        if name in ('iint', 'iiint'):
            count = 2 if name == 'iint' else 3
            packed = _horizontal([result] * count, 0.06 * size)
            packed.italic = result.italic
            return packed
        return result
    if name in ('ne', 'neq', 'notin', 'mapsto', 'cong'):
        return _composite(name, style)
    if name in ('ldots', 'cdots', 'vdots', 'ddots'):
        return _dots(name, style)
    raise RuntimeError(f'Missing math symbol layout for {name!r}.')


def _composite(name, style):
    equal = _family('rm', ord('='), style)
    if name in ('ne', 'neq', 'notin'):
        base = _family('sy', 0x32, style) if name == 'notin' else equal
        slash = _family('sy', 0x36, style)
        x0, _, x1, _ = _ink(slash)
        return _compose(base.width, [(base, 0, 0), (slash, (base.width - x0 - x1) / 2, 0)])
    if name == 'mapsto':
        arrow = _family('sy', 0x21, style)
        return _compose(arrow.width, [(arrow, 0, 0), (_family('sy', 0x37, style), 0, 0)])
    sim = _family('sy', 0x18, style)
    return _compose(max(sim.width, equal.width), [(equal, 0, 0), (sim, 0, -0.3 * _EM_SCALE[SIZE_INDEX[style]])])


def _dots(name, style):
    dot = _family('mi', ord(':'), style)  # The period in OML encoding.
    _, top, _, bottom = _ink(dot)
    size = _EM_SCALE[SIZE_INDEX[style]]
    step = 0.32 * size
    if name == 'vdots':
        return _compose(dot.width, [(dot, 0, -i * step) for i in range(3)])
    if name == 'ddots':
        parts = [(dot, i * step, (i - 2) * step) for i in range(3)]
    else:
        y = -_sy(style, 22) - (top + bottom) / 2 if name == 'cdots' else 0
        parts = [(dot, i * step, y) for i in range(3)]
    return _compose(2 * step + dot.width, parts)


def typeset(atoms, display):
    box = _extent(_math_list(atoms, 0 if display else TEXT_STYLE, 'mi'))
    return box.width, box.height, box.depth, box.glyphs
