"""Per-element TikZ emitters.

Each emitter mirrors the corresponding ``AnimaGeoScene._render_<type>`` method
but writes native TikZ instead of building manim mobjects. Geometry lines are
appended to ``ctx.doc``; label nodes are collected into ``labels`` and emitted
after all geometry so they stack on top (matching ``Z_LABEL``).

Coordinates are math units (MU); the picture's ``x=/y=`` unit scales them.
Geometric radii/axes are emitted unitless (MU); fixed-size markers, widths and
fonts use absolute ``pt`` via :class:`TikzContext`.
"""
from __future__ import annotations

import math
from typing import List

import numpy as np

from ...geo.curve_sampling import (
    make_hyperbola_branch_param,
    make_parabola_param,
    marching_squares,
    sample_parametric,
    viewport_t_range_hyperbola_branch,
    viewport_t_ranges_parabola,
)
from ...geo.lib_conic import ConicType
from ...geo.lib_elements import (
    resolve_text_position, text_to_display_latex, textify_cyrillic,
)
from ...angle_marker import fit_settings, marker_extent, marker_fit
from ...mark_shapes import angle_label_overhang_px, arc_grow, arc_step_px, scene_arc_decor
from ...label_placement import compute_effective_arc_size_px
from ...style.colorspace import same_color
from .context import TikzContext, paint_part
from .document import fmt_num
from .style_map import (
    anchor_for,
    background_color,
    fill_options,
    stroke_default,
    stroke_options,
)


# ── shared helpers ──────────────────────────────────────────────────────

def _coord(ctx: TikzContext, x, y) -> str:
    return ctx.doc.coord(float(x), float(y))


def _fill_opacity(ctx: TikzContext, elem) -> float:
    try:
        return float(ctx.resolve(elem, "fill_opacity", default=0.0) or 0.0)
    except (TypeError, ValueError):
        return 0.0


def _stroke_opacity(ctx: TikzContext, elem, default=1.0) -> float:
    try:
        return float(ctx.resolve(elem, "stroke_opacity", default=default))
    except (TypeError, ValueError):
        return default


def _polyline(ctx: TikzContext, opts: str, points) -> None:
    """Emit a ``\\draw[opts] plot coordinates {...};`` from MU points."""
    if len(points) < 2:
        return
    coords = "".join(_coord(ctx, p[0], p[1]) for p in points)
    ctx.doc.line(f"\\draw[{opts}] plot coordinates {{{coords}}};")


def emit_label(ctx: TikzContext, elem, x, y, labels: List[str],
               *, default_anchor: str | None = None,
               extra_shift_pt=(0.0, 0.0)) -> None:
    """Append a ``\\node`` label for ``elem`` at MU position (x, y)."""
    if ctx.resolve(elem, "label_visible", default=False) is not True:
        return
    text = ctx.label_text(elem)
    if not text:
        return

    opts: List[str] = []
    anchor = anchor_for(ctx, elem)
    if default_anchor is not None and ctx.resolve(elem, "label_anchor", default=None) is None:
        anchor = default_anchor
    opts.append(f"anchor={anchor}")

    col = ctx.resolve(elem, "label_color", default=stroke_default(ctx))
    opts.append(f"text={ctx.doc.color(col)}")

    xshift = float(extra_shift_pt[0])
    yshift = float(extra_shift_pt[1])
    off = ctx.resolve(elem, "label_offset_px", default=None)
    if off is not None:
        xshift += ctx.offset_pt(off[0])
        yshift += ctx.offset_pt(off[1])

    auto_placed = bool(elem.style.get("_auto_placed"))
    if ctx.ggb_font_px and not auto_placed:
        # GGB descender correction (see ui.create_label): push up by 0.25 em.
        yshift += ctx.size_pt(float(ctx.ggb_font_px) * 0.25)

    p = ctx.opt.size_precision
    if abs(xshift) > 1e-6:
        opts.append(f"xshift={fmt_num(xshift, p)}pt")
    if abs(yshift) > 1e-6:
        opts.append(f"yshift={fmt_num(yshift, p)}pt")

    if ctx.opt.emit_font_size:
        fs_px = ctx.resolve(elem, "font_size_px", default=14.0)
        fpt = ctx.size_pt(fs_px)
        if fpt > 0:
            opts.append(
                f"font=\\fontsize{{{fmt_num(fpt, p)}}}{{{fmt_num(fpt * 1.2, p)}}}\\selectfont"
            )

    # P2-A: a displaced label carries a leader connector (attach → anchor, MU).
    # Emit it BEFORE the node so the thin line sits under the text.
    leader = elem.style.get("_leader") if hasattr(elem, "style") else None
    if leader is not None:
        try:
            (ax, ay), (attx, atty) = leader
            labels.append(
                f"\\draw[{ctx.doc.color(col)}, line width=0.4pt] "
                f"{_coord(ctx, attx, atty)} -- {_coord(ctx, ax, ay)};"
            )
        except Exception:
            pass

    labels.append(f"\\node[{', '.join(opts)}] at {_coord(ctx, x, y)} {{{text}}};")


