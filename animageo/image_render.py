"""Draw a verified document image on a static surface or a camera frame."""
from io import BytesIO
import math
import sys

import cairo
import numpy as np


class EmbeddedImage:
    """One lazily decoded, read-only pixel buffer per image in a scene."""

    def __init__(self, png):
        self.png = png
        self._surfaces = {}

    def __deepcopy__(self, memo):
        # A copied mobject can move and fade independently. Its pixels never
        # change, and a native Cairo surface cannot itself be deep-copied.
        return self

    def _buffer(self, camera):
        if camera not in self._surfaces:
            surface = cairo.ImageSurface.create_from_png(BytesIO(self.png.data))
            if camera:
                # Manim's Cairo camera writes an RGBA array and reverses RGB
                # for each path. Apply that swap once to premultiplied pixels.
                surface.flush()
                pixels = np.ndarray((self.png.height, self.png.width, 4), dtype=np.uint8,
                                    buffer=surface.get_data(), strides=(surface.get_stride(), 4, 1))
                r, b = (2, 0) if sys.byteorder == 'little' else (1, 3)
                pixels[:, :, r], pixels[:, :, b] = pixels[:, :, b].copy(), pixels[:, :, r].copy()
                del pixels
                surface.mark_dirty()
            self._surfaces[camera] = surface
        return self._surfaces[camera]

    def draw(self, ctx, vertices, opacity, *, camera=False):
        if len(vertices) != 4 or opacity <= 0:
            return
        a, b, _, d = vertices
        u, v = (b-a)/self.png.width, (a-d)/self.png.height
        matrix = (u[0], u[1], v[0], v[1], d[0], d[1])
        det = u[0]*v[1]-v[0]*u[1]
        if not det or not all(map(math.isfinite, (*matrix, det))):
            return
        ctx.save()
        try:
            # PNG rows run down from d. A and B are the two bottom corners.
            ctx.transform(cairo.Matrix(*matrix))
            ctx.new_path()
            ctx.rectangle(0, 0, self.png.width, self.png.height)
            ctx.clip()
            ctx.set_source_surface(self._buffer(camera), 0, 0)
            ctx.paint_with_alpha(opacity)
        finally:
            ctx.restore()
