"""Checked analytic lowerings for verified GeoGebra locus profiles."""

from __future__ import annotations

import math
import re
from collections import defaultdict
from dataclasses import replace
from functools import partial

from .construction import _check_record_value
from .ggb_inline import HELPER_APPEARANCE
from .keys import element_id, operation_id
from .values import TOL_IMPORT, compare, native_report_value


class _Unproved(Exception):
    """The source or saved geometry does not establish a profile."""


def _need(condition):
    if not condition:
        raise _Unproved


def _ref(eid):
    return {'kind': 'ref', 'elementId': eid}


def _num(value):
    return {'kind': 'number', 'value': value}


def _sub(a, b):
    return a[0] - b[0], a[1] - b[1]


def _cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def _lerp(a, b, t):
    return tuple(x + t * (y - x) for x, y in zip(a, b))


def _rotate(p, angle):
    co, si = math.cos(angle), math.sin(angle)
    return co * p[0] - si * p[1], si * p[0] + co * p[1]


class _Source:
    """Match both the source argument roles and their actual native bindings."""

    def __init__(self, tr, ctx, infos, norm, constr, midpoint_loci):
        self.tr, self.ctx, self.norm = tr, ctx, norm
        self.constr = constr
        self.infos = {norm[i['label']]: i for i in infos}
        self.by_id = {eid: rec for rec in tr.records.values() for eid in rec.native_ids}
        self.doc = tr.document
        self.tol = tr.scale * TOL_IMPORT
        self.helpers = {}
        self.witnesses = {}
        self.reprojected = {}
        self.midpoint_loci = midpoint_loci
        self._users = None

    def eid(self, source_name):
        rec = self.tr.records.get(source_name)
        _need(rec is not None and len(rec.native_ids) == 1)
        return rec.native_ids[0]

    def match(self, eid, op_name, command, *slots, check=True):
        rec = self.by_id.get(eid)
        _need(rec is not None and rec.status == 'translated' and (not check or rec.value_check == 'passed'))
        op = self.doc['operations'].get(rec.op_id)
        info = self.infos.get(rec.name, {})
        raw = info.get('inputs', ())
        _need(op is not None and op['op'] == op_name and info.get('command') == command
              and len(raw) == len(slots) and set(op['args']) == set(slots))
        # Lines, circles and point intermediates need saved values. A regular polygon
        # has no saved vertex list of its own; its exact definition is checked below.
        if check and rec.type in ('line', 'circle', 'point'):
            saved = self.ctx.expected.get(rec.name)
            _need(saved is not None and saved.get('value') is not None and rec.native_value is not None)
        out = []
        for slot, token in zip(slots, raw):
            if slot == 'angle':
                _need(re.fullmatch(r'[+-]?\d{1,3}°', token.strip()))
                arg = math.radians(int(token.strip()[:-1]))
                given = op['args'][slot]
                _need(given.get('kind') == 'number' and abs(given['value'] - arg) < 1e-14)
            elif slot == 'n':
                _need(token.strip() == '3')
                arg = 3
                _need(op['args'][slot] == _num(arg))
            else:
                arg = self.eid(self.norm.get(token))
                _need(op['args'][slot] == _ref(arg))
            out.append(arg)
        return out

    def free(self, eid):
        self.match(eid, 'point.free', None)
        rec = self.by_id[eid]
        xy = self.ctx.free_points.get(rec.name)
        _need(rec.free and xy is not None and rec.native_value['value'] == xy)
        return xy

    def children(self, eid):
        """Real graph users, not style or visibility references."""
        from ..document import iter_refs

        if self._users is None:
            self._users = defaultdict(list)
            for op in self.doc['operations'].values():
                for ref in {ref for arg in op['args'].values() for ref in iter_refs(arg)}:
                    self._users[ref].append(op)
        return self._users.get(eid, ())

    def descendants(self, eid, *, follow=None):
        """Walk element bindings, including unnamed helper outputs."""
        seen, pending = {eid}, [eid]
        while pending:
            for op in self.children(pending.pop()):
                for out in op['outputs']:
                    dep = out['elementId']
                    if dep not in seen and (follow is None or follow(dep)):
                        seen.add(dep)
                        pending.append(dep)
                        yield dep

    def data_of(self, name):
        obj = self.constr.objectByName(name)
        return obj.data if obj is not None else None

    def element_of(self, name):
        rec = self.tr.records.get(name)
        return rec.native_ids[-1] if rec is not None and rec.native_ids else None

    def apply_checks(self, records):
        self.tr.records.update(records)
        self.by_id.update((eid, rec) for rec in records.values() for eid in rec.native_ids)
        self._users = None

    def check_records(self, document, evaluated, ids):
        from .ggb_conic import check_line_orientations

        checked = {}
        for eid in ids:
            rec = self.by_id.get(eid)
            if rec is None or rec.status != 'translated' or rec.type == 'text' or rec.name in checked:
                continue
            copy = replace(rec)
            _check_record_value(copy, evaluated.elements[rec.native_ids[0]], ctx=self.ctx,
                                operations=document['operations'], scale=evaluated.tolerances.scale,
                                data_of=self.data_of, element_of=self.element_of)
            checked[rec.name] = copy
        check_line_orientations(document, checked, self.infos.values(), self.norm, evaluated=evaluated)
        return checked

    def finish(self, document, entries):
        """Check report values on the returned document, without editing it."""
        from ..kernel.evaluate import evaluate
        from ..kernel.paths import frame, locus_reason
        from .ggb_source_commands import unmatched_segment_angles
        from .report import categorize

        self.doc, self._users = document, None
        carried = {eid: e for e in entries if e['category'] in ('editable', 'differs')
                   for eid in e['native_ids']}
        self.by_id = {eid: e['rec'] for eid, e in carried.items() if 'rec' in e}
        roots = self.witnesses.keys() & carried.keys()
        midpoints = self.midpoint_loci & carried.keys()
        if not roots and not midpoints:
            return
        evaluated = evaluate(document)
        scale = evaluated.tolerances.scale
        states = evaluated.elements
        downstream = {eid for root in roots for eid in self.descendants(root)}
        checked = self.check_records(document, evaluated, downstream - roots)
        for op_id in unmatched_segment_angles(self.ctx, checked, states, scale):
            for out in document['operations'][op_id]['outputs']:
                rec = self.by_id.get(out['elementId'])
                if rec is not None and rec.name in checked:
                    check = checked[rec.name]
                    check.value_check, check.delta = 'failed', None
                    check.detail = 'Сохранённое значение или сектор угла не воспроизводится.'

        proved_paths = set()
        for eid in midpoints:
            state = states[eid]
            if state['state'] != 'defined':
                continue
            f = frame('locus', state['value'], scale=scale)
            if locus_reason(f, evaluated.tolerances.decide_length) is None:
                proved_paths.add(eid)
        for eid in sorted(roots):
            rec = replace(self.by_id[eid])
            checked[rec.name] = rec
            verify, circle = self.witnesses[eid]
            state = states[eid]
            value = state.get('value') if state['state'] == 'defined' else None
            rec.native_value = native_report_value(rec.type, value)
            try:
                _need(value is not None)
                f = verify(value, scale)
            except _Unproved:
                rec.value_check, rec.delta = 'not_checked', None
                continue
            rec.value_check, rec.delta = 'passed', None
            proved_paths.add(eid)
            if circle is not None:
                _check_gliders(self, eid, checked, f, circle)
        zero_radius = _zero_radius_diagnostics(self, checked, states, proved_paths)
        checked.update(self.check_records(document, evaluated, {
            eid for eid in zero_radius if self.by_id[eid].name not in checked
        }))

        for eid in sorted((downstream - roots) | zero_radius.keys()):
            entry = carried.get(eid)
            if entry is not None and entry.get('rec') is not None and entry['rec'].type == 'text':
                rec = _check_text(entry, states[eid], scale)
                checked[rec.name] = rec

        for eid, detail in zero_radius.items():
            rec = checked.get(self.by_id[eid].name)
            if rec is not None and not (rec.detail or '').startswith(detail):
                rec.detail = f'{detail} {rec.detail}' if rec.detail else detail

        changed = []
        for e in entries:
            rec = e.get('rec')
            if rec is not None and rec.name in checked and e['category'] in ('editable', 'differs'):
                rec = checked[rec.name]
                e.update(rec=rec, value_check=rec.value_check, reason=rec.reason, detail=rec.detail)
                changed.append(e)
        categorize(changed)  # Only retained entries are reclassified; their geometry is unchanged.


