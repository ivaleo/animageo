"""Similarity fixtures for local conic frames and the additive type gate."""
from .curves_fixtures import N, P, X, Y, _Doc, _arg, _fixture, _ref, n, o, r, sq


def _image(d, name, op, source, type_='conic', **args):
    return d.op('op_' + name, 'transform.' + op, {'obj': _ref(source), **{k: _arg(v) for k, v in args.items()}},
                [('image', name, type_)])


def _translation():
    d = _Doc('conic_translate_frame', registry_version='1.15')
    x, y = o('-', X, n(1)), o('+', Y, n(2))
    u = o('+', o('*', n(3), x), o('*', n(4), y))
    w = o('+', o('*', n(-4), x), o('*', n(3), y))
    d.equation('q', o('-', o('+', sq(u), o('*', n(4), sq(w))), n(400)))
    d.free('A', 2, 1).free('B', 5, -3)._two('vector.by_points', 'v', 'A', 'B', 'vector')
    _image(d, 'image', 'translate', 'q', vector='v').center('center', 'image').on_path('glider', 'image', 0)
    d.free('L', -6, -6).free('R', 10, -6).line('l', 'L', 'R').line_conic('meet', 'l', 'image')
    return d, [{'name': 'saved'}, {'name': 'zero', 'inputs': {'B': P(2, 1)}},
               {'name': 'moved', 'inputs': {'B': P(-4, 6)}}, {'name': 'restored'}]


def _kinds():
    d = _Doc('conic_similarity_kinds', registry_version='1.15')
    d.free('C', 2, 1).free('O', 0, 0).free('U', 1, 1).line('l', 'O', 'U')
    x, y = o('-', X, n(1)), o('+', Y, n(2))
    d.equation('h', o('-', o('-', o('*', n(4), sq(x)), o('*', n(9), sq(y))), n(36)))
    _image(d, 'rotated', 'rotate', 'h', angle=1.5707963267948966, center='C')
    _image(d, 'unrotated', 'rotate', 'rotated', angle=-1.5707963267948966, center='C')
    _image(d, 'center_mirror', 'reflect_point', 'h', point='C')
    _image(d, 'line_mirror', 'reflect_line', 'h', line='l')
    _image(d, 'twice', 'reflect_line', 'line_mirror', line='l')
    d.free('F', 1, 3).free('A', 0, 1).free('B', 2, 1).line('directrix', 'A', 'B')
    d.parabola('p', 'F', 'directrix')
    _image(d, 'positive', 'dilate', 'p', factor=2, center='C').foci('pos_focus', 'positive')
    _image(d, 'negative', 'dilate', 'p', factor=-2, center='C').foci('neg_focus', 'negative')
    _image(d, 'undilated', 'dilate', 'negative', factor=-0.5, center='C')
    d.circle('c', 'O', 'C').conic('as_conic', 'conic.from_circle', circle='c')
    _image(d, 'rotated_circle', 'rotate', 'c', 'circle', angle=1.5707963267948966, center='C')
    _image(d, 'rotated_round_conic', 'rotate', 'as_conic', angle=1.5707963267948966, center='C')
    return d, [{'name': 'saved'}, {'name': 'move_center', 'inputs': {'C': P(-1, 3)}}]


def _recovery():
    d = _Doc('conic_similarity_recovery', registry_version='1.15')
    d.free('F', 1, 3).free('A', 0, 1).free('B', 2, 1).segment('s', 'A', 'B')
    d.parabola('q', 'F', 's').free('C', 2, 1).number('k', -2).number('shift', 0)
    d.op('op_v', 'vector.expression', {'expr': {'kind': 'expr', 'ast': {'pair': [r(0), o('neg', r(0))]}},
                                       'refs': {'kind': 'list', 'items': [_ref('shift')]}},
         [('vector', 'v', 'vector')])
    d.equation('small', o('-', o('+', sq(X), o('*', n(4), sq(Y))), n(1 / 64)))
    _image(d, 'mirror', 'reflect_line', 'q', line='s')
    _image(d, 'mirror_small', 'reflect_line', 'small', line='s')
    _image(d, 'image', 'dilate', 'q', factor='k', center='C').foci('focus', 'image')
    _image(d, 'far', 'translate', 'small', vector='v')
    return d, [{'name': 'saved'}, {'name': 'zero_factor', 'inputs': {'k': N(0)}},
               {'name': 'zero_length', 'inputs': {'B': P(0, 1)}},
               {'name': 'upstream', 'inputs': {'F': P(1, 1)}},
               {'name': 'far', 'inputs': {'shift': N(1e16)}},
               {'name': 'overflow', 'inputs': {'k': N(1e308)}}, {'name': 'restored'}]


def _registry_gate():
    d = _Doc('registry_gate')
    d.free('O', 0, 0).free('A', 2, 0).free('B', 0, 1).circle('c', 'O', 'A')
    d.op('op_p', 'polygon.by_points', {'vertices': {'kind': 'list', 'items': list(map(_ref, ('O', 'A', 'B')))}},
         [('polygon', 'p', 'polygon')])
    _image(d, 'circle_image', 'reflect_point', 'c', 'circle', point='B')
    _image(d, 'polygon_image', 'reflect_point', 'p', 'polygon', point='B')
    return d, [{'name': 'saved'}]


def build_fixtures():
    out = {}
    for build in (_translation, _kinds, _recovery, _registry_gate):
        d, cases = build()
        out[d.doc['documentId'] + '.json'] = _fixture(d.doc, cases)
    return out
