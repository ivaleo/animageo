"""Source definitions and import-only value checks for loci and their gliders."""
from __future__ import annotations

import math
from dataclasses import dataclass

from .values import compare


@dataclass
class _LocusDefinition:
    trace: str
    mover: str
    path: str
    sampled: dict | None = None


def read_locus_definitions(infos, norm, ctx, point_of):
    """Keep the XML's argument roles, independently of the lowered graph."""
    from .ggb import ggb_value

    by_label = {info['label']: info for info in infos}
    for info in infos:
        args = info.get('inputs', [])
        if info['type'] != 'locus' or info.get('command') != 'Locus' or len(args) != 2:
            continue
        trace, mover = args
        driver = by_label.get(mover, {})
        paths = driver.get('inputs', [])
        if trace not in norm or driver.get('command') != 'Point' or len(paths) != 1 or paths[0] not in norm:
            continue
        path, = paths
        ctx.locus_definitions[norm[info['label']]] = _LocusDefinition(norm[trace], norm[mover], norm[path])
        path_info = by_label[path]
        if path_info['type'] == 'segment' and path_info.get('command') == 'Segment':
            # The carrier alone cannot verify the mover's range.
            ctx.locus_segment_ends[norm[path]] = ggb_value(path_info, point_of)


def read_locus_points(infos, norm, ctx):
    kinds = {info['label']: info['type'] for info in infos}
    for info in infos:
        args = info.get('inputs', [])
        if info.get('command') != 'Point' or len(args) != 2 or kinds.get(args[0]) != 'locus':
            continue
        name = norm[info['label']]
        forced = ctx.forced.get(name)
        if forced and forced[0] not in ('parse_error', 'unsupported_signature', 'no_registry_op'):
            continue
        raw = args[1].strip()
        if kinds.get(raw) == 'numeric':
            parameter = norm[raw]
        else:
            try:
                parameter = float(raw)
            except ValueError:
                continue
            if not math.isfinite(parameter):
                continue
        ctx.forced.pop(name, None)
        ctx.locus_points[name] = norm[args[0]], parameter


def check_loci(builder, evaluated, _scale):
    """Retain the evaluated samples, without assigning a source check result."""
    for name, definition in builder.ctx.locus_definitions.items():
        rec = builder.records.get(name)
        if rec is not None and rec.type == 'locus' and rec.status == 'translated':
            state = evaluated.elements[rec.native_ids[0]]
            if state['state'] == 'defined':
                definition.sampled = state['value']