def _check_text(entry, state, scale):
    """Recheck the promoted template against its verified text and saved anchor."""
    rec = replace(entry['rec'])
    shown = rec.native_value['text']
    anchor = entry['ggb_value']['anchor']
    value = state.get('value') if state['state'] == 'defined' else None
    rec.native_value = None
    rec.value_check, rec.delta = 'failed', None
    if value is not None:
        rec.native_value = {'kind': 'text', 'text': value['text'], 'anchor': value['anchor']}
        delta = math.dist(value['anchor'], anchor)
        rec.delta = delta if value['text'] == shown else None
        if value['text'] == shown and delta <= TOL_IMPORT * scale:
            rec.value_check = 'passed'
    return rec


class _Lowering:
    """An atomic trial, with private helpers owned by the original operation."""

    def __init__(self, source, rec):
        self.source, self.rec = source, rec
        self.doc = source.doc
        self.ops, self.elements = {}, {}
        self.rechecked = {}
        self.circle = None
        self.eid, = rec.native_ids

    def emit(self, suffix, op, args, slot, kind=None):
        key = self.rec.key + '/trace/' + suffix
        oid, eid = operation_id(self.source.ctx.namespace, key), element_id(self.source.ctx.namespace, key)
        _need(oid not in self.doc['operations'] and eid not in self.doc['elements'])
        self.ops[oid] = {'id': oid, 'op': op, 'args': args, 'outputs': [{'slot': slot, 'elementId': eid}]}
        self.elements[eid] = {'id': eid, 'type': kind or slot, 'displayName': '',
                              'producer': {'operationId': oid, 'slot': slot},
                              'origin': {'kind': 'auto', 'source': self.rec.op_id}}
        return _ref(eid)

    def clone(self, eid, args, suffix):
        el = self.doc['elements'][eid]
        slot = el['producer']['slot']
        old = self.doc['operations'][el['producer']['operationId']]
        return self.emit(suffix, old['op'], dict(old['args'], **args), slot, el['type'])

    def trial(self, op_name, args, kind):
        from ..kernel.evaluate import evaluate

        oid, eid = self.rec.op_id, self.eid
        op = dict(self.doc['operations'][oid], op=op_name, args=args, outputs=[{'slot': kind, 'elementId': eid}])
        el = dict(self.doc['elements'][eid], type=kind, producer={'slot': kind, 'operationId': oid})
        self.ops[oid] = op
        self.result = el
        self.candidate = dict(self.doc, operations=self.doc['operations'] | self.ops,
                              elements=self.doc['elements'] | self.elements | {eid: el})
        return evaluate(self.candidate)

    def check_dependants(self, evaluated):
        from .ggb_source_commands import unmatched_segment_angles

        source = self.source
        self.rechecked = source.check_records(self.candidate, evaluated, source.descendants(self.eid))
        # If the ordinary importer would have dropped a translated sector,
        # keep the original graph rather than committing a partial lowering.
        _need(not any(unmatched_segment_angles(source.ctx, self.rechecked, evaluated.elements,
                                              evaluated.tolerances.scale)))

    def apply(self, value):
        from .style import ggb_style

        self.doc['operations'].update(self.ops)
        self.doc['elements'].update(self.elements)
        self.doc['elements'][self.eid] = self.result
        for eid in self.elements:
            self.doc['appearance'][eid] = dict(HELPER_APPEARANCE)
        style = ggb_style(self.source.infos[self.rec.name])
        stroke = style.get('stroke', style.get('label_color'))
        if stroke is not None:
            self.doc['appearance'].setdefault(self.eid, {}).setdefault('overrides', {})['stroke'] = stroke
        self.rec.type = self.result['type']
        self.rec.value_check = 'passed'
        self.rec.native_value = native_report_value(self.rec.type, value)
        self.source.apply_checks(self.rechecked)
        self.source.helpers[self.eid] = set(self.elements)
        self.source.witnesses[self.eid] = self.verify, self.circle


