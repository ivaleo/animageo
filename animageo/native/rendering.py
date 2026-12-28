"""Render a document to SVG, PNG, PDF, EPS or TikZ (``native.render``) and its report.

The construction is built by the bridge (``kernel/bridge.py``) as a classic
``animageo.geo.Construction`` and drawn by ``AnimaGeoScene.loadDocument`` —
the same renderer, style and layout as a ``.ggb``. Only :func:`render`
needs manim; it is imported inside the function, so ``import
animageo.native`` stays manim-free, and so do :func:`source_view` and
:func:`appearance_plan`.

Source view (the analogue of the applet window of a ``.ggb``)::

    bounds = viewDefaults.bounds or defaultBounds      # [xmin, ymin, xmax, ymax]
    ptWidth = 800, ptUnit = 800 / (xmax - xmin)
    ptHeight = (ymax - ymin) · ptUnit
    ptXZero = -xmin · ptUnit, ptYZero = ymax · ptUnit

Report ``animageo-render-report/v1`` (keys are document element IDs; pixels
of the output, for PDF px at 96 dpi; the y axis points down)::

    {"format": "animageo-render-report/v1", "documentId": …,
     "kernel": {"library": "1.8.0a2", "registry": "1.1"}, "fmt": "svg",
     "canvas": {"width": W, "height": H, "unit": u, "origin": [ox, oy]},
     "elements": {"<id>": {"state": "defined", "visible": true,
                           "box": [x0, y0, x1, y1] | null,
                           "label": {"box": […], "anchor": [x, y], "text": "$A$"} | null}},
     "overlaps": [["<id>", "<id>"], …],
     "pointOverlaps": [["<labelId>", "<pointId>"], …],
     "diagnostics": [{"code": …, "elementId": …, …}]}

    px = ox + u·x,  py = oy − u·y

1.9.0a1: ``elements.<id>.role`` — the role of ``appearance`` (given, aux,
sought) when the element has one; a ``locus`` reports the box of its
defined samples.

An equality mark (``mark.equal_segments``, ``mark.equal_angles``) has no
drawing of its own: its ``box`` is the union of the boxes of its drawn
targets (``null`` when none is drawn, the mark is hidden or undefined), its
``label`` is ``null``. A right-angle mark is drawn as an angle with the
right-angle marker and reports its own box.

``overlaps``: pairs of label boxes whose intersection is at least 15 % of
the smaller one; ``pointOverlaps`` (1.8.1a2): a label box entering the
marker of a drawn point (its own point included) — the circle inscribed in
the point's ``box``.
"""
from __future__ import annotations

import math
import os
import tempfile
from dataclasses import dataclass

from .document import ROLES, as_document
from .kernel.numeric import default_bounds

__all__ = [
    'APPEARANCE_STYLE_KEYS',
    'LABEL_MODES',
    'REPORT_FORMAT',
    'RENDER_FORMATS',
    'STATIC_FORMATS',
    'VIDEO_FORMATS',
    'RenderResult',
    'document_at',
    'appearance_plan',
    'apply_appearance',
    'role_style',
    'build_report',
    'label_overlaps',
    'label_point_overlaps',
    'mark_targets',
    'render',
    'source_view',
    'text_block_glyph_paths',
]

REPORT_FORMAT = 'animageo-render-report/v1'
STATIC_FORMATS = ('svg', 'png', 'pdf', 'eps', 'tikz', 'tex')
VIDEO_FORMATS = ('mp4', 'gif', 'webm', 'mov')
RENDER_FORMATS = STATIC_FORMATS + VIDEO_FORMATS
# video={quality}: the scale of the pixel size of the canvas (1.9.0a4)
VIDEO_QUALITY = {'low': 0.5, 'medium': 1.0, 'high': 1.5, 'production': 2.0}
VIDEO_DEFAULTS = {'fps': 30, 'quality': 'medium', 'duration': None}
# a timeline of one keyframe (1.11.0rc7): the video is a still of
# video.duration seconds, HOLD_DURATION by default, at most MAX_HOLD_DURATION
HOLD_DURATION = 1.0
MAX_HOLD_DURATION = 600.0
LAYOUT_KEYS = ('reference', 'content', 'export')
SOURCE_WIDTH = 800.0
OVERLAP_SHARE = 0.15

# appearance.label.mode → classic label_mode ('none' hides the label)
LABEL_MODES = {
    'none': None,
    'name': 'label',
    'value': 'value',
    'name_value': 'label_value',
    'caption': 'label',
}

# Element style keys appearance.overrides may set (the ``elem.style`` keys of
# the style schema: the animatable keys of ``animageo/style/animatable.py``
# plus the static ones). Other keys are reported, not applied.
APPEARANCE_STYLE_KEYS = frozenset({
    # stroke and fill
    'stroke', 'stroke_width_px', 'stroke_opacity', 'stroke_dash_ratio', 'stroke_dash_period_px',
    'stroke_dash_pattern_px', 'z_index_label',
    'stroke_linecap', 'fill', 'fill_opacity',
    # hatching of a polygon, circle or sector (1.10.0a2; animageo/hatch.py)
    'fill_pattern', 'hatch_angle_deg', 'hatch_spacing_px', 'hatch_width_px', 'hatch_color', 'hatch_opacity',
    # points
    'size_px', 'point_shape',
    # labels
    'label_color', 'label_anchor', 'label_radial_offset_px', 'font_size_px',
    'label_value_precision', 'label_value_strip_zeros', 'label_value_separator', 'label_angle_unit',
    'label_halo_px', 'label_halo_color', 'label_halo_opacity',
    # ticks and arrows
    'tick_count', 'tick_style', 'tick_length_px', 'tick_width_px', 'tick_shift_px', 'tick_radius_px',
    'arrow_length_px', 'arrow_width_px',
    # angles
    'angle_range', 'arc_size_px', 'arc_shift_px', 'right_angle_size_px', 'right_angle_marker',
    'right_angle_joint', 'auto_radius',
    # kinds of marks (animageo/mark_shapes.py)
    'arc_style', 'arc_tick_count', 'arrow_head', 'point_fill',
    'parallel_count', 'parallel_size_px', 'parallel_shift_px', 'parallel_direction',
    # layers
    'z_index', 'z_index_fill',
})


def text_block_glyph_paths(codes):
    """Absolute M/C path data keyed by decimal code, in em with y down."""
    from .text_block import text_block_glyph_codes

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


def source_view(doc) -> dict:
    """``{ptWidth, ptHeight, ptUnit, ptXZero, ptYZero}`` of ``viewDefaults.bounds``."""
    doc = as_document(doc)
    xmin, ymin, xmax, ymax = (float(v) for v in (doc.bounds or default_bounds()))
    unit = SOURCE_WIDTH / (xmax - xmin)
    return {
        'ptWidth': SOURCE_WIDTH,
        'ptHeight': (ymax - ymin) * unit,
        'ptUnit': unit,
        'ptXZero': -xmin * unit,
        'ptYZero': ymax * unit,
    }


def _finite_pair(value) -> bool:
    return (isinstance(value, (list, tuple)) and len(value) == 2
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
                    for v in value))


EQUALITY_MARKS = ('mark.equal_segments', 'mark.equal_angles')
# the marks drawn by their targets: the equality marks, the parallel mark (registry 1.8)
TARGET_MARKS = EQUALITY_MARKS + ('mark.parallel',)