def _fill_pattern(ctx: TikzContext, elem, region) -> bool:
    """Emit the ``fill_pattern`` of a region (kernel spec §9.1) and return
    ``False``, or return ``True`` for ``solid`` (the caller fills as usual).
    The segments and dots are those of the renderer (:mod:`animageo.hatch`),
    in scene units like every coordinate here."""
    from ... import hatch as _hatch

    pattern = ctx.resolve(elem, "fill_pattern", default="solid") or "solid"
    if pattern == "solid" or pattern not in _hatch.FILL_PATTERNS:
        return True
    if pattern == "none":
        return False
    spec = _hatch.hatch_spec(lambda e, k, d=None: ctx.resolve(e, k, default=d), elem, ctx.ptUnit_style)
    col = spec["color"] or ctx.resolve(elem, "stroke", default=stroke_default(ctx))
    opts = [f"draw={ctx.doc.color(col)}" if pattern != "dots" else f"fill={ctx.doc.color(col)}"]
    if spec["opacity"] < 1.0:
        opts.append(f"{'draw' if pattern != 'dots' else 'fill'} opacity={fmt_num(spec['opacity'], 3)}")
    if pattern == "dots":
        r = ctx.doc.num(spec["dot_radius_mu"])
        dots = _hatch.hatch_dots(region, spec["angle"], spec["spacing_mu"])
        if dots and spec["dot_radius_mu"] > 0.0:
            path = " ".join(f"{_coord(ctx, x, y)} circle ({r})" for x, y in dots)
            with ctx.part("fill"):
                ctx.doc.line(f"\\fill[{', '.join(opts)}] {path};")
        return False
    opts.append(f"line width={fmt_num(ctx.size_pt(spec['width_px']), ctx.opt.size_precision)}pt")
    segs = _hatch.pattern_segments(region, pattern, spec["angle"], spec["spacing_mu"])
    if segs:
        path = " ".join(f"{_coord(ctx, x0, y0)} -- {_coord(ctx, x1, y1)}" for x0, y0, x1, y1 in segs)
        with ctx.part("fill"):
            ctx.doc.line(f"\\draw[{', '.join(opts)}] {path};")
    return False


def _combined_fill_stroke(ctx: TikzContext, elem, *, fill_default=None) -> str:
    """Options for a path that is both filled (if opacity>0) and stroked."""
    opts = stroke_options(ctx, elem)
    if _fill_opacity(ctx, elem) > 0:
        opts += ", " + fill_options(ctx, elem, color_default=fill_default)
    return opts


# ── points ──────────────────────────────────────────────────────────────

def emit_point(ctx: TikzContext, elem, labels: List[str]) -> None:
    rendering = ctx.scene.style.rendering
    display = rendering.get("points_display")
    x, y = float(elem.data.coords[0]), float(elem.data.coords[1])

    from ...mark_shapes import scene_point_size_px
    size_px = scene_point_size_px(ctx.scene, elem, ctx.resolve(elem, "size_px", default=ctx.scene.style.dot_size))
    R = ctx.size_pt(float(size_px) / 2)
    shape = ctx.resolve(elem, "point_shape", default="circle")
    scol = ctx.resolve(elem, "stroke", default=stroke_default(ctx))

    if display != "only_labels" and R > 0:
        stroke = stroke_options(ctx, elem, with_cap=False, with_dash=False)
        fill = f"fill={ctx.doc.color(ctx.resolve(elem, 'fill', default=scol))}"
        fop = _fill_opacity(ctx, elem)
        if fop <= 0:
            fop = 1.0  # a point marker is filled by default
        if fop < 1.0:
            fill += f", fill opacity={fmt_num(fop, 3)}"
        opts = f"{stroke}, {fill}"
        _emit_marker(ctx, x, y, R, shape, opts, stroke)
        hole = hole_path(ctx, elem)
        if hole and ctx.sheet is not None:      # a hollow point: its hole in the colour of the sheet
            ctx.doc.line(f"\\fill[fill={ctx.doc.color(ctx.sheet)}] {hole};")

    if display != "only_points":
        emit_label(ctx, elem, x, y, labels)


def hole_path(ctx: TikzContext, elem):
    """The path of the hole of a hollow point (``point_fill: hollow``,
    :func:`animageo.mark_shapes.point_hole` — its shape at half the size), or
    ``None``."""
    from ...geo.lib_elements import Point
    from ...mark_shapes import point_hole, scene_point_size_px
    if not isinstance(elem.data, Point):
        return None
    if ctx.scene.style.rendering.get("points_display") == "only_labels":
        return None
    size_px = scene_point_size_px(ctx.scene, elem,
                                  float(ctx.resolve(elem, "size_px", default=ctx.scene.style.dot_size) or 0.0))
    shape = ctx.resolve(elem, "point_shape", default="circle")
    if point_hole(shape, size_px, ctx.resolve(elem, "point_fill", default="solid")) is None:
        return None
    x, y = float(elem.data.coords[0]), float(elem.data.coords[1])
    return _marker_path(ctx, x, y, ctx.size_pt(size_px / 4), shape)


def _marker_path(ctx, x, y, R, shape):
    """The closed path of a filled marker (not a cross or a plus)."""
    if shape == "square":
        h = R / math.sqrt(2)
        return f"{_shift(-h, -h, x, y, ctx)} rectangle {_shift(h, h, x, y, ctx)}"
    if shape == "diamond":
        pts = [_shift(0, R, x, y, ctx), _shift(R, 0, x, y, ctx), _shift(0, -R, x, y, ctx), _shift(-R, 0, x, y, ctx)]
        return f"{' -- '.join(pts)} -- cycle"
    if shape in ("triangle_up", "triangle_down", "triangle_left", "triangle_right"):
        base = {"triangle_up": 90, "triangle_down": -90, "triangle_left": 180, "triangle_right": 0}[shape]
        pts = [_shift(R * math.cos(math.radians(base + 120 * k)), R * math.sin(math.radians(base + 120 * k)),
                      x, y, ctx) for k in range(3)]
        return f"{' -- '.join(pts)} -- cycle"
    return f"({ctx.doc.num(x)},{ctx.doc.num(y)}) circle ({fmt_num(R, 3)}pt)"


def _shift(dx_pt, dy_pt, x, y, ctx) -> str:
    return f"([shift={{({fmt_num(dx_pt, 3)}pt,{fmt_num(dy_pt, 3)}pt)}}]{ctx.doc.num(x)},{ctx.doc.num(y)})"


