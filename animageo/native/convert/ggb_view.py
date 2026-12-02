"""Project the first 2D GeoGebra view onto the native view model.

Use the classic coordinate background as the reference, not the applet's
grid algorithm. View diagnostics deliberately have no construction name.
"""
from __future__ import annotations

import math

from ..view import MAX_LINES
from .ggb import _float

_GRID_TYPES = {'-1': 'no grid', '1': 'isometric', '2': 'polar',
               '3': 'Cartesian with minor lines', '4': 'dotted'}
_VIEW_TAGS = {'euclidianView', 'euclideanView', 'euclidianView2', 'euclideanView2'}


def _source_number_flags(size, coords, grid_steps, tick_steps):
    """Classic number gates at the saved scale and standard camera aspect."""
    from ..labels.layout import frame_bounds

    w, h = (_float(size.get(key)) for key in ('width', 'height'))
    x, y, scale = (_float(coords.get(key)) for key in ('xZero', 'yZero', 'scale'))
    if None in (w, h, x, y, scale) or min(w, h, scale) <= 0:
        return None
    left, bottom, right, top = frame_bounds({
        'ptWidth': w, 'ptHeight': h, 'ptUnit': scale, 'ptXZero': x, 'ptYZero': y,
    })
    flags = []
    for (lo, hi, drawn), grid, tick in zip(
        ((left, right, bottom <= 0 <= top), (bottom, top, left <= 0 <= right)), grid_steps, tick_steps,
    ):
        start, end = lo / tick, hi / tick
        if not (math.isfinite(start) and math.isfinite(end)):
            return None
        if drawn:
            count = math.floor(end) - math.ceil(start) + 1
            # Classic counts the zero tick too. If its 1000-line cap applies,
            # the thinned count still exceeds the 40-division number limit.
            flags.append(count <= 40 and scale * grid >= 24)
    return flags