def mark_targets(doc) -> dict:
    """``{markId: [targetId, …]}`` of the elements bound to a mark its
    targets draw (``mark.equal_segments``, ``mark.equal_angles``,
    ``mark.parallel``): the elements of its list argument in order (a
    right-angle mark draws itself and is not listed)."""
    from .document import bound_producer, iter_refs
    doc = as_document(doc)
    out = {}
    for el_id in sorted(doc.elements):
        if doc.elements[el_id].get('type') != 'mark':
            continue
        producer = bound_producer(doc, el_id)
        op = doc.operations.get(producer) if producer is not None else None
        if op is None or op.get('op') not in TARGET_MARKS:
            continue
        out[el_id] = [r for arg in op.get('args', {}).values() if isinstance(arg, dict) and arg.get('kind') == 'list'
                      for r in iter_refs(arg) if r in doc.elements]
    return out


def role_style(roles, role: str, type_: str) -> dict:
    """The style keys of ``role`` for an element of ``type_`` from a style's
    ``roles`` section (``{}`` when the section or the role is absent): the
    ``point`` keys for a point, the other keys for any other element."""
    entry = roles.get(role) if isinstance(roles, dict) else None
    if not isinstance(entry, dict):
        return {}
    if type_ == 'point':
        keys = entry.get('point')
        return dict(keys) if isinstance(keys, dict) else {}
    return {k: v for k, v in entry.items() if k != 'point' and not k.startswith('_')}


def appearance_plan(doc, unit: float, *, inputs=None, evaluated=None, roles=None) -> tuple:
    """``({elementId: {"visible": bool, "style": {key: value}}}, diagnostics)``.

    Every element gets an entry. ``label.mode`` defaults to ``name`` for a
    point and ``none`` otherwise (as the web canvas); a name label needs a
    ``displayName``. ``offsetWorld`` (world units) becomes ``label_offset_px``
    at the source ``unit`` (y up) and locks the label against automatic
    placement. Otherwise ``ggbPlacement`` carries source label provenance,
    without a lock. ``overrides`` set :data:`APPEARANCE_STYLE_KEYS` only.

    Roles (1.9.0a1): ``role`` (given, aux, sought) puts the keys of
    ``roles[role]`` (the style's ``roles`` section, :func:`role_style`)
    under the ``overrides``; token references stay for the resolver. An
    unknown role or no ``roles`` leaves the element as it is.

    Marks (registry 1.3): a visible, defined equality mark sets
    ``tick_count = count`` on its targets (:func:`mark_targets`) — an
    explicit ``overrides.tick_count`` of a target wins, and of several marks
    on one target the first in ID order wins; a visible, defined right-angle
    mark gets ``right_angle_marker = True`` unless overridden. Definedness
    comes from ``evaluated`` (an ``Evaluated``) or a fresh ``evaluate`` with
    ``inputs``. The ``overrides`` of an equality mark in
    :data:`~animageo.native.paint.MARK_TRANSFERS` (the sizes of the ticks,
    the spacing of the arcs; 1.11.0rc3) go to its targets the same way.
    1.11.0rc13: a mark's ``tick_count`` (integer 0..3) replaces its drawn
    count, not its semantic value. Its ``stroke`` (#RRGGBB) is held in the
    target entry's separate ``decoration`` (owner, stroke, explicit); it
    never changes the body's stroke or fill. The first visible, defined
    mark by ID owns this channel, including its fallback to target stroke.
    This is the static drawing; the frame of a timeline puts on the targets
    the keys of the marks in that frame (1.11.0rc5, ``docs/native/timeline.md`` §3).

    A parallel mark (registry 1.8) puts ``parallel_count = count`` and
    ``parallel_direction`` on its targets — ``backward`` where a target
    runs against the first one (``kernel.ops.mark.parallel_directions``
    over the values at ``inputs``), the mark's own ``parallel_direction:
    backward`` turning them all — and its ``parallel_*`` overrides the same
    way; its ``stroke`` goes to a second channel ``parallelDecoration``
    (owner, stroke), so a target carries the ticks of an equality mark and
    the chevrons of a parallel mark at once.

    An override the element does not read (:func:`~animageo.native.paint.style_keys`)
    is applied and reported as ``style_key_ineffective`` with ``reason``
    ``not_read``, ``not_drawn`` or ``mark_transfers_only``
    (:func:`~animageo.native.paint.ineffective_reason`; 1.11.0rc3). The keys
    of a role are not reported: a role is written for every type.
    """
    plan, diagnostics, _decorations = _appearance_plan(doc, unit, inputs=inputs, evaluated=evaluated,
                                                       roles=roles)
    return plan, diagnostics


def _mark_style(decorations, present) -> tuple:
    """``({targetId: {key: value}}, {targetId: markId}, {targetId: markId})``
    — the keys the marks ``present`` put on their targets, composed as
    :func:`appearance_plan` composes them (the first mark in ID order wins a
    key), the mark whose ``tick_count`` each target draws and the mark whose
    ``parallel_count`` (the chevrons) it draws. Internal ``_mark_*`` and
    ``_parallel_*`` keys go to decoration attributes, not element style.
    ``decorations`` — those of :func:`_appearance_plan`."""
    keys, owner, parallel = {}, {}, {}
    for mark_id, targets, _applied in decorations:
        if mark_id not in present:
            continue
        for target, style in targets.items():
            slot = keys.setdefault(target, {})
            for key, value in style.items():
                slot.setdefault(key, value)
            if 'tick_count' in style:
                owner.setdefault(target, mark_id)
            if 'parallel_count' in style:
                parallel.setdefault(target, mark_id)
    return keys, owner, parallel


# Internal decoration channels never enter the body's style resolver: the
# ticks of an equality mark (``decoration``) and the chevrons of a parallel
# mark (``parallelDecoration``).
_MARK_ATTRIBUTES = {'_mark_stroke': '_native_mark_stroke', '_mark_id': '_native_mark_id',
                    '_mark_explicit': '_native_mark_explicit',
                    '_parallel_stroke': '_native_parallel_stroke', '_parallel_id': '_native_parallel_id',
                    '_parallel_turned': '_native_parallel_turned'}
# a key of ``_MARK_ATTRIBUTES`` → (plan entry, its field); ``_parallel_turned``
# (the mark's ``parallel_direction: backward``) stays with the scene, which
# turns the chevrons as its targets turn (``AnimaGeoScene._turn_chevrons``)
_CHANNEL_FIELDS = {'_mark_stroke': ('decoration', 'stroke'), '_mark_id': ('decoration', 'owner'),
                   '_mark_explicit': ('decoration', 'explicit'),
                   '_parallel_stroke': ('parallelDecoration', 'stroke'),
                   '_parallel_id': ('parallelDecoration', 'owner')}


def _write_mark_key(elem, key, value, *, remove=False):
    attr = _MARK_ATTRIBUTES.get(key)
    if attr is not None:
        setattr(elem, attr, None if remove else value)
    elif remove:
        elem.style.pop(key, None)
    else:
        elem.style[key] = value