def _emit_marker(ctx, x, y, R, shape, opts, stroke_only):
    if shape == "cross":
        ctx.doc.line(f"\\draw[{stroke_only}] {_shift(-R, R, x, y, ctx)} -- {_shift(R, -R, x, y, ctx)};")
        ctx.doc.line(f"\\draw[{stroke_only}] {_shift(-R, -R, x, y, ctx)} -- {_shift(R, R, x, y, ctx)};")
        return
    if shape == "plus":
        ctx.doc.line(f"\\draw[{stroke_only}] {_shift(-R, 0, x, y, ctx)} -- {_shift(R, 0, x, y, ctx)};")
        ctx.doc.line(f"\\draw[{stroke_only}] {_shift(0, -R, x, y, ctx)} -- {_shift(0, R, x, y, ctx)};")
        return
    # the circle (by default) at an absolute pt radius: a fixed marker
    ctx.doc.line(f"\\draw[{opts}] {_marker_path(ctx, x, y, R, shape)};")


# ── tick decorations (segments / vectors) ────────────────────────────────

@paint_part("ticks")
def _emit_ticks(ctx: TikzContext, elem, p1, p2, normal, labels=None) -> None:
    num = int(ctx.resolve(elem, "tick_count", default=0) or 0)
    if num <= 0:
        return
    delta = np.asarray(p2, float) - np.asarray(p1, float)
    dn = float(np.linalg.norm(delta))
    nn = float(np.linalg.norm(normal))
    if dn < 1e-9 or nn < 1e-9:
        return
    v = delta / dn
    n = np.asarray(normal, float) / nn

    ps = ctx.ptUnit_style
    length_mu = float(ctx.resolve(elem, "tick_length_px", default=0.0) or 0.0) / ps
    shift_mu = float(ctx.resolve(elem, "tick_shift_px", default=0.0) or 0.0) / ps
    width_px = ctx.resolve(elem, "tick_width_px", default=0.0) or 0.0
    if length_mu <= 0:
        return
    m = (np.asarray(p1, float) + np.asarray(p2, float)) / 2
    # ticks end butt, whatever the cap of their segment (as the renderer draws them)
    opts = stroke_options(ctx, elem, width_px=width_px, with_cap=False, with_dash=False,
                          color_override=getattr(elem, '_native_mark_stroke', None), extra=['line cap=butt'])
    half = n * length_mu / 2
    for i in range(num):
        d = shift_mu * ((1 - num) * 0.5 + i)
        c = m + v * d
        a = c + half
        b = c - half
        ctx.doc.line(f"\\draw[{opts}] {_coord(ctx, a[0], a[1])} -- {_coord(ctx, b[0], b[1])};")


# ── 1D primitives ─────────────────────────────────────────────────────────

def emit_segment(ctx: TikzContext, elem, labels: List[str]) -> None:
    from ...mark_shapes import scene_segment_arrow, segment_arrow
    p1, p2 = elem.data.endpoints
    opts = stroke_options(ctx, elem)
    a, b, tips = p1, p2, []
    head, length_px, width_px = scene_segment_arrow(ctx.scene, elem)
    geometry = None if head == "none" else segment_arrow(p1, p2, head, length_px, width_px, ctx.ptUnit_style)
    if geometry is not None:            # the stem between the bases of the heads
        a, b, tips = geometry
    ctx.doc.line(f"\\draw[{opts}] {_coord(ctx, a[0], a[1])} -- {_coord(ctx, b[0], b[1])};")
    _emit_heads(ctx, elem, tips)
    _emit_ticks(ctx, elem, p1, p2, elem.data.normal)
    m = (np.asarray(p1, float) + np.asarray(p2, float)) / 2
    _emit_chevrons(ctx, elem, m, np.asarray(p2, float) - np.asarray(p1, float))
    emit_label(ctx, elem, m[0], m[1], labels)


@paint_part("stroke")
def _emit_heads(ctx: TikzContext, elem, tips) -> None:
    """Filled heads ``[Tx, Ty, B1x, B1y, B2x, B2y]`` in the stroke of
    ``elem``."""
    if not tips:
        return
    col = ctx.resolve(elem, "stroke", default=stroke_default(ctx))
    opts = [f"fill={ctx.doc.color(col)}"]
    op = _stroke_opacity(ctx, elem)
    if op < 1.0:
        opts.append(f"fill opacity={fmt_num(op, 3)}")
    for tip in tips:
        ctx.doc.line(f"\\fill[{', '.join(opts)}] {_coord(ctx, tip[0], tip[1])} -- {_coord(ctx, tip[2], tip[3])} "
                     f"-- {_coord(ctx, tip[4], tip[5])} -- cycle;")


@paint_part("parallel")
def _emit_chevrons(ctx: TikzContext, elem, mid, direction, ticks=True) -> None:
    """The chevrons of a parallel line (``mark_shapes.scene_chevrons``):
    solid, butt, mitred, in the stroke of ``elem`` or that of the parallel
    mark that gives them."""
    from ...mark_shapes import scene_chevrons
    chevrons = scene_chevrons(ctx.scene, elem, mid, direction, ctx.ptUnit_style, ticks=ticks)
    if not chevrons:
        return
    opts = stroke_options(ctx, elem, with_dash=False, with_cap=False, extra=["line join=miter"],
                          color_override=getattr(elem, '_native_parallel_stroke', None))
    for x0, y0, tx, ty, x1, y1 in chevrons:
        ctx.doc.line(f"\\draw[{opts}] {_coord(ctx, x0, y0)} -- {_coord(ctx, tx, ty)} -- {_coord(ctx, x1, y1)};")


