"""Two lower corners of a raster in construction coordinates."""
import math

from ...png import valid_size
from ..values import Undefined
from . import op


@op('image.by_corners')
def by_corners(args, ctx):
    w, h = args['widthPx'], args['heightPx']
    if not valid_size(w, h):
        return {'image': Undefined('invalid_parameter')}
    a, b = args['a'].value, args['b'].value
    start, end = [a['x'], a['y']], [b['x'], b['y']]
    length = math.dist(start, end)
    ctx.decide('zero_length', length, ctx.tol.decide_length)
    if length <= ctx.tol.decide_length:
        return {'image': Undefined('zero_length')}
    return {'image': {'a': start, 'b': end, 'widthPx': int(w), 'heightPx': int(h)}}