def _mark_count(doc, mark_id, record):
    """The count: its value, else (undefined) the op's literal or default."""
    if record.get('state') == 'defined':
        return record['value']['count']
    from .document import bound_producer
    from .kernel.ops.mark import COUNTS
    producer = bound_producer(doc, mark_id)
    arg = doc.operations[producer].get('args', {}).get('count') if producer is not None else None
    if arg is None:
        return 1  # the equality and parallel operations default to one, also before they become defined
    value = arg.get('value') if isinstance(arg, dict) and arg.get('kind') == 'number' else None
    return int(value) if isinstance(value, (int, float)) and value in COUNTS else None


def _appearance_plan(doc, unit, *, inputs=None, evaluated=None, roles=None) -> tuple:
    """:func:`appearance_plan` and the decorations of the equality marks
    (1.11.0rc5): ``[(markId, {targetId: {key: value}}, applied)]`` in ID
    order — the keys each mark puts on its targets while it is in the frame
    (``tick_count`` and its :data:`~animageo.native.paint.MARK_TRANSFERS`
    without the count/size keys a target sets itself, plus the separate
    decoration channels), whatever its visibility in the
    document; ``applied`` — the plan puts them (the mark is visible and
    defined). The frame of a timeline puts those of the marks it shows
    (``AnimaGeoScene._sync_mark_decorations``)."""
    from .paint import MARK_TRANSFERS, ineffective_reason, style_type_of
    doc = as_document(doc)
    appearance = doc.data.get('appearance')
    appearance = appearance if isinstance(appearance, dict) else {}
    diagnostics = []
    for el_id in sorted(appearance):
        if el_id not in doc.elements:
            diagnostics.append({'code': 'unknown_element', 'elementId': el_id})
    plan = {}
    shifts = []
    for el_id in sorted(doc.elements):
        el = doc.elements[el_id]
        entry = appearance.get(el_id)
        entry = entry if isinstance(entry, dict) else {}
        style = {}
        visible = entry.get('visible')
        name = el.get('displayName')
        if isinstance(name, str) and name:
            style['display_name'] = name
        label = entry.get('label')
        label = label if isinstance(label, dict) else {}
        mode = label.get('mode', 'name' if el.get('type') == 'point' else 'none')
        if mode not in LABEL_MODES:
            diagnostics.append({'code': 'bad_label_mode', 'elementId': el_id, 'mode': mode})
            mode = 'none'
        text = label.get('text')
        shown = LABEL_MODES[mode] is not None
        if mode == 'caption':
            if isinstance(text, str):
                style['label_text'] = text
            elif 'display_name' not in style:
                shown = False
        elif mode in ('name', 'name_value') and 'display_name' not in style:
            shown = False
        style['label_visible'] = shown
        if shown:
            style['label_mode'] = LABEL_MODES[mode]
        offset = label.get('offsetWorld')
        world_edit = False
        if offset is not None:
            if _finite_pair(offset):
                world_edit = True
                style['label_offset_px'] = [float(offset[0]) * unit, float(offset[1]) * unit]
                style['label_placement_locked'] = True
            else:
                diagnostics.append({'code': 'bad_label_offset', 'elementId': el_id})
        role = entry.get('role')
        if isinstance(role, str):
            for key, value in sorted(role_style(roles, role, el.get('type')).items()):
                if key in APPEARANCE_STYLE_KEYS:
                    style[key] = value
                else:
                    diagnostics.append({'code': 'unknown_style_key', 'elementId': el_id, 'key': key,
                                        'role': role})
        overrides = entry.get('overrides')
        if isinstance(overrides, dict):
            style_type = style_type_of(doc, el_id)
            given = {**style, **overrides}
            for key in sorted(overrides):
                if key in APPEARANCE_STYLE_KEYS:
                    style[key] = overrides[key]
                    if key == 'arc_shift_px':       # judged by the drawn count of arcs, below
                        shifts.append((el_id, key, style_type, given))
                        continue
                    reason = ineffective_reason(style_type, key, given)
                    if reason is not None:
                        diagnostics.append({'code': 'style_key_ineffective', 'elementId': el_id, 'key': key,
                                            'type': style_type, 'reason': reason})
                else:
                    diagnostics.append({'code': 'unknown_style_key', 'elementId': el_id, 'key': key})
        plan[el_id] = {'visible': visible if isinstance(visible, bool) else True, 'style': style}
        if 'showIf' in entry:
            if evaluated is None:
                from .kernel.evaluate import evaluate
                evaluated = evaluate(doc, inputs=inputs)
            plan[el_id]['baseVisible'] = plan[el_id]['visible']
            plan[el_id]['visible'] = evaluated.elements[el_id]['visible']
        if 'ggbPlacement' in label and not world_edit:
            plan[el_id]['ggbPlacement'] = label['ggbPlacement']
    marks = sorted(el_id for el_id, el in doc.elements.items() if el.get('type') == 'mark')
    decorations = []
    mark_counts = {}
    if marks:
        if evaluated is None:
            from .kernel.evaluate import evaluate
            evaluated = evaluate(doc, inputs=inputs)
        targets = mark_targets(doc)
        own = {el_id: set(entry['style']) for el_id, entry in plan.items()}
        for mark_id in marks:
            record = evaluated.elements.get(mark_id, {})
            defined = record.get('state') == 'defined'
            if mark_id not in targets:                  # a right-angle mark draws itself
                if defined and plan[mark_id]['visible'] and record['value']['kind'] == 'right_angle':
                    # the square unless arcs are asked for: an explicit null is the square too
                    if plan[mark_id]['style'].get('right_angle_marker') is None:
                        plan[mark_id]['style']['right_angle_marker'] = True
                continue
            count = _mark_count(doc, mark_id, record)
            if count is None:
                continue
            mark_type = style_type_of(doc, mark_id)
            if mark_type != 'mark.parallel':
                mark_counts[mark_id] = count
            entry = appearance.get(mark_id)
            overrides = entry.get('overrides') if isinstance(entry, dict) else None
            passed = {key: overrides[key] for key in MARK_TRANSFERS.get(mark_type, ())
                      if isinstance(overrides, dict) and key in overrides}
            # A missing stroke occupies the channel too: a later mark must
            # not colour the first mark's ticks. Target stroke is the fallback.
            stroke = passed.pop('stroke', None)
            if mark_type == 'mark.parallel':
                turned = passed.pop('parallel_direction', 'forward') == 'backward'
                directions = _parallel_directions(evaluated, targets[mark_id], turned)
                per_target = {target: {'parallel_count': count, 'parallel_direction': directions[i],
                                       **dict(sorted(passed.items())),
                                       '_parallel_stroke': stroke, '_parallel_id': mark_id,
                                       '_parallel_turned': turned}
                              for i, target in enumerate(targets[mark_id])}
            else:
                # Only a drawn count is explicit: a colour alone keeps the square of a right angle.
                explicit = isinstance(overrides, dict) and 'tick_count' in overrides
                keys = {'tick_count': count, **dict(sorted(passed.items()))}
                keys.update(_mark_stroke=stroke, _mark_id=mark_id, _mark_explicit=explicit)
                per_target = {target: keys for target in targets[mark_id]}
            decorations.append((mark_id, {target: {k: v for k, v in keys.items() if k not in own[target]}
                                          for target, keys in per_target.items()},
                                defined and plan[mark_id]['visible']))
        style, _owner, _parallel = _mark_style(decorations,
                                               {mark_id for mark_id, _t, applied in decorations if applied})
        for target, keys in style.items():
            for key, value in keys.items():
                if key in _CHANNEL_FIELDS:
                    channel, field = _CHANNEL_FIELDS[key]
                    plan[target].setdefault(channel, {})[field] = value
                elif key not in _MARK_ATTRIBUTES:
                    plan[target]['style'].setdefault(key, value)
    for el_id, key, style_type, given in shifts:
        reason = ineffective_reason(style_type, key, given,
                                    arc_count=_arc_count(plan, el_id, style_type, given, mark_counts))
        if reason is not None:
            diagnostics.append({'code': 'style_key_ineffective', 'elementId': el_id, 'key': key,
                                'type': style_type, 'reason': reason})
    return plan, diagnostics, decorations