def emit_line(ctx: TikzContext, elem, labels: List[str]) -> None:
    left, bottom, right, top = ctx.viewport()
    endpoints = elem.data.get_endpoints([(left, bottom), (right, top)])
    if endpoints is None:
        return
    p1, p2 = endpoints
    opts = stroke_options(ctx, elem)
    ctx.doc.line(f"\\draw[{opts}] {_coord(ctx, p1[0], p1[1])} -- {_coord(ctx, p2[0], p2[1])};")
    m = (np.asarray(p1, float) + np.asarray(p2, float)) / 2
    _emit_chevrons(ctx, elem, m, elem.data.direction, ticks=False)
    emit_label(ctx, elem, m[0], m[1], labels)


# Ray shares Line's viewport clipping.
emit_ray = emit_line


def emit_vector(ctx: TikzContext, elem, labels: List[str]) -> None:
    p1, p2 = elem.data.endpoints
    # Plain ``->`` needs no library, so snippets stay self-contained. Users who
    # load ``arrows.meta`` can restyle via the picture's default arrow option.
    opts = stroke_options(ctx, elem, extra=["->"])
    ctx.doc.line(f"\\draw[{opts}] {_coord(ctx, p1[0], p1[1])} -- {_coord(ctx, p2[0], p2[1])};")
    normal = np.array([p1[1] - p2[1], p2[0] - p1[0]])
    _emit_ticks(ctx, elem, p1, p2, normal)
    m = (np.asarray(p1, float) + np.asarray(p2, float)) / 2
    _emit_chevrons(ctx, elem, m, np.asarray(p2, float) - np.asarray(p1, float))
    emit_label(ctx, elem, m[0], m[1], labels)


# ── round primitives ─────────────────────────────────────────────────────

def emit_circle(ctx: TikzContext, elem, labels: List[str]) -> None:
    cx, cy = float(elem.data.center[0]), float(elem.data.center[1])
    r = float(elem.data.radius)
    path = f"({ctx.doc.num(cx)},{ctx.doc.num(cy)}) circle ({ctx.doc.num(r)})"
    solid = _fill_pattern(ctx, elem, {"circle": (cx, cy, r)})
    if ctx.split_parts:
        _closed_path(ctx, elem, path, solid=solid)
    else:
        opts = _combined_fill_stroke(ctx, elem, fill_default=ctx.scene.style.background) if solid else stroke_options(ctx, elem)
        ctx.doc.line(f"\\draw[{opts}] {path};")


def _closed_path(ctx, elem, path, *, solid=True, extra=""):
    if solid and _fill_opacity(ctx, elem) > 0:
        ctx.doc.line(f"\\fill[{fill_options(ctx, elem)}{extra}] {path};")
    ctx.doc.line(f"\\draw[{stroke_options(ctx, elem)}{extra}] {path};")


def _arc_start(cx, cy, r, a_rad):
    return cx + r * math.cos(a_rad), cy + r * math.sin(a_rad)


def emit_arc(ctx: TikzContext, elem, labels: List[str]) -> None:
    cx, cy = float(elem.data.center[0]), float(elem.data.center[1])
    r = float(elem.data.radius)
    a1, a2 = elem.data.angles
    if ctx.split_parts and type(elem.data).__name__ == "Arc":
        from ...fill_order import arc_sweep
        a2 = a1 + arc_sweep(elem.data, mode=ctx.scene._fill_order_mode())
    a1d, a2d = math.degrees(a1), math.degrees(a2)
    sx, sy = _arc_start(cx, cy, r, a1)
    if _fill_opacity(ctx, elem) > 0:
        fopts = fill_options(ctx, elem)
        ctx.doc.line(
            f"\\fill[{fopts}] {_coord(ctx, sx, sy)} arc ({ctx.doc.num(a1d)}:{ctx.doc.num(a2d)}:{ctx.doc.num(r)}) -- cycle;"
        )
    opts = stroke_options(ctx, elem)
    ctx.doc.line(
        f"\\draw[{opts}] {_coord(ctx, sx, sy)} arc ({ctx.doc.num(a1d)}:{ctx.doc.num(a2d)}:{ctx.doc.num(r)});"
    )
    mid = (a1 + a2) / 2
    lx, ly = _arc_start(cx, cy, r + 0.7, mid)
    emit_label(ctx, elem, lx, ly, labels, default_anchor="center")


def emit_circlesegment(ctx: TikzContext, elem, labels: List[str]) -> None:
    cx, cy = map(float, elem.data.center)
    r = float(elem.data.radius)
    a0, a1 = elem.data.angles
    sx, sy = _arc_start(cx, cy, r, a0)
    path = (f"{_coord(ctx, sx, sy)} arc ({ctx.doc.num(math.degrees(a0))}:"
            f"{ctx.doc.num(math.degrees(a1))}:{ctx.doc.num(r)}) -- cycle;")
    solid = _fill_pattern(ctx, elem, {'circlesegment': (cx, cy, r, a0, a1)})
    if solid and _fill_opacity(ctx, elem) > 0:
        ctx.doc.line(f"\\fill[{fill_options(ctx, elem)}] {path}")
    ctx.doc.line(f"\\draw[{stroke_options(ctx, elem, with_dash=False, with_cap=False)}] {path}")
    label_radius = r * (1 + math.cos((a1 - a0) / 2)) / 2
    lx, ly = _arc_start(cx, cy, label_radius, (a0 + a1) / 2)
    emit_label(ctx, elem, lx, ly, labels, default_anchor='center')


