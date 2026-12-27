"""Reconstruct glider indices on a proved circular locus in the saved view."""
from __future__ import annotations

import math

from ..kernel import ggb_locus, paths
from ..kernel.numeric import tolerances
from .ggb import _float


def _scales(view):
    system = view.find('coordSystem') if view is not None else None
    if system is None:
        return None
    sx = _float(system.get('scale'))
    sy = _float(system.get('yscale')) if 'yscale' in system.attrib else sx
    return (sx, sy) if sx and sx > 0 and sy and sy > 0 else None


def _point_on(source, op, path):
    """A single-argument Point with a saved position and a verified input."""
    if op['op'] != 'point.on_path' or op['args'] != {'path': {'kind': 'ref', 'elementId': path}}:
        return None
    eid = op['outputs'][0]['elementId']
    rec = source.by_id.get(eid)
    if rec is None or rec.type != 'point' or rec.status != 'translated' or eid not in source.doc['inputs']:
        return None
    info = source.infos.get(rec.name, {})
    raw = info.get('inputs', ())
    parent = source.by_id.get(path)
    if (info.get('command') != 'Point' or len(raw) != 1 or parent is None
            or source.norm.get(raw[0]) != parent.name):
        return None
    return source.ctx.free_points.get(rec.name)


def _singletons(source, verified, tol):
    """Keep three separately editable points, even when all start coincident."""
    recovered = set()
    for point in verified:
        for op in source.children(point):
            if op['op'] != 'circle.three_points':
                continue
            ids = [op['args'][slot].get('elementId') for slot in 'abc']
            if len(set(ids)) != 3 or not all(k in verified and verified[k] == verified[point] for k in ids):
                continue
            eid = next((o['elementId'] for o in op['outputs'] if o['slot'] == 'circle'), None)
            rec = source.by_id.get(eid)
            if rec is None or rec.status != 'translated':
                continue
            info = source.infos.get(rec.name, {})
            if (info.get('command') != 'Circle' or [source.norm.get(k) for k in info.get('inputs', ())]
                    != [source.by_id[k].name for k in ids]):
                continue
            saved = source.ctx.expected.get(rec.name) or {}
            value = saved.get('value')
            if (saved.get('kind') != 'circle' or not value or value['radius'] != 0
                    or math.dist(value['center'], verified[point]) > tol):
                continue
            op['op'] = 'circle.three_points_ggb'
            # At the centre every angle is valid. The projection of the
            # saved point is zero, so a fallback angle is no longer needed.
            for child in source.children(eid):
                xy = _point_on(source, child, eid)
                if xy is not None and math.dist(xy, value['center']) <= tol:
                    glider = child['outputs'][0]['elementId']
                    source.doc['inputs'][glider]['value'] = 0.
                    recovered.add(source.by_id[glider].name)
    if recovered:
        source.tr.warnings[:] = [w for w in source.tr.warnings
                                 if w['code'] != 'path_parameter_default' or w['name'] not in recovered]


def adopt_grid(source, lowering, value, view):
    """Only replace gliders certified by the saved chord or its true circle."""
    scales = _scales(view)
    if scales is None or lowering.circle is None:
        return
    sx, sy = scales
    tol = tolerances(source.tr.scale).decide_length
    frame = ggb_locus.frame(value, lowering.turns, sx, sy, tol)
    if frame is None or frame.kind != 'polyline':
        return
    center, radius = lowering.circle
    verified = {}
    for op in source.children(lowering.eid):
        saved = _point_on(source, op, lowering.eid)
        if saved is None:
            continue
        index = paths.project(frame, *saved, tol)
        xy = paths.point_at(frame, index)
        on_chord = math.dist(saved, (xy['x'], xy['y'])) <= tol
        if not on_chord and abs(math.dist(center, saved) - radius) > tol:
            continue
        eid = op['outputs'][0]['elementId']
        op['op'] = 'point.on_ggb_locus'
        for slot, param in (('turns', lowering.turns), ('scaleX', sx), ('scaleY', sy)):
            op['args'][slot] = {'kind': 'number', 'value': param}
        source.doc['inputs'][eid]['value'] = index
        if on_chord:
            verified[eid] = saved
        else:
            source.reprojected[eid] = (xy['x'], xy['y'])
    _singletons(source, verified, tol)