def _parallel_directions(evaluated, targets, turned) -> list:
    """``parallel_direction`` of each target of a parallel mark: against
    the first target of a direction — ``backward`` (all turned with
    ``turned``)."""
    from .kernel.ops.mark import parallel_directions
    items = []
    for target in targets:
        record = evaluated.elements.get(target, {})
        defined = record.get('state') == 'defined' and record.get('type') in ('line', 'segment', 'ray', 'vector')
        items.append((record.get('type'), record['value'] if defined else None))
    flip = {'forward': 'backward', 'backward': 'forward'}
    return [flip[d] if turned else d for d in parallel_directions(items)]


def _arc_count(plan, el_id, style_type, given, mark_counts):
    """How many arcs ``el_id`` draws: an equality mark of angles — its ``tick_count``
    override, else the count of its operation; an angle (or a right-angle mark drawn as
    arcs) — the ``tick_count`` of its plan style, its own or the one the first applied
    equality mark gives it, else the style default (1)."""
    if style_type == 'mark.equal_angles':
        explicit = given.get('tick_count')
        return explicit if explicit is not None else mark_counts.get(el_id)
    count = plan[el_id]['style'].get('tick_count')
    return 1 if count is None else count


def apply_paint_order(construction, names, doc) -> None:
    """Attach paint-only ranks without reordering the evaluated construction."""
    given = {names.by_id[eid]: el['paintOrder'] for eid, el in doc.elements.items() if 'paintOrder' in el}
    if not given:
        return
    ordered = sorted(construction.elements, key=lambda elem: given.get(elem.name, math.inf))
    for rank, elem in enumerate(ordered):   # stable sort retains the topological tie
        elem._native_paint_index = rank


def apply_appearance(construction, names, plan) -> None:
    """Write an :func:`appearance_plan` into the classic elements of the
    bridge (``AnimaGeoScene.loadDocument`` and ``layout_labels``).

    Visibility (of drawn elements, not of a classic ``Var``) and the style
    keys of each entry. An element the renderer does not draw (no value, an
    equality mark, a number, a free number's ``Var``; ``geo.is_drawn``) or
    whose renderer draws no labels (a function or image) gets ``label_visible = False``.
    """
    from ..geo import construction as geo
    for el_id, entry in plan.items():
        elem = construction.objectByName(names.by_id[el_id])
        if isinstance(elem, geo.Element):
            # The bridge recomputes the condition after every frame. Leave
            # the underlying appearance flag available to timeline tracks.
            elem.visible = entry.get('baseVisible', entry['visible'])
        for key, value in entry['style'].items():
            elem.style[key] = value
        if 'ggbPlacement' in entry or hasattr(elem, '_native_ggb_label_placement'):
            elem._native_ggb_label_placement = entry.get('ggbPlacement')
        for key, (channel, field) in _CHANNEL_FIELDS.items():
            setattr(elem, _MARK_ATTRIBUTES[key], entry.get(channel, {}).get(field))
        if not isinstance(elem, geo.Element) or not geo.is_drawn(elem.data) or isinstance(elem.data, (geo.Function, geo.RasterImage)):
            elem.style['label_visible'] = False


@dataclass(frozen=True)
class RenderResult:
    """``path`` of the written file, its ``fmt`` and the ``report`` (a dict or ``None``)."""

    path: str
    fmt: str
    report: dict | None


def _check_layout(export_layout) -> dict:
    if export_layout is None:
        return {}
    if not isinstance(export_layout, dict):
        raise ValueError('export_layout must be a mapping with reference, content and export')
    unknown = sorted(set(export_layout) - set(LAYOUT_KEYS))
    if unknown:
        raise ValueError(f'export_layout: unknown keys {unknown}; allowed: {list(LAYOUT_KEYS)}')
    return export_layout


def document_at(doc, sample: dict):
    """A copy of ``doc`` whose ``appearance.<id>.visible`` is ``sample["visible"]``
    where it differs from the document (``sample_timeline``)."""
    from .document import load
    from .timeline import appearance_visible
    doc = as_document(doc)
    data = None
    for el_id, flag in sorted(sample['visible'].items()):
        if appearance_visible(doc, el_id) == flag:
            continue
        if data is None:
            import copy
            data = copy.deepcopy(doc.data)
            if not isinstance(data.get('appearance'), dict):
                data['appearance'] = {}
        entry = data['appearance'].get(el_id)
        entry = dict(entry) if isinstance(entry, dict) else {}
        entry['visible'] = flag
        data['appearance'][el_id] = entry
    return doc if data is None else load(data)


def _check_video(video) -> dict:
    out = dict(VIDEO_DEFAULTS)
    if video is None:
        return out
    if not isinstance(video, dict):
        raise ValueError('video must be a mapping {fps, quality, duration}')
    unknown = sorted(set(video) - set(VIDEO_DEFAULTS))
    if unknown:
        raise ValueError(f'video: unknown keys {unknown}; allowed: {sorted(VIDEO_DEFAULTS)}')
    out.update(video)
    fps = out['fps']
    if isinstance(fps, bool) or not isinstance(fps, (int, float)) or not 1 <= fps <= 120:
        raise ValueError(f'video.fps must be a number in [1, 120], got {fps!r}')
    if out['quality'] not in VIDEO_QUALITY:
        raise ValueError(f'video.quality must be one of {list(VIDEO_QUALITY)}, got {out["quality"]!r}')
    duration = out['duration']
    if duration is not None and (isinstance(duration, bool) or not isinstance(duration, (int, float))
                                 or not 0 < duration <= MAX_HOLD_DURATION):
        raise ValueError(f'video.duration must be a number of seconds in (0, {MAX_HOLD_DURATION:g}], '
                         f'got {duration!r}')
    return out


def _check_scene_bitmap(width, height, operation):
    if not (1 <= width <= 8192 and 1 <= height <= 8192 and width * height <= 16_777_216):
        raise ValueError(f'{operation}: scene raster limit is 16777216 pixels and 8192 pixels per side')


def _check_eps_bitmap(width, height, operation, *, dpi=96.0):
    """Check a page-sized transparency fallback before creating a surface."""
    from ..export_layout import EPS_FALLBACK_DPI

    def extent(px):
        # Cairo covers a whole number of PostScript points, then a
        # whole number of pixels at the fallback resolution.
        try:
            points = math.ceil(float(px) * (72. / dpi))
            return math.ceil(points * EPS_FALLBACK_DPI / 72.)
        except (ValueError, OverflowError):
            # Let the shared check report non-finite or oversized pages.
            return 0

    if not math.isfinite(dpi) or dpi <= 0.:
        raise ValueError('EPS resolution must be positive and finite')
    _check_scene_bitmap(extent(width), extent(height), operation)