def emit_circlesector(ctx: TikzContext, elem, labels: List[str]) -> None:
    cx, cy = float(elem.data.center[0]), float(elem.data.center[1])
    r = float(elem.data.radius)
    a1, a2 = elem.data.angles
    a1d, a2d = math.degrees(a1), math.degrees(a2)
    sx, sy = _arc_start(cx, cy, r, a1)
    solid = _fill_pattern(ctx, elem, {"sector": (cx, cy, r, float(a1), float(a2))})
    if solid and _fill_opacity(ctx, elem) > 0:
        fopts = fill_options(ctx, elem)
        ctx.doc.line(
            f"\\fill[{fopts}] ({ctx.doc.num(cx)},{ctx.doc.num(cy)}) -- {_coord(ctx, sx, sy)} "
            f"arc ({ctx.doc.num(a1d)}:{ctx.doc.num(a2d)}:{ctx.doc.num(r)}) -- cycle;"
        )
    opts = stroke_options(ctx, elem)
    if ctx.resolve(elem, "sector_sides", default=False) is True:
        ctx.doc.line(
            f"\\draw[{opts}] ({ctx.doc.num(cx)},{ctx.doc.num(cy)}) -- {_coord(ctx, sx, sy)} "
            f"arc ({ctx.doc.num(a1d)}:{ctx.doc.num(a2d)}:{ctx.doc.num(r)}) -- cycle;"
        )
    else:
        ctx.doc.line(
            f"\\draw[{opts}] {_coord(ctx, sx, sy)} arc ({ctx.doc.num(a1d)}:{ctx.doc.num(a2d)}:{ctx.doc.num(r)});"
        )
    mid = (a1 + a2) / 2
    lx = cx + r * 0.7 * math.cos(mid)
    ly = cy + r * 0.7 * math.sin(mid)
    emit_label(ctx, elem, lx, ly, labels, default_anchor="center")


# ── polygon ───────────────────────────────────────────────────────────────

def emit_polygon(ctx: TikzContext, elem, labels: List[str]) -> None:
    verts = elem.data.vertices
    chain = " -- ".join(_coord(ctx, v[0], v[1]) for v in verts)
    solid = _fill_pattern(ctx, elem, {"polygon": [(float(v[0]), float(v[1])) for v in verts]})
    if solid and _fill_opacity(ctx, elem) > 0:
        ctx.doc.line(f"\\fill[{fill_options(ctx, elem)}] {chain} -- cycle;")
    if _stroke_opacity(ctx, elem, default=0.0) > 0:
        ctx.doc.line(f"\\draw[{stroke_options(ctx, elem)}] {chain} -- cycle;")
    if ctx.resolve(elem, "label_visible", default=False) is True:
        c = np.mean(verts, axis=0)
        emit_label(ctx, elem, c[0], c[1], labels, default_anchor="center")


def _region_path(ctx: TikzContext, value) -> str:
    """The rings of a region value as one TikZ path: a line piece ``--``, an
    arc ``arc (start:end:r)`` in its direction, a graph ``--`` through its
    points; each ring ends with ``-- cycle``."""
    from ...native.kernel.region import arc_sweep

    parts = []
    for ring, kinds in zip(value["rings"], value["shape"]):
        x0, y0 = ring[0][0]
        out = [_coord(ctx, x0, y0)]
        for piece, (kind, _source) in zip(ring, kinds):
            if kind == "line":
                out.append(f"-- {_coord(ctx, piece[1][0], piece[1][1])}")
            elif kind in ("ccw", "cw"):
                t0, sweep = arc_sweep(piece, kind)
                out.append(f"arc ({ctx.doc.num(math.degrees(t0))}:{ctx.doc.num(math.degrees(t0 + sweep))}:"
                           f"{ctx.doc.num(piece[2][2])})")
            else:
                out.extend(f"-- {_coord(ctx, x, y)}" for x, y in piece[1:])
        parts.append(" ".join(out) + " -- cycle")
    return " ".join(parts)


def emit_region(ctx: TikzContext, elem, labels: List[str]) -> None:
    """A region (registry 1.9): the rings filled by the even-odd rule (outer
    rings counterclockwise, holes clockwise, so it agrees with the nonzero
    fill of the renderer), the hatch of :mod:`animageo.hatch` over the
    flattened rings, the stroke only when it is seen."""
    value = elem.data.native_value
    path = _region_path(ctx, value)
    solid = _fill_pattern(ctx, elem, {"rings": elem.data.flattened()})
    if solid and _fill_opacity(ctx, elem) > 0:
        ctx.doc.line(f"\\fill[{fill_options(ctx, elem)}, even odd rule] {path};")
    try:
        width = float(ctx.resolve(elem, "stroke_width_px", default=0.0) or 0.0)
    except (TypeError, ValueError):
        width = 0.0
    if _stroke_opacity(ctx, elem, default=0.0) > 0 and width > 0:
        ctx.doc.line(f"\\draw[{stroke_options(ctx, elem, with_cap=False)}] {path};")
    if ctx.resolve(elem, "label_visible", default=False) is True:
        from ...native.kernel.region import label_anchor
        spot = label_anchor(value)
        if spot is not None:
            emit_label(ctx, elem, spot[0], spot[1], labels, default_anchor="center")


# ── angle ─────────────────────────────────────────────────────────────────