def project_view(root, view, bounds):
    """Return optional view defaults and report warnings (no graph changes)."""
    fields, warnings = {}, []

    def warn(kind, detail):
        warnings.append({'code': f'view_{kind}_unsupported', 'detail': detail})

    if any(n.tag in ('euclidianView3D', 'euclideanView3D') for n in root):
        warn('window', 'The 3D view is not imported.')
    number = view.find('viewNumber') if view is not None else None
    second = number is not None and number.get('viewNo') == '2'
    if second or any(n is not view and n.tag in _VIEW_TAGS for n in root):
        warn('window', 'An additional 2D view is not imported.')
    if view is None or second:
        return fields, warnings

    tags = {node.tag: node.attrib for node in view}
    axes = {node.get('id'): node.attrib for node in view.findall('axis')}
    x, y = axes.get('0', {}), axes.get('1', {})
    settings = tags.get('evSettings', {})
    styles = tags.get('lineStyle', {})
    coords = tags.get('coordSystem', {})
    grid = tags.get('grid', {})
    extent = max(1, *(abs(v) for v in bounds))

    def flag(data, key, fallback=False):
        raw = data.get(key)
        return fallback if raw is None else raw.lower() == 'true'

    def step(data, key, fallback, kind):
        if key not in data:
            return fallback
        pitch = _float(data[key])
        # Native needs finite index arithmetic in the saved frame.
        if pitch is None or pitch <= 0 or not math.isfinite(extent / pitch):
            warn(kind, f'Invalid {key}; using the fallback step.')
            return fallback
        return pitch

    def density(pitch, kind):
        xmin, ymin, xmax, ymax = bounds
        if any(hi / pitch - lo / pitch > MAX_LINES - 1
               for lo, hi in ((xmin, xmax), (ymin, ymax))):
            warn(kind, 'The saved view may exceed the native line limit; dense lines are thinned.')

    sx, sy = _float(coords.get('scale')), _float(coords.get('yscale'))
    if sx and sy and not math.isclose(sx, sy, rel_tol=1e-12):
        warn('bounds', 'Unequal coordinate scales: native keeps the saved bounds; classic uses the x scale.')

    show_axes, show_grid = flag(settings, 'axes'), flag(settings, 'grid')
    show_x, show_y = (flag(axis, 'show', show_axes) for axis in (x, y))
    if (show_axes and show_x != show_y) or (not show_axes and show_grid and (show_x or show_y)):
        warn('axes', 'Independent axis visibility is not representable; axes are hidden and zero grid lines may differ.')
    axes_on = show_axes and show_x and show_y
    gx = gy = 1.0
    if show_grid or (show_axes and (show_x or show_y)):
        kind = 'grid' if show_grid else 'axes'
        gx = step(grid, 'distX', 1.0, kind)
        gy = step(grid, 'distY', 1.0, kind)

    fields['axes'] = {'show': axes_on}
    if axes_on:
        tx = step(x, 'tickDistance', gx, 'axes')
        ty = step(y, 'tickDistance', gy, 'axes')
        if tx != ty:
            warn('axes', 'Axes have different steps; the x-axis step is used on both axes.')
        nx, ny = (flag(axis, 'showNumbers', True) for axis in (x, y))
        numbers = nx and ny
        if nx != ny:
            warn('axes', 'Per-axis numbers are not representable; numbers are hidden on both axes.')
        if numbers:
            flags = _source_number_flags(tags.get('size', {}), coords, (gx, gy), (tx, ty))
            if flags is None:
                warn('axes', 'The source frame or scale is unavailable; the classic number thresholds are not sampled.')
            else:
                numbers = bool(flags) and all(flags)
                if len(flags) == 2 and flags[0] != flags[1]:
                    warn('axes', 'Per-axis number thresholds differ; numbers are hidden on both axes.')
                warn('axes', 'Classic number visibility is sampled in the source frame and does not track scale or crop.')
        # Classic numbers do not include titles, despite reading them from XML.
        fields['axes'].update(step=tx, numbers=numbers, labels={'x': '', 'y': ''})
        density(tx, 'axes')
    if show_axes and (show_x or show_y):
        if any(axis.get('label') or axis.get('unitLabel') for axis in (x, y)):
            warn('axes', 'Source axis titles and unit labels are not drawn by classic and are omitted.')
        if any(flag(axis, 'positiveAxis') or _float(axis.get('axisCross')) not in (None, 0)
               or flag(axis, 'logAxis') for axis in (x, y)):
            warn('axes', 'Crossing offsets, log axes and positive-only axes are not imported.')
        if any(axis.get('tickStyle', '1') != '1' for axis in (x, y)):
            warn('axes', 'Source tick styles are not imported; native draws its standard ticks.')
        if 'axesColor' in tags or 'axes' in styles:
            warn('axes', 'Source axesColor and lineStyle (including arrows) are not imported; native uses the style.')

    fields['grid'] = {'kind': 'none'}
    if show_grid:
        fields['grid'] = {'kind': 'major', 'step': gx}
        grid_type = settings.get('gridType', '0')
        if grid_type != '0':
            name = _GRID_TYPES.get(grid_type, 'unknown')
            warn('grid', f'The source grid is {name}; classic draws only major Cartesian lines.')
        if gx != gy:
            warn('grid', 'Grid directions have different steps; the x step is used on both directions.')
        if 'distTheta' in grid:
            warn('grid', 'Angular grid spacing is not used by the classic Cartesian grid.')
        if 'gridColor' in tags or flag(settings, 'gridIsBold') or styles.get('grid', '0') != '0':
            warn('grid', 'Source gridColor, gridIsBold and lineStyle are not imported; native uses the style.')
        density(gx, 'grid')

    if 'bgColor' in tags:
        raw = tags['bgColor']
        try:
            rgb = [int(raw[k]) for k in ('r', 'g', 'b')]
            if not all(0 <= v <= 255 for v in rgb):
                raise ValueError
        except (KeyError, ValueError):
            warn('background', 'Invalid RGB source background; using the style or white.')
        else:
            fields['sourceBackground'] = '#{:02x}{:02x}{:02x}'.format(*rgb)

    return fields, warnings