def _agree(sampled, trace_at, interval, closed, tol):
    _need(sampled is not None and sampled['range'] == interval and sampled['closed'] == closed)
    points = sampled['points']
    _need(len(points) >= 3)
    lo, hi = interval
    count = len(points) if closed else len(points) - 1
    _need(all(p is not None and math.dist(p, trace_at(lo + i * (hi-lo) / count)) <= tol
              for i, p in enumerate(points)))


def _affine(source, lowering, trace, mover, path, sampled):
    """A rotated fixed carrier cuts another fixed carrier; the centroid is affine."""
    from ..kernel.ops.locus import clip_affine

    _need(not source.children(lowering.eid))  # replacing a locus by a line changes path parameters
    a, b = source.match(path, 'line.by_points', 'Line', 'a', 'b')
    poly, = source.match(trace, 'polygon.centroid', 'Centroid', 'polygon')
    x, z, _ = source.match(poly, 'polygon.regular_ggb', 'Polygon', 'a', 'b', 'n')
    _need(x == mover)
    first, second = source.match(z, 'intersect.line_line', 'Intersect', 'first', 'second')
    if source.by_id[first].command == 'Rotate':
        fixed, turned, turned_slot = second, first, 'first'
    else:
        fixed, turned, turned_slot = first, second, 'second'
    base, angle, pivot = source.match(turned, 'transform.rotate', 'Rotate', 'obj', 'angle', 'center')
    _need(pivot == mover)
    fixed_ends = source.match(fixed, 'line.by_points', 'Line', 'a', 'b')
    base_ends = source.match(base, 'line.by_points', 'Line', 'a', 'b')
    common = set(fixed_ends) & set(base_ends)
    _need(len(common) == 1)
    c, = common
    _need(len({a, b, c}) == 3 and set(fixed_ends) == {b, c} and set(base_ends) == {a, c})
    pa, pb, pc = map(source.free, (a, b, c))
    u, v = _sub(pb, pa), _sub(pc, pb)
    w = _rotate(_sub(pc, pa), angle)
    det = _cross(v, w)
    _need(abs(det) > 1e-7 * math.hypot(*v) * math.hypot(*w))

    def meet(p):
        shift = _rotate(_sub(pa, p), angle)
        return _lerp(pb, pc, _cross((p[0] + shift[0] - pb[0], p[1] + shift[1] - pb[1]), w) / det)

    def centroid(p):
        q = meet(p)
        w = _rotate(_sub(q, p), math.pi/3)
        return tuple((2*x+y+s)/3 for x, y, s in zip(p, q, w))

    # The side vector is affine. Its minimum length over the whole mover
    # line must stay well above the triangle/centroid degeneracy tolerances.
    d0, d1 = _sub(meet(pa), pa), _sub(meet(pb), pb)
    change = _sub(d1, d0)
    m = math.hypot(*change)
    minimum = abs(_cross(d0, change)) / m if m else math.hypot(*d0)
    _need(minimum > source.tol)
    ca, cb = centroid(pa), centroid(pb)
    direction = _sub(cb, ca)
    _need(math.hypot(*direction) > source.tol and math.hypot(*u) > source.tol)
    view = source.doc['viewDefaults']['bounds']
    view_interval = clip_affine(ca, direction, view)
    _need(view_interval is not None and view_interval[0] < view_interval[1])
    _agree(sampled, lambda t: centroid(_lerp(pa, pb, t)), sampled['range'], False, source.tol)

    def trace_at(p, name):
        rot = lowering.clone(turned, {'center': _ref(p)}, name + '/rotated')
        intersection = lowering.clone(z, {turned_slot: rot}, name + '/intersection')
        triangle = lowering.clone(poly, {'a': _ref(p), 'b': intersection}, name + '/triangle')
        return lowering.clone(trace, {'polygon': triangle}, name + '/centroid')

    aa, bb = trace_at(a, 'a'), trace_at(b, 'b')
    ev = lowering.trial('line.by_points', {'a': aa, 'b': bb}, 'line')
    expected = native_report_value('line', {'p': ca, 'dir': direction})
    state = ev.elements[lowering.eid]
    _need(state['state'] == 'defined')
    lowering.verify = partial(_verify_line, expected)
    lowering.verify(state['value'], ev.tolerances.scale)
    return state['value']