def emit_angle(ctx: TikzContext, elem, labels: List[str]) -> None:
    data = elem.data
    ps = ctx.ptUnit_style
    angle = float(data.size)
    angle_range = ctx.resolve(elem, "angle_range", default="minor") or "minor"
    is_clockwise = False
    if angle_range == "minor" and angle > math.pi:
        is_clockwise = True
        angle = 2 * math.pi - angle
    elif angle_range == "reflex" and angle < math.pi:
        is_clockwise = True
        angle = 2 * math.pi - angle

    arc_size_resolved = ctx.resolve(elem, "arc_size_px", default=17.0)
    auto_radius = ctx.resolve(elem, "auto_radius", default=True)
    r = compute_effective_arc_size_px(
        elem, data, ctx.scene, base_px=arc_size_resolved,
        angle_range=angle_range, auto_radius=auto_radius,
    ) / ps
    arc_shift_mu = float(ctx.resolve(elem, "arc_shift_px", default=0.0) or 0.0) / ps
    explicit = bool(getattr(elem, '_native_mark_explicit', False))
    tick_count = int(ctx.resolve(elem, "tick_count", default=1) or (0 if explicit else 1))
    decor = scene_arc_decor(ctx.scene, elem)
    arc_capped = False
    if not decor.plain:                 # kinds of marks: the step of waves, no arcs for none
        tick_count = int(ctx.resolve(elem, "tick_count", default=1) or 0)
        arc_shift_mu = float(arc_step_px(decor, float(ctx.resolve(elem, "arc_shift_px", default=0.0) or 0.0),
                                         tick_count)) / ps
        r, arc_capped = arc_grow(decor, r * ps, arc_shift_mu * ps, tick_count, angle)   # the floors of legibility
        r /= ps
    r += ((max(1, tick_count) if explicit else tick_count) - 1) * arc_shift_mu
    if r < 0.001:
        r = 0.2

    px, py = float(data.vertex[0]), float(data.vertex[1])
    if is_clockwise:
        a0 = math.atan2(data.side2[1], data.side2[0])
    else:
        a0 = float(data.start_angle)
    a1 = a0 + angle
    a0d, a1d = math.degrees(a0), math.degrees(a1)

    right_marker = ctx.resolve(elem, "right_angle_marker", default=None)
    if explicit:
        right_marker = False
    if right_marker is None:            # a decorated marker is arcs
        right_marker = bool(np.isclose(angle, math.pi / 2)) and not decor.forces_arcs
    # rendering.angle_marker_fit: the marker of the renderer (its mode, square
    # and arcs), moved in to fit the sides or not drawn; the label at its extent
    fitted = fit_settings(ctx.scene) is not None
    hidden = False
    arcs_drawn = max(0 if explicit else 1, tick_count) if decor.plain else tick_count
    r_label = None
    if fitted:
        extent = marker_extent(ctx.scene, elem)
        fit = marker_fit(ctx.scene, elem, extent)
        right_marker = extent.right
        r = ((extent.label_px if extent.right else extent.outer_px) - fit.delta_px) / ps
        r_label = (extent.label_px - fit.delta_px) / ps
        hidden = fit.hidden
        arcs_drawn = extent.count
    elif not right_marker and not decor.plain and arcs_drawn > 0:
        r_label = r + angle_label_overhang_px(decor) / ps        # past the ticks and the wave
    decoration_opts = stroke_options(ctx, elem, with_dash=False,
                                    color_override=getattr(elem, '_native_mark_stroke', None))

    # a fill of the background colour is no fill (as the renderer, 1.11.0rc3)
    has_fill = _fill_opacity(ctx, elem) > 0 and not same_color(
        ctx.resolve(elem, "fill", default=background_color(ctx)), background_color(ctx))

    if hidden:
        pass
    elif right_marker:
        right_size_px = ctx.resolve(elem, "right_angle_size_px", default=arc_size_resolved)
        rr = r if fitted else float(right_size_px) / math.sqrt(2) / ps
        s1 = np.asarray(data.side1, float)
        s2 = np.asarray(data.side2, float)
        n1 = s1 * (rr / np.linalg.norm(s1))
        n2 = s2 * (rr / np.linalg.norm(s2))
        p0 = np.array([px, py])
        p1 = p0 + n1
        p2 = p1 + n2
        p3 = p0 + n2
        if _fill_pattern(ctx, elem, {"polygon": [tuple(p0), tuple(p1), tuple(p2), tuple(p3)]}) and has_fill:
            ctx.doc.line(
                f"\\fill[{fill_options(ctx, elem)}] {_coord(ctx, *p0)} -- {_coord(ctx, *p1)} "
                f"-- {_coord(ctx, *p2)} -- {_coord(ctx, *p3)} -- cycle;"
            )
        ctx.doc.line(
            f"\\draw[{decoration_opts}] "
            f"{_coord(ctx, *p1)} -- {_coord(ctx, *p2)} -- {_coord(ctx, *p3)};"
        )
    else:
        sx, sy = _arc_start(px, py, r, a0)
        if _fill_pattern(ctx, elem, {"sector": (px, py, r, a0, a1)}) and has_fill:
            ctx.doc.line(
                f"\\fill[{fill_options(ctx, elem)}] ({ctx.doc.num(px)},{ctx.doc.num(py)}) -- "
                f"{_coord(ctx, sx, sy)} arc ({ctx.doc.num(a0d)}:{ctx.doc.num(a1d)}:{ctx.doc.num(r)}) -- cycle;"
            )
        opts = decoration_opts
        if not decor.plain:
            _emit_arc_marks(ctx, elem, decor, (px, py), [r - i * arc_shift_mu for i in range(arcs_drawn)],
                            a0, angle, is_clockwise, opts, arc_capped)
            arcs_drawn = 0
        for i in range(arcs_drawn):
            ri = r - i * arc_shift_mu
            if ri <= 0:
                continue
            ax, ay = _arc_start(px, py, ri, a0)
            ctx.doc.line(
                f"\\draw[{opts}] {_coord(ctx, ax, ay)} arc "
                f"({ctx.doc.num(a0d)}:{ctx.doc.num(a1d)}:{ctx.doc.num(ri)});"
            )

    if ctx.resolve(elem, "label_visible", default=False) is True:
        lr_px = ctx.resolve(elem, "label_radial_offset_px", default=0.0) or 0.0
        rl = (r if r_label is None else r_label) + float(lr_px) / ps
        mid = (a0 + a1) / 2
        lx = px + rl * math.cos(mid)
        ly = py + rl * math.sin(mid)
        emit_label(ctx, elem, lx, ly, labels, default_anchor="center")