def _check_block_states(doc, inputs, block_ops):
    from .kernel.evaluate import evaluate
    for element_id, state in evaluate(doc, inputs=inputs).elements.items():
        producer = doc.elements[element_id].get('producer') or {}
        if producer.get('operationId') in block_ops and state['state'] in ('error', 'unsupported'):
            raise ValueError(f"text.block {element_id}: {state['state']}/{state['reason']}")


def _import_scene():
    try:
        from ..animageo import AnimaGeoScene
    except ModuleNotFoundError as exc:
        if exc.name == 'manim' or (exc.name or '').startswith('manim.'):
            raise RuntimeError('native.render needs manim (pip install animageo[render] '
                               'or a manim environment)') from None
        raise
    return AnimaGeoScene


def render(doc, *, style_config=None, export_layout=None, fmt='svg', out=None,
           inputs=None, t=None, timeline=None, report=True, video=None) -> RenderResult:
    """Render ``doc`` to ``out`` (a temporary file when ``None``).

    ``style_config``: a style dict (already through the web's
    ``migrate_style_config`` and ``style_config_for_animageo``), a style
    file path, a packaged preset name or ``None`` (built-in);
    ``styleBinding`` of the document is not read. Without an explicit style
    background, planar renders use ``viewDefaults.sourceBackground`` or white.
    ``export_layout``: the
    placement keyword arguments of ``loadGGB`` — ``{reference?, content?,
    export?}``. Plane renders accept ``content.world_per_style_px`` (world
    units per style pixel, in the inclusive range [1e-9, 1e9]) in place of
    ``prominence`` and ``decoration_scale_source``. Space renders ignore it.
    ``fmt``: ``svg``, ``png``,
    ``pdf`` (96 dpi), ``eps`` (``exportEPS``), ``tikz`` (a ``tikzpicture``
    to include, ``exportTikZ(standalone=False)``) or ``tex`` (a compilable
    standalone document).

    1.9.0a4 (docs/native/timeline.md §3): ``t`` with ``timeline`` (keyframes
    by element ID) renders the frame at time ``t``; 1.11.0: the frame of the
    video — the document loaded as the video loads it and
    ``seek_keyframes`` of the bridged timeline (effects, events, labels
    placed at keyframes; ``inputs`` on top of the timeline in both); the
    report gains ``t`` and ``visible`` of ``sample_timeline`` and
    ``effects`` (those of the interval that have begun), boxes are those of
    the elements in the frame. ``fmt`` ``mp4``, ``gif``, ``webm``, ``mov``: the video of
    ``timeline`` (required: ``ValueError("timeline_required")``) played by
    the classic ``play_keyframes`` on the scene of the bridge
    (``timeline_to_bridge``), manim + ffmpeg; ``video={fps, quality}``
    (``fps`` 30, ``quality`` ``low`` | ``medium`` | ``high`` |
    ``production`` — 0.5, 1, 1.5, 2 times the canvas in pixels); the
    report of a video is short: ``video`` ``{fps, quality, width, height,
    duration}``, and ``t``/``visible`` of the last keyframe.

    1.11.0rc7: a timeline of one keyframe — ``render(t)`` is the state of
    that keyframe for any ``t``; its video is a still of ``video.duration``
    seconds (1 by default, at most 600; with two keyframes or more
    ``duration`` is a ``ValueError`` — the timeline sets the length).

    1.9.0a5: ``fmt="png"`` with ``video`` — the frame as the video draws it:
    the manim camera of the video (its pixel size, ``quality``; ``fps`` is
    checked and not used) instead of the static export. With ``t`` and
    ``timeline`` it is the frame of the video at ``t``, its value labels
    drawn with the cached digits of the video too (the frame the video
    writes, before the codec, matches it at ≥ 60 dB, mostly to the pixel;
    docs/native/timeline.md §3). The report gains ``video``
    ``{quality, width, height}``; its boxes stay in pixels of the canvas.
    A static PNG uses cairosvg on the SVG. Scenes with ``text.block``
    draw directly onto a Cairo image surface.
    """
    return _render(doc, style_config=style_config, export_layout=export_layout, fmt=fmt, out=out,
                   inputs=inputs, t=t, timeline=timeline, report=report, video=video)