def _verify_line(expected, value, scale):
    _need(compare(expected, native_report_value('line', value), scale)[0] == 'passed')


def _verify_circle(trace_at, value, scale):
    from ..kernel.numeric import tolerances
    from ..kernel.paths import frame

    _agree(value, trace_at, [0., math.tau], True, TOL_IMPORT * scale)
    f = frame('locus', value, scale=scale)
    decide = tolerances(scale).decide_length
    _need(all(decide < math.dist(a, b) <= f.gap for a, b in zip(f.vertices, f.vertices[1:])))
    return f


def _circular(source, lowering, trace, mover, path, sampled):
    """Pairwise intersections of three directions turning 120 degrees apart."""

    center, through = source.match(path, 'circle.center_point', 'Circle', 'center', 'through')
    _need(math.dist(source.free(center), source.free(through)) > source.tol)
    circle, = source.match(trace, 'point.center', 'Center', 'of')
    vertices = source.match(circle, 'circle.three_points', 'Circle', 'a', 'b', 'c')
    pairs = [source.match(p, 'intersect.line_line', 'Intersect', 'first', 'second') for p in vertices]
    lines = set(line for pair in pairs for line in pair)
    _need(len(lines) == 3 and len({frozenset(pair) for pair in pairs}) == 3 and all(a != b for a, b in pairs))
    anchors = []
    points = {mover}
    for line in sorted(lines):
        anchor, chord = source.match(line, 'line.parallel', 'Line', 'point', 'base')
        a, b = source.match(chord, 'line.by_points', 'Line', 'a', 'b')
        xy = source.free(anchor)
        points.update((a, b))
        anchors.append((xy, frozenset((a, b))))
    _need(len(points) == 3 and len({p for _, p in anchors}) == 3 and all(len(p) == 2 for _, p in anchors))
    turns = {}
    for p in points - {mover}:
        predecessor, angle, pivot = source.match(p, 'transform.rotate', 'Rotate', 'obj', 'angle', 'center')
        _need(pivot == center and abs(angle) == math.tau/3)
        turns[p] = predecessor, angle
    first = next((p for p, (pre, _) in turns.items() if pre == mover), None)
    _need(first is not None)
    second, = points - {first, mover}
    step = turns[first][1]
    _need(turns[second] == (first, step))
    offsets = {frozenset((a, b)): (k + .5)*step for k, (a, b) in
               enumerate(((mover, first), (first, second), (second, mover)))}

    # For normals u_i, a common signed distance to the three sides gives
    # the center T = (2/3) sum u_i (u_i dot A_i), since sum u_i = 0 and
    # sum u_i u_i^T = 3/2 I. Rotating u_i makes T a second harmonic.
    def center_at(t):
        result = [0., 0.]
        for anchor, pair in anchors:
            u = math.cos(t + offsets[pair]), math.sin(t + offsets[pair])
            dot = u[0]*anchor[0] + u[1]*anchor[1]
            for j in (0, 1):
                result[j] += (2/3)*u[j]*dot
        return result

    mean = [sum(a[j] for a, _ in anchors) / 3 for j in (0, 1)]
    radius = math.dist(center_at(0), mean)
    interval = [0., math.tau]
    _need(radius > source.tol)
    _agree(sampled, center_at, interval, True, source.tol)

    # The equilateral triangle's centroid is its circumcenter, including
    # the continuous limit when all three vertices meet. Keep the actual
    # source circle and center unchanged, and use that identity only for
    # tracing. Thus no r=0 circle is manufactured at the coincidence.
    a, b, c = map(_ref, vertices)
    mid = lowering.emit('center/midpoint', 'point.midpoint', {'a': a, 'b': b}, 'point')
    trace_ref = lowering.emit('center/mean', 'point.divide', {'a': mid, 'b': c, 'm': _num(1), 'n': _num(2)}, 'point')
    return _circle_trial(lowering, trace_ref, mover, center_at, (mean, radius), turns=2)


