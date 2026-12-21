"""Draw the native text-block artifact with the same explicit T2A glyphs everywhere."""
from __future__ import annotations

from copy import deepcopy
import subprocess
import tempfile
from functools import lru_cache
from itertools import groupby
from pathlib import Path
from xml.etree import ElementTree

from .constants import GGB_FONT_SCALE
from .geo.lib_elements import resolve_text_position
from .native.labels.tex import metrics
from .native.text_block import (ACCENT_OUTLINE_POINTS, BASE_OUTLINE_POINTS, EM_PT, FONT, GLYPH_FONTS, _ACCENTS,
                                block_font_size, drawing_glyphs, layout_ink, layout_text_block, line_tex)
from .style.resolver import resolve


# The atlas has a fixed input: the 256 slots of the block font on page 1 and
# the symbol glyphs of the other template fonts, one font per page. Text,
# positions and style never enter its subprocesses. Cache only font paths
# globally; scene vectors stay local.
@lru_cache(maxsize=1)
def _glyph_outlines():
    pages = [(FONT, {code: code for code in range(256)})]
    for gid, (font, code) in GLYPH_FONTS.items():
        if font != pages[-1][0]:
            pages.append((font, {}))
        pages[-1][1][code] = gid
    if len({font for font, _ in pages}) != len(pages):
        raise RuntimeError('text.block: symbol glyphs must be grouped by font')
    sources = _font_paths(pages)
    outlines = {}
    for gid, path in sources.items():
        limit = ACCENT_OUTLINE_POINTS if gid in _ACCENTS.values() else BASE_OUTLINE_POINTS
        outlines[gid] = _points(path, limit)
    return outlines


def _points(path, limit):
    from manim.mobject.svg.svg_mobject import VMobjectFromSVGPath
    from svgelements import Path as SVGPath

    points = VMobjectFromSVGPath(SVGPath(path)).points
    if len(points) > limit:
        raise RuntimeError('text.block: glyph exceeds the outline budget')
    # SVG uses PostScript points, y down, at the font baseline.
    points *= [72.27 / 72 / EM_PT, -72.27 / 72 / EM_PT, 1]
    return points.astype('float32')


@lru_cache(maxsize=1)
def _structured_sources():
    """One fixed probe for all faces. Convert only requested paths to points."""
    from .native.labels.block_fonts import FONTS, font_metrics, glyph_code

    pages = [(name, {slot: glyph_code(name, slot) for slot in sorted(font_metrics(name)['chars'])})
             for name in FONTS]
    sources = _font_paths(pages)
    for gid, (face, slot) in GLYPH_FONTS.items():
        sources[gid] = sources[glyph_code(face, slot)]
    return sources


@lru_cache(maxsize=None)
def _structured_outline(code):
    from .native.labels.block_fonts import RULE, outline_limit

    if code == RULE:
        import numpy as np
        # Match the outer winding of the font outlines. Opposite winding
        # would punch holes at joints such as a radical and its vinculum.
        corners = np.array([[0, 0, 0], [0, -1, 0], [1, -1, 0], [1, 0, 0], [0, 0, 0]])
        return np.concatenate([np.linspace(a, b, 4, dtype='float32')
                               for a, b in zip(corners, corners[1:])])
    path = _structured_sources().get(code)
    if path is None:
        raise ValueError(f'text.block: no outline for glyph {code}')
    return _points(path, outline_limit(code))


def glyph_path(code):
    """Serialize exactly the same cubic control points used for rendering."""
    def point(pair):
        return f'{pair[0]:.8f} {-pair[1]:.8f}'

    result, end = [], None
    for curve in _structured_outline(code).reshape(-1, 4, 3):
        start = tuple(curve[0])
        if start != end:
            result.append('M' + point(start))
        result.append('C' + ' '.join(map(point, curve[1:])))
        end = tuple(curve[-1])
    return ' '.join(result)