def _render(doc, *, style_config=None, export_layout=None, fmt='svg', out=None,
            inputs=None, t=None, timeline=None, report=True, video=None, decorate=None) -> RenderResult:
    if fmt not in RENDER_FORMATS:
        raise NotImplementedError(f'format {fmt!r}: native.render writes {", ".join(RENDER_FORMATS)}')
    space_doc = _space_document(doc)
    if space_doc is not None:
        return _render_space(space_doc, style_config, export_layout, fmt, out, inputs, t, timeline, report, video)
    layout = _check_layout(export_layout)
    doc = as_document(doc)
    from .kernel.evaluate import check_inputs
    check_inputs(doc, inputs)
    has_images = any(el['type'] == 'image' for el in doc.elements.values())
    if has_images and fmt in ('tex', 'tikz'):
        raise ValueError('image.by_corners requires an embedded-image format')
    block_ops = {op_id for op_id, operation in doc.operations.items() if operation['op'] == 'text.block'}
    if block_ops:
        from .document import validate
        for issue in validate(doc):
            if issue.severity == 'error' and issue.operationId in block_ops:
                raise ValueError(f'text.block: {issue.message}')
        from .text_block import check_render_budget
        check_render_budget(doc, block_ops)
    bitmap_operation = 'text.block' if block_ops else 'image.by_corners'
    if (block_ops or has_images) and fmt == 'eps':
        from ..export_layout import size_from_config
        frame = layout.get('export') or {}
        view = source_view(doc)
        size = size_from_config(frame.get('size')) or [frame.get(k, view[k]) for k in ('ptWidth', 'ptHeight')]
        if all(isinstance(v, (int, float)) for v in size):
            _check_eps_bitmap(*size, bitmap_operation)
    if (block_ops or has_images) and (fmt == 'png' or fmt in VIDEO_FORMATS):
        dimensions = (_video_size(doc, layout, _check_video(video))
                      if video is not None or fmt in VIDEO_FORMATS else None)
        if dimensions is None:
            view = source_view(doc)
            frame = layout.get('export') or {}
            dimensions = (frame.get('ptWidth', view['ptWidth']), frame.get('ptHeight', view['ptHeight']))
        _check_scene_bitmap(*dimensions[:2], bitmap_operation)
    if fmt in VIDEO_FORMATS:
        if timeline is None:
            raise ValueError('timeline_required')
        if block_ops:
            from .timeline import normalize_timeline, sample_timeline
            normalized = normalize_timeline(doc, timeline)
            sampled = sample_timeline(doc, timeline, normalized['keyframes'][0]['t'])
            _check_block_states(doc, dict(sampled['inputs'], **(inputs or {})), block_ops)
        return _render_video(doc, style_config, layout, fmt, out, inputs, timeline, report, _check_video(video))
    frame_size = None
    if video is not None:
        if fmt != 'png':
            raise ValueError('video applies to mp4, gif, webm, mov and png (a video frame) only')
        frame_size = _video_size(doc, layout, _check_video(video))
    sample = None
    if t is not None or timeline is not None:
        if t is None or timeline is None:
            raise ValueError('native.render: t and timeline go together')
        from .timeline import _sample_with_conditions
        sample = _sample_with_conditions(doc, timeline, t, inputs)
    if block_ops:
        resolved_inputs = dict(sample['inputs'], **(inputs or {})) if sample is not None else inputs
        _check_block_states(doc, resolved_inputs, block_ops)
    AnimaGeoScene = _import_scene()

    if out is None:
        fd, out = tempfile.mkstemp(prefix='animageo_', suffix='.' + ('tex' if fmt == 'tikz' else fmt))
        os.close(fd)
    out = os.path.abspath(os.fspath(out))

    blocks_tikz = bool(block_ops) and fmt in ('tikz', 'tex')
    if frame_size is not None:
        scene = _camera_png(AnimaGeoScene, doc, style_config, inputs, layout, frame_size, out,
                            timeline if sample is not None else None, t)
    elif sample is not None:
        scene = _still_scene(doc, style_config, inputs, layout, timeline, t, scene_class=AnimaGeoScene,
                             blocks_tikz=blocks_tikz)
    else:
        scene = _load(AnimaGeoScene, doc, style_config, inputs, layout, blocks_tikz=blocks_tikz, decorate=decorate)
    if frame_size is not None:
        pass  # written by _camera_png
    elif fmt == 'svg':
        scene.exportSVG(out)
    elif fmt == 'pdf':
        scene.exportPDF(out)
    elif fmt == 'eps':
        scene.exportEPS(out)
    elif fmt in ('tikz', 'tex'):
        scene.exportTikZ(out, standalone=(fmt == 'tex'))
    elif block_ops or has_images:
        # Draw straight onto an image, avoiding a large intermediate SVG
        # and any need to load image references from a second parser.
        _check_scene_bitmap(scene.style.export['ptWidth'], scene.style.export['ptHeight'], bitmap_operation)
        scene._export_cairo(out, surface='png', dpi=96.0, label='PNG')
    else:
        try:
            import cairosvg
        except (ImportError, OSError) as exc:
            raise RuntimeError(f'png needs cairosvg: {exc}') from None
        fd, svg_path = tempfile.mkstemp(prefix='animageo_', suffix='.svg')
        os.close(fd)
        try:
            scene.exportSVG(svg_path)
            cairosvg.svg2png(url=svg_path, write_to=out)
        finally:
            os.unlink(svg_path)
    if sample is not None:
        merged = dict(sample['inputs'])
        merged.update(inputs or {})
        inputs = merged
    body = build_report(scene, doc, fmt=fmt, inputs=inputs) if report else None
    if body is not None and frame_size is not None:
        body['video'] = {'quality': frame_size[2], 'width': frame_size[0], 'height': frame_size[1]}
    if body is not None and sample is not None:
        body['t'] = sample['t']
        body['visible'] = sample['visible']
        body['effects'] = _report_effects(doc, timeline, t)
    return RenderResult(path=out, fmt=fmt, report=body)


def _space_document(doc):
    """The parsed source of ``doc`` when it is a space document (``space:
    "space"``, experimental, with the version line of the space registry),
    else ``None``."""
    from .document import NativeDocument, _read_source
    if isinstance(doc, NativeDocument):
        data = doc.data
    else:
        try:
            data = _read_source(doc)
        except Exception:      # the plane path reports the error
            return None
    return data if isinstance(data, dict) and data.get('space') == 'space' else None


def _render_space(doc, style_config, export_layout, fmt, out, inputs, t, timeline, report, video):
    """``native.render`` of a space document: :func:`animageo.native.space.bridge.render`
    (stills only in 3D-1)."""
    if fmt in VIDEO_FORMATS or video is not None or t is not None or timeline is not None:
        raise NotImplementedError('space: video and the time of a timeline are not drawn yet (experimental)')
    from .space.bridge import render as space_render
    return space_render(doc, out, fmt=fmt, style_config=style_config, export_layout=export_layout,
                        inputs=inputs, report=report)


def _report_effects(doc, timeline, t) -> dict:
    """``effects`` of the report of ``render(t)``: ``{id: {phase, effect,
    progress}}`` of the effects that have begun (``timeline_effects``, the
    effects the frame draws — ``seek_keyframes`` plays the same), ``progress``
    rounded as ``resolve_paint`` rounds it."""
    from .paint import _r
    from .timeline import timeline_effects
    return {el_id: {'phase': e['phase'], 'effect': e['effect'], 'progress': _r(e['progress'])}
            for el_id, e in sorted(timeline_effects(doc, timeline, t).items()) if e['progress'] > 0}


def _even(v: float) -> int:
    return max(2, int(round(v / 2.0)) * 2)


def _video_size(doc, layout, video) -> tuple:
    """``(width, height, quality)`` of a video frame: the canvas (``export``
    of the layout, else the source view) times ``VIDEO_QUALITY``, even."""
    export = (layout.get('export') or {}) if isinstance(layout.get('export'), dict) else {}
    view = source_view(doc)
    scale = VIDEO_QUALITY[video['quality']]
    return (_even(float(export.get('ptWidth', view['ptWidth'])) * scale),
            _even(float(export.get('ptHeight', view['ptHeight'])) * scale), video['quality'])


def timeline_extras(doc, timeline):
    """The ``styles`` and ``@camera`` of ``timeline`` as a classic keyframe
    JSON v2 (names of the bridge, ``easing`` and ``defaults`` kept; values,
    visibility, effects and events dropped), or ``None`` when it has neither
    (1.9.0a5; read by ``resolve_paint`` at ``t``)."""
    from .timeline import timeline_to_bridge
    bridge = timeline_to_bridge(doc, timeline)
    keyframes, found = [], False
    for kf in bridge['keyframes']:
        item = {'t': kf['t']}
        camera = (kf.get('values') or {}).get('@camera')
        if camera is not None:
            item['values'] = {'@camera': camera}
            found = True
        if kf.get('styles'):
            item['styles'] = kf['styles']
            found = True
        if 'easing' in kf:
            item['easing'] = kf['easing']
        keyframes.append(item)
    if not found or len(keyframes) < 2:
        return None
    out = {'version': 2, 'keyframes': keyframes}
    if bridge.get('defaults'):
        out['defaults'] = bridge['defaults']
    return out


def _bridged_timeline(doc, timeline, inputs=None, *, hold=HOLD_DURATION) -> dict:
    """The classic keyframes of ``timeline`` for the scene of the bridge
    (``timeline_to_bridge``) without the values of the elements ``inputs``
    sets: explicit inputs are on top of the timeline in the still and in the
    video alike. A timeline of one keyframe gets a second one ``hold``
    seconds later that changes nothing (1.11.0rc7): the classic sequence
    needs two, its one interval holds the state of the keyframe still — the
    video is a still of ``hold`` seconds, the frame at any ``t`` is that
    state."""
    from .kernel.bridge import build_names, number_input_name
    from .timeline import timeline_to_bridge
    doc = as_document(doc)
    bridge = timeline_to_bridge(doc, timeline)
    if len(bridge['keyframes']) == 1:
        bridge['keyframes'].append({'t': float(bridge['keyframes'][0]['t']) + float(hold)})
    if inputs:
        names = build_names(doc.elements).by_id
        fixed = {number_input_name(doc, names, el_id) for el_id in inputs if el_id in names}
        for kf in bridge['keyframes']:
            values = kf.get('values')
            if values:
                for name in fixed:
                    values.pop(name, None)
                if not values:
                    del kf['values']
    return bridge