def _emit_arc_marks(ctx: TikzContext, elem, decor, vertex, radii, start, span, flipped, opts, capped=False) -> None:
    """The decorated arcs of an angle (``mark_shapes.angle_marks``, as the
    renderer's ``_append_arc_marks``): waves as plotted polylines, dashes
    fitted to each arc as a ``dash pattern``, the ticks across them (butt) in
    the colour of the marks ``opts``; the heads filled in the stroke."""
    from ...mark_shapes import angle_marks
    ps = ctx.ptUnit_style
    marks = angle_marks(vertex, radii, start, span, flipped, decor, ps, capped)
    p = ctx.opt.size_precision
    for arc in marks.arcs:
        if arc.points is not None:
            _polyline(ctx, opts, arc.points)
            continue
        arc_opts = opts
        if arc.dash is not None:
            lengths = [ctx.size_pt(v * ps) for v in arc.dash.lengths]
            pattern = " ".join(f"{'on' if i % 2 == 0 else 'off'} {fmt_num(v, p)}pt" for i, v in enumerate(lengths))
            arc_opts += f", line cap=butt, dash pattern={pattern}"
            if arc.dash.offset:
                arc_opts += f", dash phase={fmt_num(ctx.size_pt(arc.dash.offset * ps), p)}pt"
        a0d, a1d = math.degrees(arc.start), math.degrees(arc.start + arc.span)
        ax, ay = _arc_start(vertex[0], vertex[1], arc.radius, arc.start)
        ctx.doc.line(f"\\draw[{arc_opts}] {_coord(ctx, ax, ay)} arc "
                     f"({ctx.doc.num(a0d)}:{ctx.doc.num(a1d)}:{ctx.doc.num(arc.radius)});")
    for x1, y1, x2, y2 in marks.ticks:
        ctx.doc.line(f"\\draw[{opts}, line cap=butt] {_coord(ctx, x1, y1)} -- {_coord(ctx, x2, y2)};")
    _emit_heads(ctx, elem, marks.tips)


# ── conic / function / implicit / locus ──────────────────────────────────

def emit_conic(ctx: TikzContext, elem, labels: List[str]) -> None:
    conic = elem.data
    ctype = conic.type
    if ctype == ConicType.EMPTY:
        return
    left, bottom, right_x, top_y = ctx.viewport()
    viewport = (left, bottom, right_x, top_y)
    segment_mu = 3.0 / ctx.ptUnit

    if ctype == ConicType.POINT:
        p = conic.as_point()
        if p is not None:
            opts = stroke_options(ctx, elem, with_dash=False)
            ctx.doc.line(
                f"\\fill[{opts}] ({ctx.doc.num(p.coords[0])},{ctx.doc.num(p.coords[1])}) circle (1.5pt);"
            )
        return

    if ctype == ConicType.CIRCLE:
        res = conic.as_circle()
        if res is not None:
            center, radius = res
            if ctx.split_parts:
                _closed_path(ctx, elem, f"({ctx.doc.num(center[0])},{ctx.doc.num(center[1])}) circle ({ctx.doc.num(radius)})")
                return
            opts = _combined_fill_stroke(ctx, elem, fill_default=ctx.scene.style.background)
            ctx.doc.line(
                f"\\draw[{opts}] ({ctx.doc.num(center[0])},{ctx.doc.num(center[1])}) "
                f"circle ({ctx.doc.num(radius)});"
            )
        return

    if ctype == ConicType.ELLIPSE:
        params = conic.as_ellipse()
        if params is not None:
            a_semi, b_semi = params["semi_axes"]
            cx, cy = params["center"]
            rot_deg = math.degrees(params["rotation"])
            if ctx.split_parts:
                _closed_path(ctx, elem, f"({ctx.doc.num(cx)},{ctx.doc.num(cy)}) ellipse ({ctx.doc.num(a_semi)} and {ctx.doc.num(b_semi)})",
                             extra=f", rotate around={{{ctx.doc.num(rot_deg)}:({ctx.doc.num(cx)},{ctx.doc.num(cy)})}}")
                return
            opts = _combined_fill_stroke(ctx, elem, fill_default=ctx.scene.style.background)
            opts += f", rotate around={{{ctx.doc.num(rot_deg)}:({ctx.doc.num(cx)},{ctx.doc.num(cy)})}}"
            ctx.doc.line(
                f"\\draw[{opts}] ({ctx.doc.num(cx)},{ctx.doc.num(cy)}) "
                f"ellipse ({ctx.doc.num(a_semi)} and {ctx.doc.num(b_semi)});"
            )
        return

    opts = stroke_options(ctx, elem)

    if ctype == ConicType.PARABOLA:
        params = conic.as_parabola()
        if params is not None:
            pf = make_parabola_param(params["vertex"], params["axis"],
                                     params["perp"], params["focal_parameter"])
            for tr in viewport_t_ranges_parabola(
                params["vertex"], params["axis"], params["perp"],
                params["focal_parameter"], viewport,
            ):
                for poly in sample_parametric(pf, tr, viewport, segment_mu=segment_mu):
                    _polyline(ctx, opts, poly)
        return

    if ctype == ConicType.HYPERBOLA:
        params = conic.as_hyperbola()
        if params is not None:
            a_semi, b_semi = params["semi_axes"]
            center_xy = params["center"]
            rot = params["rotation"]
            axis_u = np.array([np.cos(rot), np.sin(rot)])
            axis_v = np.array([-np.sin(rot), np.cos(rot)])
            for sign in (+1, -1):
                tr = viewport_t_range_hyperbola_branch(
                    center_xy, axis_u, axis_v, a_semi, b_semi, sign, viewport)
                if tr is None:
                    continue
                pf = make_hyperbola_branch_param(center_xy, axis_u, axis_v, a_semi, b_semi, sign)
                for poly in sample_parametric(pf, tr, viewport, segment_mu=segment_mu):
                    _polyline(ctx, opts, poly)
        return

    if ctype in (ConicType.INTERSECTING_LINES, ConicType.PARALLEL_LINES, ConicType.DOUBLE_LINE):
        corners = [(left, bottom), (right_x, top_y)]
        for ln in conic.as_lines() or []:
            endpoints = ln.get_endpoints(corners)
            if endpoints is None:
                continue
            p1, p2 = endpoints
            ctx.doc.line(f"\\draw[{opts}] {_coord(ctx, p1[0], p1[1])} -- {_coord(ctx, p2[0], p2[1])};")