def _circle_trial(lowering, trace_ref, mover, trace_at, circle, *, turns):
    ev = lowering.trial('locus.of_point', {'trace': trace_ref, 'mover': _ref(mover)}, 'locus')
    state = ev.elements[lowering.eid]
    _need(state['state'] == 'defined')
    value = state['value']
    lowering.turns = turns
    lowering.circle = circle
    lowering.verify = partial(_verify_circle, trace_at)
    f = lowering.verify(value, ev.tolerances.scale)
    lowering.check_dependants(ev)
    _check_gliders(lowering.source, lowering.eid, lowering.rechecked, f, lowering.circle, trial=True)
    return value


def _diameter(source, circle):
    center, through = source.match(circle, 'circle.center_point', 'Circle', 'center', 'through')
    a, b = source.match(center, 'point.midpoint', 'Midpoint', 'a', 'b')
    _need(a != b and through in (a, b))
    return a, b


def _second_intersection(source, point, start, known):
    """Verify the original indexed command and its importer-owned root."""
    rec = source.by_id.get(point)
    _need(rec is not None and rec.status == 'translated' and rec.value_check == 'passed')
    info = source.infos.get(rec.name, {})
    raw = info.get('inputs', ())
    _need(info.get('command') == 'Intersect' and len(raw) == 3 and raw[2].strip() == '2')
    saved = source.ctx.expected.get(rec.name)
    _need(saved is not None and saved.get('value') is not None and rec.native_value is not None)
    root = source.ctx.gated_roots.get(point)
    _need(root in source.doc['elements'])
    producer = source.doc['elements'][root]['producer']
    op = source.doc['operations'][producer['operationId']]
    _need(op['op'] == 'intersect.other_than' and op['args']['known'] == _ref(known))
    line, circle = (op['args'][k]['elementId'] for k in ('first', 'second'))
    _need({source.eid(source.norm.get(token)) for token in raw[:2]} == {line, circle})
    _need(source.match(line, 'line.by_points', 'Line', 'a', 'b') == [start, known])
    a, b = _diameter(source, circle)
    _need(a == known)
    return b