def _font_paths(pages):
    """Compile only the library's font names and character slots."""
    bodies = []
    for font, codes in pages:
        boxes = [r'\hbox{\char%d}\kern1pt ' % code for code in codes]
        rows = [''.join(boxes[start:start + 16]) for start in range(0, len(boxes), 16)]
        bodies.append(r'\font\probe=' + font + r'\probe '
                      + '\n'.join(r'\noindent ' + row + r'\par' for row in rows))
    source = (r'\documentclass{article}\textheight=4000pt\textwidth=1000pt\begin{document}\pagestyle{empty} '
              + '\n\\newpage\n'.join(bodies) + r'\end{document}')
    commands = (('latex', '-no-shell-escape', '-interaction=nonstopmode', '-halt-on-error', 'atlas.tex'),
                ('dvisvgm', '--no-fonts', f'--page=1-{len(pages)}', '--output=atlas-%p.svg', 'atlas.dvi'))
    with tempfile.TemporaryDirectory(prefix='animageo_block_font_') as work:
        root = Path(work)
        (root / 'atlas.tex').write_text(source, encoding='ascii')
        for command in commands:
            try:
                # The fixed glyph set bounds the work; the generous limit only
                # stops a hung toolchain and does not fail on a busy machine.
                subprocess.run(command, cwd=work, check=True, timeout=120,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except (OSError, subprocess.SubprocessError) as exc:
                raise RuntimeError(f'text.block: could not build {FONT} outlines with {command[0]}: {exc}') from exc
        files = sorted(root.glob('atlas-*.svg'), key=lambda path: int(path.stem.rsplit('-', 1)[1]))
        if len(files) != len(pages):
            raise RuntimeError(f'text.block: the glyph atlas has {len(files)} pages, not {len(pages)}')
        svgs = [ElementTree.parse(path) for path in files]
    outlines = {}
    for (font, codes), svg in zip(pages, svgs):
        for path in svg.findall('.//{http://www.w3.org/2000/svg}defs/{http://www.w3.org/2000/svg}path'):
            code = int(path.attrib['id'].rsplit('-', 1)[1])
            if code not in codes:
                continue
            outlines[codes[code]] = path.attrib['d']
    return outlines


def _line_vectors(layout):
    """Batch positioned outlines in reading order, with bounded path sizes."""
    import numpy as np

    structured = layout['format'] == 'animageo-text-block-layout/v2'
    atlas = None if structured else _glyph_outlines()
    batches, pending = [], []
    for line in layout['lines']:
        for glyph in drawing_glyphs(line):
            code = glyph['code']
            if structured:
                points = _structured_outline(code) * np.array([glyph['scaleX'], glyph['scaleY'], 1], dtype='float32')
            elif code in atlas:
                points = atlas[code]
            else:
                raise ValueError(f'text.block: no {FONT} outline for glyph {code}')
            offset = np.array([line['x'] + glyph['x'], -line['baseline'] - glyph['y'], 0], dtype='float32')
            pending.append(points + offset)
            if len(pending) == 64:
                batches.append(np.concatenate(pending))
                pending.clear()
    if pending:
        batches.append(np.concatenate(pending))
    return batches


def _layout(scene, elem, font_size_px):
    block = elem.data._native_text_block
    cached = scene._native_block_layouts.get(elem.name)
    if cached is None or cached[:2] != (block, font_size_px):
        layout = layout_text_block(block['content'], block['widthEm'], block['size'], block['align'],
                                   text_style={'font_size_px': font_size_px})
        scene._native_block_layouts[elem.name] = deepcopy(block), font_size_px, layout
        return layout
    return cached[2]


def block_projection(scene, elem, *, ptUnit_style, ptUnit_ggb):
    """Resolve the source layout and world transform for every backend."""
    font_size_px = block_font_size(resolve(scene, elem, 'font_size_px', default=14.0))
    layout = _layout(scene, elem, font_size_px)
    em = (EM_PT * metrics()['muPerPtPerFontSize'] * layout['fontSizePx'] * GGB_FONT_SCALE
          / ptUnit_style * layout['size'])
    base = resolve_text_position(scene.geo, elem.data)
    x, y = float(base[0]), float(base[1])
    off = resolve(scene, elem, 'label_offset_px', default=None)
    if off:
        x += off[0] / ptUnit_ggb
        y += off[1] / ptUnit_ggb
    return {'layout': layout, 'emToWorld': em, 'origin': [x, y]}


def block_box(projection):
    """Bounds of the logical rectangle and any overhanging ink."""
    layout, em = projection['layout'], projection['emToWorld']
    x, y = projection['origin']
    bounds = [0, 0, layout['width'], layout['height']]
    ink = layout_ink(layout)
    if ink is not None:
        bounds = [min(bounds[0], ink[0]), min(bounds[1], ink[1]),
                  max(bounds[2], ink[2]), max(bounds[3], ink[3])]
    return x + bounds[0] * em, y - bounds[3] * em, x + bounds[2] * em, y - bounds[1] * em


def render_block(scene, elem, ctx):
    """Project cached line vectors. Anchor motion only changes the transform."""
    from manim import Rectangle, UL, VGroup, VMobject

    projection = block_projection(scene, elem, ptUnit_style=ctx.ptUnit_style, ptUnit_ggb=ctx.ptUnit_ggb)
    layout, em = projection['layout'], projection['emToWorld']
    origin = [*projection['origin'], 0]
    bounds = Rectangle(width=layout['width'] * em, height=layout['height'] * em,
                       stroke_opacity=0, fill_opacity=0)
    bounds.shift(origin - bounds.get_corner(UL))
    group = VGroup(bounds, name=elem.name)
    cached = scene._native_block_vectors.get(elem.name)
    # A mutable source is not a cache key. Reuse projected vectors on anchor
    # motion, but invalidate them when the layout or its metrics change.
    key = layout['hash']
    if cached is None or cached[0] != key:
        cached = key, _line_vectors(layout) if any(line['glyphs'] for line in layout['lines']) else []
        scene._native_block_vectors[elem.name] = cached
    if cached[1]:
        drawing = VGroup()
        for points in cached[1]:
            path = VMobject(fill_color=ctx.col_label, fill_opacity=1, stroke_width=0)
            path.points = points.astype(float)
            path.points *= em
            path.points += origin
            path._animageo_block_path = True
            drawing.add(path)
        scene._add_label_halo(drawing, ctx)
        group.add(drawing)
    group.set_z_index(ctx.zz)
    group._animageo_text_block = projection
    return group


# All spans start and end at the same point. In PDF mode we can use a
# single transform without graphicx building a stack of boxes per span.
# This also fits 20,000 individually sized runs in default pdfTeX memory.
_BLOCK_SCALE_TEX = (
    r'\def\agtbscale#1#2#3{\scalebox{#1}[#2]{#3}}'
    r'\ifdefined\pdfsetmatrix\ifnum\pdfoutput>0\relax'
    r'\def\agtbscale#1#2#3{\pdfsave\pdfsetmatrix{#1 0 0 #2}#3\pdfrestore}'
    r'\fi\fi'
)


def _structured_line_tex(line):
    """Place glyphs in zero-width boxes, sharing each consecutive scale."""
    from .native.labels.block_fonts import FONTS, RULE, glyph_slot

    def design_size(font):
        if font.endswith(('7', '0700')):
            return 7
        if font.endswith(('5', '0500')):
            return 5
        return 10

    def scale(g):
        if g['code'] == RULE:  # Rules already carry absolute width and height.
            return 1, 1
        return g['scaleX'], g['scaleY']

    loads, spans = {}, []
    for (sx, sy), group in groupby(drawing_glyphs(line), scale):
        # One graphicx transform per glyph exhausts pdfTeX's main memory
        # on long blocks. Each span starts and ends at the line origin.
        pieces = []
        cursor = 0
        for g in group:
            x, y = round(g['x'] / sx * 65536), round(-g['y'] / sy * 65536)
            if g['code'] == RULE:
                w, h = round(g['scaleX'] * 65536), round(g['scaleY'] * 65536)
                body = rf'\vrule width{w}sp height0sp depth{h}sp\kern-{w}sp'
            else:
                font, slot = glyph_slot(g['code'])
                name = 'tbfont' + chr(ord('a') + FONTS.index(font))
                if font not in loads:
                    loads[font] = rf'\font\{name}={font} at {design_size(font) / EM_PT:g}pt'
                # Cancel the actual TeX width, including its sp rounding.
                body = rf'{{\{name}\char{slot}\relax\kern-\fontcharwd\{name}{slot}\relax}}'
            if y:
                body = rf'\raise{y}sp\hbox{{{body}}}'
            pieces.append(rf'\kern{x - cursor}sp{body}')
            cursor = x
        pieces.append(rf'\kern{-cursor}sp')
        body = '%\n'.join(pieces)
        if (sx, sy) != (1, 1):
            body = rf'\agtbscale{{{sx:.9f}}}{{{sy:.9f}}}{{{body}}}'
        spans.append(body)
    return '{' + '%\n'.join(loads.values()) + '%\n' + r'\hbox{' + '%\n'.join(spans) + '}}'


def _emit_block_halo(ctx, elem, projection):
    """Stroke the projected atlas under the whole block, including math rules."""
    from .exporters.tikz.document import fmt_num
    from .labels import resolve_label_halo

    halo = resolve_label_halo(ctx.scene, elem)
    if not halo or halo['widthPx'] <= 0 or halo['opacity'] <= 0:
        return
    color = ctx.doc.color(halo['color'])
    width = fmt_num(ctx.size_pt(halo['widthPx']), 8)
    ctx.doc.line(r'\begin{scope}')
    ctx.doc.line(rf'\pgfsetstrokecolor{{{color}}}\pgfsetstrokeopacity{{{fmt_num(halo["opacity"], 6)}}}'
                 rf'\pgfsetlinewidth{{{width}pt}}\pgfsetroundjoin\pgfsetroundcap')
    unit = ctx.cm_per_mu * 72.27 / 2.54
    x, y = projection['origin']
    em = projection['emToWorld']
    pad = halo['widthPx'] / ctx.ptUnit_style / 2
    left, bottom, right, top = ctx.frame()

    def point(p):
        return rf'\pgfpoint{{{p[0] * unit:.6f}pt}}{{{p[1] * unit:.6f}pt}}'

    # Keep the same batches as the renderer for partially transparent strokes.
    for batch in _line_vectors(projection['layout']):
        paths = batch[:, :2].astype(float) * em + (x, y)
        if ctx.opt.clip:
            xmin, ymin = paths.min(axis=0)
            xmax, ymax = paths.max(axis=0)
            if xmax < left - pad or xmin > right + pad or ymax < bottom - pad or ymin > top + pad:
                continue
        prev = None
        for start, a, b, end in paths.reshape(-1, 4, 2):
            if tuple(start) != prev:
                ctx.doc.line(rf'\pgfpathmoveto{{{point(start)}}}')
            ctx.doc.line(rf'\pgfpathcurveto{{{point(a)}}}{{{point(b)}}}{{{point(end)}}}')
            prev = tuple(end)
        ctx.doc.line(r'\pgfusepath{stroke}')
    ctx.doc.line(r'\end{scope}')


def emit_block(ctx, elem, labels):
    """Explicit baseline nodes, independent of TikZ's font/reflow settings."""
    from .exporters.tikz.document import fmt_num

    projection = block_projection(ctx.scene, elem, ptUnit_style=ctx.ptUnit_style, ptUnit_ggb=ctx.ptUnit_ggb)
    layout, em = projection['layout'], projection['emToWorld']
    x, y = projection['origin']
    color = ctx.doc.color(ctx.resolve(elem, 'label_color', default='#000000'))
    # A 1pt glyph at scale=em*cm_per_mu*72.27/2.54 occupies one em in world.
    scale = em * ctx.cm_per_mu * 72.27 / 2.54
    left, bottom, right, top = ctx.frame()
    structured = layout['format'] == 'animageo-text-block-layout/v2'
    set_line = _structured_line_tex if structured else line_tex
    with ctx.part('body'):
        if structured:
            _emit_block_halo(ctx, elem, projection)
            ctx.doc.line(_BLOCK_SCALE_TEX)
        for i, line in enumerate(layout['lines']):
            # Keep the complete reading-order artifact, including clipped rows.
            if structured:
                ctx.doc.line(f'% text.block line {i}')
            else:
                ctx.doc.line(f'% text.block line {i}: {line["text"].encode("unicode_escape").decode("ascii")}')
            px, py = x + line['x'] * em, y - line['baseline'] * em
            ink = [g['ink'] for g in line['glyphs'] if g['ink'] is not None]
            if not ink:
                continue
            if ctx.opt.clip:
                x0 = px + min(b[0] for b in ink) * em
                x1 = px + max(b[2] for b in ink) * em
                y0 = py - max(b[3] for b in ink) * em
                y1 = py - min(b[1] for b in ink) * em
                if x1 < left or x0 > right or y1 < bottom or y0 > top:
                    continue
            ctx.doc.line(f'\\node[anchor=base west, inner sep=0pt, outer sep=0pt, minimum width=0pt, minimum height=0pt, text={color}, '
                         f'scale={fmt_num(scale, 9)}] at ({fmt_num(px, 9)},{fmt_num(py, 9)}) '
                         '{' + set_line(line) + '};')