def _load(scene_class, doc, style_config, inputs, layout, *, blocks_tikz=False, decorate=None, camera_frame=False):
    scene = scene_class()
    scene._native_camera_output = camera_frame
    scene._native_blocks_tikz = blocks_tikz
    if decorate is not None:
        scene._native_sheet_decoration = decorate
    scene.loadDocument(doc, style=style_config, inputs=inputs,
                       reference=layout.get('reference'), content=layout.get('content'),
                       export=layout.get('export'))
    return scene


def _still_scene(doc, style_config, inputs, layout, timeline, t, *, scene_class=None, video_labels=False,
                 blocks_tikz=False, camera_frame=False):
    """The scene of the frame of the video at ``t`` (``render(t=…)``,
    1.11.0): the document loaded as the video loads it, then
    ``seek_keyframes`` of its bridged timeline — the frame function of the
    playback at ``t``; ``video_labels`` — value labels with the cached
    digits of the video (the video-camera PNG). The mobjects the load
    builds are built with those of the frame, once (``_deferring_builds``)."""
    doc = as_document(doc)
    scene = (scene_class or _import_scene())()
    scene._native_camera_output = camera_frame
    scene._native_blocks_tikz = blocks_tikz
    with scene._deferring_builds():
        scene.loadDocument(doc, style=style_config, inputs=inputs,
                           reference=layout.get('reference'), content=layout.get('content'),
                           export=layout.get('export'))
        scene.seek_keyframes(_bridged_timeline(doc, timeline, inputs), t, video_labels=video_labels)
    return scene


def _camera_png(scene_class, doc, style_config, inputs, layout, size, out, timeline=None, t=None):
    """Write the frame of ``doc`` as the manim camera of the video draws it
    (``render(fmt="png", video=…)``, 1.9.0a5): a scene loaded under the
    pixel size of the video (with ``timeline``: at ``t``, as the video
    draws it, its value labels too), one ``update_frame``, the camera image;
    returns the scene (for the report)."""
    from manim import tempconfig
    width, height, _quality = size
    with tempconfig({'pixel_width': width, 'pixel_height': height, 'disable_caching': True,
                     'verbosity': 'ERROR', 'progress_bar': 'none', 'write_to_movie': False}):
        if timeline is not None:
            frame = _still_scene(doc, style_config, inputs, layout, timeline, t, scene_class=scene_class,
                                 video_labels=True, camera_frame=True)
        else:
            frame = _load(scene_class, doc, style_config, inputs, layout, camera_frame=True)
        frame.renderer.update_frame(frame, ignore_skipping=True)
        frame.renderer.camera.get_image().convert('RGBA').save(out, format='PNG')
    return frame


def _render_video(doc, style_config, layout, fmt, out, inputs, timeline, report, video) -> RenderResult:
    """The video of ``timeline`` (``render`` with a video ``fmt``)."""
    import glob
    import shutil
    from .timeline import _sample_with_conditions, normalize_timeline
    keyframes = normalize_timeline(doc, timeline)['keyframes']
    if len(keyframes) > 1 and video['duration'] is not None:
        raise ValueError('video.duration applies to a timeline of one keyframe only '
                         '(the length of a video is that of its timeline)')
    hold = HOLD_DURATION if video['duration'] is None else float(video['duration'])
    bridge = _bridged_timeline(doc, timeline, inputs, hold=hold)
    start, end = keyframes[0]['t'], keyframes[-1]['t']
    duration = end - start if len(keyframes) > 1 else hold
    AnimaGeoScene = _import_scene()
    from manim import tempconfig
    from ..render_config import configure_render

    if out is None:
        fd, out = tempfile.mkstemp(prefix='animageo_', suffix='.' + fmt)
        os.close(fd)
    out = os.path.abspath(os.fspath(out))
    width, height, _quality = _video_size(doc, layout, video)

    class NativeTimelineScene(AnimaGeoScene):
        _native_camera_output = True

        def construct(self):
            self.loadDocument(doc, style=style_config, inputs=inputs,
                              reference=layout.get('reference'), content=layout.get('content'),
                              export=layout.get('export'))
            self.play_keyframes(bridge)

    with tempfile.TemporaryDirectory(prefix='animageo_video_') as media:
        with tempconfig({'media_dir': media, 'pixel_width': width, 'pixel_height': height,
                         'frame_rate': float(video['fps']), 'output_file': 'native_timeline',
                         'disable_caching': True, 'verbosity': 'ERROR', 'progress_bar': 'none',
                         'write_to_movie': True}):
            configure_render(format=fmt, fps=video['fps'])
            NativeTimelineScene().render()
        found = [p for p in glob.glob(os.path.join(media, '**', '*.' + fmt), recursive=True)
                 if 'partial_movie_files' not in p]
        if not found:
            raise RuntimeError(f'native.render: manim wrote no {fmt} file')
        shutil.move(max(found, key=os.path.getmtime), out)
    body = None
    if report:
        sample = _sample_with_conditions(doc, timeline, end, inputs)
        from .. import __version__
        from .registry import REGISTRY_VERSION
        body = {'format': REPORT_FORMAT, 'documentId': doc.document_id,
                'kernel': {'library': __version__, 'registry': REGISTRY_VERSION}, 'fmt': fmt,
                'video': {'fps': video['fps'], 'quality': video['quality'], 'width': width, 'height': height,
                          'duration': duration},
                't': sample['t'], 'visible': sample['visible']}
    return RenderResult(path=out, fmt=fmt, report=body)


# ── report ───────────────────────────────────────────────────────────────

def _round(v: float) -> float:
    return round(float(v), 3) + 0.0


def _px_box(box, export) -> list:
    x0, y0, x1, y1 = box
    u, ox, oy = float(export['ptUnit']), float(export['ptXZero']), float(export['ptYZero'])
    return [_round(ox + u * x0), _round(oy - u * y1), _round(ox + u * x1), _round(oy - u * y0)]


def _leaf_boxes(mobj, *, labels: bool):
    """Bounding box (scene units) of the points of ``mobj`` inside (``labels``)
    or outside a label; a label's leader line is not part of it. A node's own
    points outside a label count as well as its children's (an arrow's shaft
    carries its tip); inside a label only the leaves count."""
    xs, ys = [], []

    def add(points):
        xs.extend(float(v) for v in points[:, 0])
        ys.extend(float(v) for v in points[:, 1])

    def visit(node, inside):
        inside = inside or bool(getattr(node, '_animageo_is_label', False))
        subs = getattr(node, 'submobjects', None) or ()
        points = getattr(node, 'points', None)
        has_points = points is not None and len(points) > 0
        if subs:
            for sub in subs:
                visit(sub, inside)
            if has_points and not labels and not inside:
                add(points)
            return
        if inside != labels or (labels and type(node).__name__ == 'Line') or not has_points:
            return
        xs.extend((float(node.get_left()[0]), float(node.get_right()[0])))
        ys.extend((float(node.get_bottom()[1]), float(node.get_top()[1])))

    visit(mobj, False)
    if not xs:
        return None
    return min(xs), min(ys), max(xs), max(ys)