def _diameter_chain(source, lowering, trace, mover, path, sampled):
    """Trace the midpoint of two projections onto parallel diameter chords."""
    a, b = _diameter(source, path)
    y, w = source.match(trace, 'point.midpoint', 'Midpoint', 'a', 'b')
    c = _second_intersection(source, y, mover, b)
    line, other = source.match(w, 'intersect.line_line', 'Intersect', 'first', 'second')
    z, d = source.match(line, 'line.by_points', 'Line', 'a', 'b')
    _need(source.match(other, 'line.by_points', 'Line', 'a', 'b') == [mover, a])
    _need(_second_intersection(source, z, y, c) == d and len({a, b, c, d}) == 4)
    a, b, c, d = map(source.free, (a, b, c, d))
    _need(min(math.dist(a, b), math.dist(b, c), math.dist(c, d)) > source.tol)

    # X moves on the circle with diameter AB. By Thales' theorem AX and
    # CY are parallel, and BX and DZ are perpendicular to them. Let M and
    # N bisect AC and BD, and let u run along AX. The trace is then
    # M + u (u · (N-M)). The angle of u is half (t + arg(B-A)) modulo π.
    m, n = _lerp(a, c, .5), _lerp(b, d, .5)
    center = _lerp(m, n, .5)
    radius = math.dist(m, n)/2
    _need(radius > source.tol)
    dx, dy = _sub(n, m)
    angle = math.atan2(b[1]-a[1], b[0]-a[0])

    def trace_at(t):
        x, y = _rotate((dx/2, -dy/2), t+angle)
        return center[0]+x, center[1]+y

    _agree(sampled, trace_at, [0., math.tau], True, source.tol)
    # Keep the original construction live. A new gap or an edited
    # incidence invalidates the sampled frame at evaluation time.
    return _circle_trial(lowering, _ref(trace), mover, trace_at, (center, radius), turns=1)


def _saved_glider(source, op, rec):
    info = source.infos.get(rec.name, {})
    if op['op'] in ('point.on_path', 'point.on_ggb_locus') and info.get('command') == 'Point' and len(info.get('inputs', ())) == 1:
        return source.ctx.free_points.get(rec.name)
    return None


