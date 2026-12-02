"""Source definitions and import-only value checks for loci and their gliders."""
from __future__ import annotations

import math

from .values import compare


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
        ctx.locus_definitions[norm[info['label']]] = norm[trace], norm[mover], norm[path]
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


def _verified_input(builder, name):
    rec = builder.records.get(name)
    if rec is not None and rec.value_check == 'passed' and rec.native_value is not None:
        return rec
    return None


def _verified_path(builder, name, scale):
    rec = _verified_input(builder, name)
    if rec is None:
        return False
    if rec.type == 'segment':
        saved = builder.ctx.locus_segment_ends.get(name)
        return (saved is not None and saved['kind'] == 'segment'
                and compare(saved, rec.native_value, scale)[0] == 'passed')
    saved = builder.ctx.expected.get(name)
    # Only use a saved value that checks the path, not just its carrier
    # (arc/sector ranges, for example, are not verified by a circle matrix).
    return (rec.type in ('line', 'circle', 'polygon') and saved is not None
            and saved['kind'] == rec.type and saved['value'] is not None)


def _check_definitions(builder, evaluated, scale):
    """Verify the construction, not a GeoGebra sampling grid absent from XML."""
    from ..kernel.paths import frame, locus_reason

    ctx = builder.ctx
    doc = builder.doc
    verified = {}
    for name, (trace, mover, path) in ctx.locus_definitions.items():
        rec = builder.records.get(name)
        if rec is None or rec.type != 'locus' or rec.status != 'translated':
            continue
        trace_rec, mover_rec = (_verified_input(builder, n) for n in (trace, mover))
        if (trace_rec is None or mover_rec is None or trace not in ctx.free_points
                or mover not in ctx.free_points or not _verified_path(builder, path, scale)):
            continue
        trace_id, mover_id, path_id = (builder.element_of[n] for n in (trace, mover, path))
        op = doc['operations'][rec.op_id]
        driver = doc['operations'][mover_rec.op_id]
        if (op['op'] != 'locus.of_point'
                or op['args'] != {'trace': {'kind': 'ref', 'elementId': trace_id},
                                  'mover': {'kind': 'ref', 'elementId': mover_id}}
                or driver['op'] != 'point.on_path'
                or driver['args'].get('path') != {'kind': 'ref', 'elementId': path_id}):
            continue
        locus_id = rec.native_ids[0]
        state = evaluated.elements[locus_id]
        if state['state'] != 'defined':
            continue
        value = state['value']
        path_frame = frame('locus', value, scale=evaluated.tolerances.scale)
        if locus_reason(path_frame, evaluated.tolerances.decide_length) is None:
            rec.value_check = 'passed'
            verified[locus_id] = value['range'], path_frame, mover_id, trace_id
    return verified


def check_loci(builder, evaluated, scale):
    """Accept a projected XML coordinate within its own native chord's sag."""
    from ..kernel.evaluate import evaluate

    verified = _check_definitions(builder, evaluated, scale)
    if not verified:
        return
    doc = builder.doc
    probes = {}
    for rec in builder.records.values():
        if (rec.signature != 'point_L' or rec.value_check != 'failed' or rec.delta is None
                or rec.name not in builder.ctx.free_points):
            continue
        op = doc['operations'][rec.op_id]
        if op['op'] != 'point.on_path':  # fixed Point(locus, t) must check the given parameter
            continue
        locus_id = op['args']['path']['elementId']
        if locus_id not in verified:
            continue
        (lo, hi), path_frame, mover_id, trace_id = verified[locus_id]
        n = len(path_frame.vertices) - 1
        t = doc['inputs'][rec.native_ids[0]]['value']
        k = min(math.floor(t * n), n - 1)
        a, b = path_frame.vertices[k:k + 2]
        if a is None or b is None:
            continue
        length = math.dist(a, b)
        if not evaluated.tolerances.decide_length < length <= path_frame.gap:
            continue
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        x, y = builder.ctx.free_points[rec.name]
        if not 0 < (x - a[0]) * ux + (y - a[1]) * uy < length:
            continue  # no chord allowance at a clamped endpoint
        key = locus_id, k
        if key not in probes:
            mid = lo + ((k + .5) * (hi - lo)) / n
            st = evaluate(doc, inputs={mover_id: {'kind': 'pathParameter', 'value': mid}}).elements[trace_id]
            sag = 0.0
            if st['state'] == 'defined':
                dx, dy = st['value']['x'] - a[0], st['value']['y'] - a[1]
                if 0 < dx * ux + dy * uy < length:
                    sag = abs(ux * dy - uy * dx)
            probes[key] = sag
        if rec.delta <= probes[key]:
            rec.value_check = 'passed'