def _label_node(mobj):
    stack = [mobj]
    while stack:
        node = stack.pop()
        if getattr(node, '_animageo_is_label', False):
            return node
        stack.extend(reversed(getattr(node, 'submobjects', None) or ()))
    return None


def label_overlaps(boxes: dict, share: float = OVERLAP_SHARE) -> list:
    """Pairs of label boxes ``[x0, y0, x1, y1]`` whose intersection is at
    least ``share`` of the smaller one's area, sorted by ID."""
    ids = sorted(boxes, key=lambda k: (boxes[k][0], k))       # sweep along x
    pairs = []
    for i, a in enumerate(ids):
        ax0, ay0, ax1, ay1 = boxes[a]
        area_a = max(0.0, ax1 - ax0) * max(0.0, ay1 - ay0)
        for b in ids[i + 1:]:
            bx0, by0, bx1, by1 = boxes[b]
            if bx0 >= ax1:
                break
            area_b = max(0.0, bx1 - bx0) * max(0.0, by1 - by0)
            smaller = min(area_a, area_b)
            if smaller <= 0:
                continue
            dx = min(ax1, bx1) - max(ax0, bx0)
            dy = min(ay1, by1) - max(ay0, by0)
            if dx > 0 and dy > 0 and dx * dy >= share * smaller:
                pairs.append(sorted((a, b)))
    return sorted(pairs)


def label_point_overlaps(label_boxes: dict, points: dict) -> list:
    """Pairs ``[labelId, pointId]`` of a label box ``[x0, y0, x1, y1]`` that
    enters the marker of a drawn point (``{pointId: (cx, cy, r)}``, the same
    pixels), the label's own point included; sorted by ID."""
    import bisect
    order = sorted(points, key=lambda k: (points[k][0], k))
    xs = [points[k][0] for k in order]
    reach = max((points[k][2] for k in order), default=0.0)
    pairs = []
    for label_id in sorted(label_boxes):
        x0, y0, x1, y1 = label_boxes[label_id]
        hits = []
        for j in range(bisect.bisect_left(xs, x0 - reach), bisect.bisect_right(xs, x1 + reach)):
            cx, cy, r = points[order[j]]
            dx = cx - min(max(cx, x0), x1)
            dy = cy - min(max(cy, y0), y1)
            if r > 0 and dx * dx + dy * dy < r * r:
                hits.append(order[j])
        pairs.extend([label_id, p] for p in sorted(hits))
    return pairs


def _locus_box(value):
    pts = [p for p in value['points'] if p is not None]
    if not pts:
        return None
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def build_report(scene, doc, *, fmt: str, inputs=None) -> dict:
    """The ``animageo-render-report/v1`` of a scene loaded by ``loadDocument``."""
    from .. import __version__
    from .kernel.evaluate import evaluate
    from .paint import _scene_decoration, _scene_parallel_decoration, style_type_of
    from .registry import REGISTRY_VERSION

    doc = as_document(doc)
    export = scene.style.export
    names = scene.native_names
    states = evaluate(doc, inputs=inputs).elements
    by_name = {getattr(m, 'name', None): m for m in scene.mobjects}
    appearance = doc.data.get('appearance')
    appearance = appearance if isinstance(appearance, dict) else {}
    roles_of = {el_id: entry['role'] for el_id, entry in appearance.items()
                if isinstance(entry, dict) and entry.get('role') in ROLES}
    elements = {}
    label_boxes = {}
    markers = {}
    from ..geo import construction as geo
    for el_id in sorted(doc.elements):
        name = names.by_id[el_id]
        elem = scene.geo.element(name)
        mobj = by_name.get(name)
        record = {'state': states[el_id]['state'], 'visible': mobj is not None, 'box': None, 'label': None}
        role = roles_of.get(el_id)
        if role is not None:
            record['role'] = role
        if (scene._native_blocks_tikz and hasattr(getattr(elem, 'data', None), '_native_text_block')
                and scene._element_visible(elem)):
            projection, box = scene._native_block_report(elem)
            record.update(visible=True, textBlock=projection, box=_px_box(box, export))
        if mobj is not None:
            projection = getattr(mobj, '_animageo_text_block', None)
            if projection is not None:
                record['textBlock'] = projection
            decoration = _scene_decoration(scene, elem, style_type_of(doc, el_id))
            if decoration is not None:
                record['decoration'] = decoration
            decoration = _scene_parallel_decoration(scene, elem, style_type_of(doc, el_id))
            if decoration is not None:
                record['parallelDecoration'] = decoration
            box = _leaf_boxes(mobj, labels=False)
            if (states[el_id]['state'] == 'defined' and states[el_id]['type'] == 'locus'
                    and 'product' not in states[el_id]['value']):
                box = _locus_box(states[el_id]['value'])
            record['box'] = _px_box(box, export) if box is not None else None
            if box is not None and isinstance(getattr(elem, 'data', None), geo.Point):
                x0, y0, x1, y1 = record['box']
                markers[el_id] = ((x0 + x1) / 2, (y0 + y1) / 2, min(x1 - x0, y1 - y0) / 2)
            node = _label_node(mobj)
            label_box = _leaf_boxes(mobj, labels=True) if node is not None else None
            if label_box is not None:
                ax, ay = getattr(node, '_animageo_label_anchor', (None, None))
                anchor = None
                if ax is not None:
                    px = _px_box((ax, ay, ax, ay), export)
                    anchor = [px[0], px[1]]
                from ..labels import resolve_label_text
                record['label'] = {'box': _px_box(label_box, export), 'anchor': anchor,
                                   'text': resolve_label_text(scene, elem)}
                label_boxes[el_id] = record['label']['box']
        elements[el_id] = record
    for mark_id, targets in mark_targets(doc).items():
        record = elements[mark_id]
        elem = scene.geo.element(names.by_id[mark_id])
        shown = (record['state'] == 'defined' and elem is not None and bool(getattr(elem, 'visible', True))
                 and getattr(elem, '_native_show_if', True))
        boxes = [elements[t]['box'] for t in targets if shown and elements[t]['box'] is not None]
        record['visible'] = bool(boxes)
        record['box'] = [min(b[0] for b in boxes), min(b[1] for b in boxes),
                         max(b[2] for b in boxes), max(b[3] for b in boxes)] if boxes else None
    return {
        'format': REPORT_FORMAT,
        'documentId': doc.document_id,
        'kernel': {'library': __version__, 'registry': REGISTRY_VERSION},
        'fmt': fmt,
        'canvas': {'width': int(export['ptWidth']), 'height': int(export['ptHeight']),
                   'unit': float(export['ptUnit']),
                   'origin': [float(export['ptXZero']), float(export['ptYZero'])]},
        'elements': elements,
        'overlaps': label_overlaps(label_boxes),
        'pointOverlaps': label_point_overlaps(label_boxes, markers),
        'diagnostics': list(getattr(scene, 'native_diagnostics', [])),
    }