def _check_gliders(source, locus_id, records, f, circle, *, trial=False):
    """Keep the projected parameter and allow only the proved local circular cap."""
    from .ggb_locus import _inside_circular_cap

    for op in source.children(locus_id):
        if op['op'] == 'point.on_ggb_locus' and not trial:
            eid = op['outputs'][0]['elementId']
            rec = source.by_id.get(eid)
            if rec is not None and eid in source.reprojected and rec.name in records:
                checked = records[rec.name]
                actual = (checked.native_value or {}).get('value')
                if actual and math.dist(actual, source.reprojected[eid]) <= source.tol:
                    checked.value_check = 'passed'
                    source.tr.warnings.append({
                        'code': 'locus_parameter_reprojected', 'name': rec.name,
                        'detail': 'The saved point on the true circle was projected onto the sampled trace.',
                    })
            continue
        if op['op'] not in ('point.on_path', 'point.on_locus'):
            _need(not trial)
            continue
        eid, = (out['elementId'] for out in op['outputs'])
        rec = source.by_id.get(eid)
        if rec is None or rec.type != 'point' or rec.name not in records:
            _need(not trial)
            continue
        checked = records[rec.name]
        if trial:
            _need(compare(rec.native_value, checked.native_value, source.tr.scale)[0] == 'passed')
        xy = _saved_glider(source, op, rec)
        if xy is not None:
            t = source.doc['inputs'][eid]['value']
            if (checked.value_check == 'failed' and checked.native_value is not None
                    and _inside_circular_cap(xy, t, f, circle)):
                checked.value_check = 'passed'
            if not trial and checked.value_check == 'failed' and checked.native_value is not None and checked.detail is None:
                checked.detail = ('Сохранённая точка вне допуска выбранной хорды. '
                                  'Параметр найден проекцией, исходные координаты сохранены в отчёте.')


def _zero_radius_diagnostics(source, records, states, proved_paths):
    # Preserve diagnostics for unverified or mixed paths, where the
    # conventional circumcircle and its dependants remain undefined.
    projected = {}
    for locus_id in sorted(proved_paths):
        for op in source.children(locus_id):
            if op['op'] in ('point.on_path', 'point.on_ggb_locus') and op['args'].get('path') == _ref(locus_id):
                eid, = (out['elementId'] for out in op['outputs'])
                rec = source.by_id.get(eid)
                xy = _saved_glider(source, op, rec) if rec is not None else None
                if xy is not None:
                    projected[eid] = xy

    diagnostics = {}
    seen = set()
    for point in projected:
        for op in source.children(point):
            if op['op'] != 'circle.three_points' or op['id'] in seen:
                continue
            seen.add(op['id'])
            points = [projected.get(a.get('elementId')) for a in op['args'].values()]
            if points[0] is None or any(p != points[0] for p in points):
                continue
            eid = next((out['elementId'] for out in op['outputs'] if out['slot'] == 'circle'), None)
            rec = source.by_id.get(eid)
            checked = records.get(rec.name, rec) if rec is not None else None
            expected = checked.expected if checked is not None else None
            if (not expected or expected.get('kind') != 'circle' or not expected.get('value')
                    or expected['value']['radius'] != 0 or states[eid]['state'] == 'defined'):
                continue
            diagnostics[eid] = 'Три сохранённые точки совпадают. Окружность нулевого радиуса не определена в native.'
            for dep in source.descendants(eid, follow=lambda d: states[d].get('reason') == 'upstream'):
                if dep in source.by_id:
                    diagnostics[dep] = 'Построение зависит от неопределённой окружности нулевого радиуса.'
    return diagnostics


def prove_loci(tr, ctx, infos, norm, constr, midpoint_loci, *, view=None):
    """Lower proved profiles. Other loci keep their previous import status."""
    from .ggb_locus_grid import adopt_grid

    if not ctx.locus_definitions:
        return None
    source = _Source(tr, ctx, infos, norm, constr, midpoint_loci)
    for name, definition in ctx.locus_definitions.items():
        rec = tr.records.get(name)
        if rec is None or rec.value_check != 'not_checked' or definition.sampled is None:
            continue
        try:
            lowering = _Lowering(source, rec)
            trace, mover = source.match(lowering.eid, 'locus.of_point', 'Locus', 'trace', 'mover', check=False)
            path, = source.match(mover, 'point.on_path', 'Point', 'path')
            profile = {'line': _affine, 'circle': _circular}.get(source.by_id[path].type)
            _need(profile is not None)
            if profile is _circular and source.infos.get(source.by_id[trace].name, {}).get('command') == 'Midpoint':
                profile = _diameter_chain
            value = profile(source, lowering, trace, mover, path, definition.sampled)
        except _Unproved:
            continue
        lowering.apply(value)
        adopt_grid(source, lowering, value, view)
    return source if source.witnesses or midpoint_loci else None