def emit_function(ctx: TikzContext, elem, labels: List[str]) -> None:
    func = elem.data
    left, bottom, right_x, top_y = ctx.viewport()
    viewport = (left, bottom, right_x, top_y)
    segment_mu = 3.0 / ctx.ptUnit

    native = getattr(func, 'native_value', None)
    if native is not None:                  # registry 1.6: the kernel sampler (as the manim renderer)
        from ...native.kernel.function import function_runs
        opts = stroke_options(ctx, elem)
        for run in function_runs(native, (left, right_x), (bottom, top_y)):
            if len(run) >= 2:
                _polyline(ctx, opts, run)
        return

    x_range = (left, right_x)
    if func.explicit_domain is not None:
        dom_lo, dom_hi = func.explicit_domain
        x_range = (max(x_range[0], dom_lo), min(x_range[1], dom_hi))
    if x_range[0] >= x_range[1]:
        return

    def _fparam(t, f=func):
        return (float(t), float(f(t)))

    sings = sorted(s for s in func.natural_singularities if x_range[0] < s < x_range[1])
    width = x_range[1] - x_range[0]
    eps = max(width * 1e-3, 1e-6)
    edges = [x_range[0]] + sings + [x_range[1]]
    opts = stroke_options(ctx, elem)
    for k in range(len(edges) - 1):
        lo = edges[k] + (eps if k > 0 else 0.0)
        hi = edges[k + 1] - (eps if k < len(edges) - 2 else 0.0)
        if lo >= hi:
            continue
        for poly in sample_parametric(_fparam, (lo, hi), viewport, segment_mu=segment_mu):
            _polyline(ctx, opts, poly)


def emit_implicitcurve(ctx: TikzContext, elem, labels: List[str]) -> None:
    left, bottom, right_x, top_y = ctx.viewport()
    viewport = (left, bottom, right_x, top_y)
    opts = stroke_options(ctx, elem)
    for seg in marching_squares(elem.data, viewport, grid_n=128):
        if seg.shape[0] < 2:
            continue
        p1, p2 = seg[0], seg[1]
        ctx.doc.line(f"\\draw[{opts}] {_coord(ctx, p1[0], p1[1])} -- {_coord(ctx, p2[0], p2[1])};")


def emit_locuscurve(ctx: TikzContext, elem, labels: List[str]) -> None:
    locus = ctx.scene._drawable_locus(elem.data) if hasattr(elem.data, '_native') else elem.data
    if getattr(locus, "breaks", None):     # a native locus with gaps: one polyline per run
        opts = stroke_options(ctx, elem)
        for run in locus.runs():
            _polyline(ctx, opts, run)
        return
    if len(locus.points) < 2:
        return
    _polyline(ctx, stroke_options(ctx, elem), locus.points)


# ── free text ─────────────────────────────────────────────────────────────

def emit_text(ctx: TikzContext, elem, labels: List[str]) -> None:
    """Emit a GeoGebra free-text object as a ``\\node`` anchored top-left at its
    (offset) start point — mirrors ``AnimaGeoScene._render_text``."""
    text = elem.data
    if hasattr(text, '_native_text_block'):
        from ...text_block_render import emit_block
        emit_block(ctx, elem, labels)
        return
    decimals = getattr(ctx.scene.geo, "ggb_decimals", 2)
    content = textify_cyrillic(text_to_display_latex(ctx.scene.geo, text, decimals))
    if not content:
        return

    base = resolve_text_position(ctx.scene.geo, text)
    x, y = float(base[0]), float(base[1])

    opts: List[str] = ["anchor=north west"]
    col = ctx.resolve(elem, "label_color", default=stroke_default(ctx))
    opts.append(f"text={ctx.doc.color(col)}")

    xshift = yshift = 0.0
    off = ctx.resolve(elem, "label_offset_px", default=None)
    if off is not None:
        xshift = ctx.offset_pt(off[0])
        yshift = ctx.offset_pt(off[1])
    p = ctx.opt.size_precision
    if abs(xshift) > 1e-6:
        opts.append(f"xshift={fmt_num(xshift, p)}pt")
    if abs(yshift) > 1e-6:
        opts.append(f"yshift={fmt_num(yshift, p)}pt")

    if ctx.opt.emit_font_size:
        fs_px = ctx.resolve(elem, "font_size_px", default=16.0)
        fpt = ctx.size_pt(fs_px)
        if fpt > 0:
            opts.append(
                f"font=\\fontsize{{{fmt_num(fpt, p)}}}{{{fmt_num(fpt * 1.2, p)}}}\\selectfont"
            )

    labels.append(f"\\node[{', '.join(opts)}] at {_coord(ctx, x, y)} {{{content}}};")


# ── dispatch table ────────────────────────────────────────────────────────

EMITTERS = {
    "point": emit_point,
    "segment": emit_segment,
    "line": emit_line,
    "ray": emit_ray,
    "vector": emit_vector,
    "circle": emit_circle,
    "arc": emit_arc,
    "circlesector": emit_circlesector,
    "circlesegment": emit_circlesegment,
    "polygon": emit_polygon,
    "region": emit_region,
    "angle": emit_angle,
    "conic": emit_conic,
    "function": emit_function,
    "implicitcurve": emit_implicitcurve,
    "locuscurve": emit_locuscurve,
    "text": emit_text,
}


def emitter_for(elem):
    """Return the emitter for ``elem`` (by lowercase ``elem.data`` class name)."""
    data = getattr(elem, "data", None)
    if data is None:
        return None
    return EMITTERS.get(type(data).__name__.lower())
