"""Recognize a factored distance-product equation and its saved gliders.

Only the two products of squared distances are admitted. A saved position
can identify one sheet and phase, never an arbitrary implicit equation.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from types import SimpleNamespace

from ..kernel.ggb_product import Profile, profile
from ..kernel.numeric import scene_scale, tolerances
from .ggb_expr import MAX_CHARS, _Reader, _tokens
from .keys import operation_id
from .values import TOL_IMPORT

_RECOVERABLE = ('parse_error', 'unsupported_signature', 'no_registry_op')


@dataclass(frozen=True)
class Product:
    anchors: tuple
    shape: Profile


@dataclass(frozen=True)
class Glider:
    path: str
    component: int
    phase: float


class _Coordinates(_Reader):
    """Allow free x and y alongside the coordinate functions x(P), y(P)."""

    def name(self, name):
        if name in ('x', 'y') and not self.is_op('(', '['):
            return {'var': name}
        return super().name(name)


def _binary(node, symbol):
    if node.get('op') != symbol:
        raise ValueError
    return node['args']


def _square(node):
    diff, exponent = _binary(node, '^')
    if exponent != {'num': 2.}:
        raise ValueError
    var, coord = _binary(diff, '-')
    if 'var' not in var:
        var, coord = coord, var
    axis = var.get('var')
    if axis not in ('x', 'y') or coord.get('fn') != axis or 'ref' not in coord['args'][0]:
        raise ValueError
    return axis, coord['args'][0]['ref']


def _distance(node, labels):
    (x, a), (y, b) = (_square(child) for child in _binary(node, '+'))
    if x == y or a != b:
        raise ValueError
    return labels[a]


def _pair(text, kinds):
    tokens = _tokens(text)
    if len(tokens) > 256 or any(k == 'sup' and v != 2 for k, v in tokens):
        raise ValueError
    reader = _Coordinates(tokens, kinds, typed=True)
    factors = _binary(reader.read(), '*')
    return tuple(_distance(node, reader.labels) for node in factors)


def anchors_of(text, label, kinds):
    """Accept either sign of a squared difference and either order of axes."""
    if len(text) > MAX_CHARS or 'x' in kinds or 'y' in kinds:
        return None
    prefix, separator, rhs = text.partition(':=')
    if separator:
        if prefix.strip() != label:
            return None
        text = rhs
    try:
        left, right = text.split('=')
        a, c = _pair(left, kinds)
        b, d = _pair(right, kinds)
    except ValueError:
        return None
    anchors = (a, b, c, d)
    if len(set(anchors)) != 4 or any(kinds.get(n) != 'point' for n in anchors):
        return None
    return anchors


def _glider(product, path, xy):
    if not xy or not all(map(math.isfinite, xy)):
        return None
    point = complex(*xy)
    pick = product.shape.bind(point)
    if pick is None:
        return None
    p = product.shape.point(*pick)
    if p is None or not math.dist(xy, (p.real, p.imag)) <= TOL_IMPORT*product.shape.scale:
        return None
    return Glider(path, *pick)


def read_products(infos, norm, ctx):
    """Recover only complete, verified XML declarations on the source graph."""
    if not any(i['type'] == 'implicitpoly' for i in infos):
        return
    kinds = {i['label']: i['type'] for i in infos}

    def recoverable(info, name):
        forced = ctx.forced.get(name)
        return not info.get('invalid_inputs') and (not forced or forced[0] in _RECOVERABLE)

    def command(name, op, inputs, signature):
        ctx.forced.pop(name, None)
        ctx.xml_only.add(name)
        ctx.source_commands.append(SimpleNamespace(name=op, inputs=list(inputs), outputs=[name],
                                                   source_signature=signature))

    for info in infos:
        if info['type'] != 'implicitpoly' or info.get('command') != 'Expression':
            continue
        label = info['label']
        name = norm[label]
        inputs = info.get('inputs', ())
        if not recoverable(info, name) or len(inputs) != 1:
            continue
        anchors = anchors_of(inputs[0], label, kinds)
        if not anchors:
            continue
        names = tuple(norm[n] for n in anchors)
        quad = [ctx.free_points.get(n) for n in names]
        if any(not p for p in quad):
            continue
        shape = profile(quad, tolerances(scene_scale(ctx.bounds, quad)).decide_length)
        if shape is None:
            continue
        ctx.products[name] = Product(names, shape)
        command(name, 'Expression', names, 'distance_product_pppp')

    for info in infos:
        inputs = info.get('inputs', ())
        if (info['type'] != 'point' or info.get('command') != 'Point' or not inputs
                or norm.get(inputs[0]) not in ctx.products):
            continue
        name = norm[info['label']]
        if not recoverable(info, name):
            continue
        path = norm[inputs[0]]
        plan = _glider(ctx.products[path], path, ctx.free_points.get(name)) if len(inputs) == 1 else None
        if plan is None:
            ctx.forced[name] = ('unsupported_signature', 'A point on this curve needs a verified saved position.')
            continue
        ctx.product_points[name] = plan
        command(name, 'Point', [path], 'point_distance_product')


def build_product(builder, rec):
    from .construction import _Untranslated, _num, _ref

    def resolve(name, kind):
        eid = builder.element_of.get(name)
        if eid is None:
            raise _Untranslated('depends_on_unsupported', deps=[name])
        if builder.doc['elements'][eid]['type'] != kind:
            raise _Untranslated('unsupported_signature', f'a distance-product curve requires a {kind}')
        return _ref(eid)

    plan = builder.ctx.product_points.get(rec.name)
    if plan is None:
        anchors = builder.ctx.products[rec.name].anchors
        op, slot = 'locus.distance_product_ggb', 'locus'
        args = {s: resolve(n, 'point') for s, n in zip('abcd', anchors)}
    else:
        op, slot = 'point.on_ggb_product', 'point'
        args = {'path': resolve(plan.path, 'locus'), 'component': _num(plan.component)}
    oid = rec.op_id = operation_id(builder.ns, rec.key)
    eid = builder.add_element(rec.name, rec, oid, slot, slot)
    builder.doc['operations'][oid] = {'id': oid, 'op': op, 'args': args,
                                      'outputs': [{'slot': slot, 'elementId': eid}]}
    if plan is not None:
        builder.doc['inputs'][eid] = {'kind': 'pathParameter', 'value': plan.phase}
        builder.warnings.append({
            'code': 'implicit_curve_parameter_changed', 'name': rec.name,
            'detail': 'The point uses its saved phase on the curve. Motion can differ from the '
                      'view-dependent polyline in GeoGebra. Review the animation.',
        })


def verify_product(plan, rec, value, operations, ctx, element_of, scale):
    """Verify the named factors, current anchors and drawn points against the XML."""
    from .construction import _ref

    op = operations[rec.op_id]
    args = {slot: _ref(element_of(n)) for slot, n in zip('abcd', plan.anchors)}
    if op['op'] != 'locus.distance_product_ggb' or op['args'] != args or value is None:
        return 'failed'
    quad = value.get('product', ())
    if len(quad) != 4 or any(not math.dist(ctx.free_points[n], p) <= TOL_IMPORT*scale
                             for n, p in zip(plan.anchors, quad)):
        return 'failed'
    if any(not plan.shape.residual(complex(*p)) <= TOL_IMPORT*scale
           for p in value['points'] if p is not None):
        return 'failed'
    return 'passed'