def _verified_geometry(tr, ctx, source, norm, name, definition):
    """Prove a full segment/circle traversal under a chain of midpoints."""
    from ..kernel.numeric import tolerances
    from ..kernel.paths import frame

    def checked(label, kind):
        rec = tr.records.get(label)
        if (rec is not None and rec.type == kind and rec.status == 'translated'
                and rec.value_check == 'passed' and rec.native_value is not None):
            return rec
        return None

    def bindings(label, command, native_op, *slots):
        rec = tr.records.get(label)
        info = source.get(label, {})
        args = info.get('inputs', ())
        if rec is None or info.get('command') != command or len(args) != len(slots):
            return None
        inputs = tuple(norm.get(arg) for arg in args)
        refs = [tr.records.get(n) for n in inputs]
        if any(r is None or not r.native_ids for r in refs):
            return None
        op = tr.document['operations'].get(rec.op_id)
        expected = {slot: {'kind': 'ref', 'elementId': r.native_ids[0]} for slot, r in zip(slots, refs)}
        return inputs if op is not None and op['op'] == native_op and op['args'] == expected else None

    def free_point(label):
        rec = checked(label, 'point')
        xy = ctx.free_points.get(label)
        if (rec is not None and rec.free and source.get(label, {}).get('command') is None
                and tr.document['operations'][rec.op_id]['op'] == 'point.free'
                and rec.native_value['value'] == xy):
            return xy
        return None

    trace, mover, path = definition.trace, definition.mover, definition.path
    if (definition.sampled is None or trace == mover or mover not in ctx.free_points
            or checked(mover, 'point') is None
            or bindings(name, 'Locus', 'locus.of_point', 'trace', 'mover') != (trace, mover)
            or bindings(mover, 'Point', 'point.on_path', 'path') != (path,)):
        return None

    circle = None
    path_rec = checked(path, 'segment')
    if path_rec is not None:
        ends = bindings(path, 'Segment', 'segment.by_points', 'a', 'b')
        saved = ctx.locus_segment_ends.get(path)
        if not saved or saved['kind'] != 'segment' or compare(saved, path_rec.native_value, tr.scale)[0] != 'passed':
            return None
        interval, closed = [0., 1.], False
    else:
        path_rec = checked(path, 'circle')
        saved = ctx.expected.get(path)
        if path_rec is None or not saved or saved['kind'] != 'circle' or saved['value'] is None:
            return None
        ends = bindings(path, 'Circle', 'circle.center_point', 'center', 'through')
        interval, closed = [0., math.tau], True
        shape = path_rec.native_value['value']
        circle = shape['center'], shape['radius']
    if ends is None or any(free_point(n) is None for n in ends):
        return None

    # Each midpoint with a fixed anchor is an orientation-preserving
    # homothety. This excludes intersections, expressions and hidden inputs,
    # even if they happen to reproduce the saved pose.
    anchors, visited = [], set()
    while trace != mover:
        if trace in visited or trace not in ctx.free_points or checked(trace, 'point') is None:
            return None
        visited.add(trace)
        pair = bindings(trace, 'Midpoint', 'point.midpoint', 'a', 'b')
        if pair is None:
            return None
        a, b = pair
        anchor = free_point(b)
        trace = a
        if anchor is None:
            anchor = free_point(a)
            trace = b
        if anchor is None:
            return None
        anchors.append(anchor)

    value = definition.sampled
    if value['range'] != interval or value['closed'] != closed:
        return None
    f = frame('locus', value, scale=tr.scale)
    decide = tolerances(tr.scale).decide_length
    if len(f.vertices) < 2 or any(a is None or b is None or not decide < math.dist(a, b) <= f.gap
                                  for a, b in zip(f.vertices, f.vertices[1:])):
        return None
    if circle is not None:
        center, radius = circle
        for anchor in reversed(anchors):
            center = tuple((x + y) / 2 for x, y in zip(center, anchor))
            radius /= 2
        circle = center, radius
    return f, circle


def _inside_circular_cap(saved, t, f, circle):
    """The local region between the projected chord and its minor arc."""
    n = len(f.vertices) - 1
    w = t * n  # same chord index as point_at; the frame includes the closing chord
    if not 0 < w < n or w.is_integer():
        return False  # no allowance for an endpoint projection
    k = math.floor(w)
    a, b = f.vertices[k:k + 2]
    length = math.dist(a, b)
    ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
    x, y = saved[0] - a[0], saved[1] - a[1]
    if not 0 < x * ux + y * uy < length:
        return False
    center, radius = circle
    side = ux * y - uy * x
    center_side = ux * (center[1] - a[1]) - uy * (center[0] - a[0])
    return (side > 0 > center_side or side < 0 < center_side) and math.dist(saved, center) <= radius


def finish_locus_checks(tr, ctx, infos, norm):
    """Apply midpoint proofs and the cap allowance, returning proved locus IDs."""
    if not ctx.locus_definitions:
        return set()
    source = {norm[info['label']]: info for info in infos}
    proved, circles = set(), {}
    for name, definition in ctx.locus_definitions.items():
        proof = _verified_geometry(tr, ctx, source, norm, name, definition)
        if proof is not None:
            f, circle = proof
            rec = tr.records[name]
            rec.value_check = 'passed'
            proved.add(rec.native_ids[0])
            if circle is not None:
                circles[name] = rec.native_ids[0], f, circle
    if not circles:
        return proved

    for rec in tr.records.values():
        if (rec.signature != 'point_L' or rec.value_check != 'failed' or rec.delta is None
                or rec.name not in ctx.free_points):
            continue
        info = source.get(rec.name, {})
        args = info.get('inputs', ())
        if info.get('command') != 'Point' or len(args) != 1:
            continue
        geometry = circles.get(norm.get(args[0]))
        if geometry is None:
            continue
        path, f, circle = geometry
        op = tr.document['operations'][rec.op_id]
        if op['op'] != 'point.on_path' or op['args'].get('path') != {'kind': 'ref', 'elementId': path}:
            continue
        t = tr.document['inputs'][rec.native_ids[0]]['value']
        if _inside_circular_cap(ctx.free_points[rec.name], t, f, circle):
            rec.value_check = 'passed'
    return proved
