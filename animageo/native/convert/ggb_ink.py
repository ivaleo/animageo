"""Extract report-only GGB pen paths in saved world coordinates."""
from __future__ import annotations

import math

from .ggb import _float
from .keys import element_id

_MAX_POINTS = 20_000
_MAX_PARTS = 2_000
_FILE_MAX_POINTS = 200_000
_FILE_MAX_PARTS = 2_000
_NAN = object()


class PenStrokeRefused(ValueError):
    """A saved pen stroke could not be carried, but the file can be imported."""

    def __init__(self, reason, detail):
        super().__init__(detail)
        self.reason = reason


class InkBudget:
    """One budget for all pen paths in an import, including discarded work."""

    def __init__(self):
        self.points = _FILE_MAX_POINTS
        self.parts = _FILE_MAX_PARTS

    def take_point(self, *, new_part):
        if self.points == 0:
            raise PenStrokeRefused('ink_budget_exceeded', 'Исчерпан лимит файла на точки пера (points).')
        if new_part:
            if self.parts == 0:
                raise PenStrokeRefused('ink_budget_exceeded', 'Исчерпан лимит файла на части штрихов (parts).')
            self.parts -= 1
        self.points -= 1


def _flatten(start, control1, control2, end, tolerance, append, depth=0):
    """Approximate a cubic, bounding flatness against its straight chord."""
    first = tuple(a * (2/3) + b / 3 for a, b in zip(start, end))
    second = tuple(a / 3 + b * (2/3) for a, b in zip(start, end))
    if max(math.dist(control1, first), math.dist(control2, second)) <= tolerance:
        append(end)
        return
    if depth == 12:
        raise ValueError('stroke curve exceeds the subdivision limit')

    def mid(a, b):
        return tuple(x / 2 + y / 2 for x, y in zip(a, b))

    a, b, c = mid(start, control1), mid(control1, control2), mid(control2, end)
    d, e = mid(a, b), mid(b, c)
    m = mid(d, e)
    _flatten(start, a, d, m, tolerance, append, depth + 1)
    _flatten(m, e, c, end, tolerance, append, depth + 1)


def _paths(raw, bezier, tolerance, budget):
    if len(raw) > 1_000_000:
        raise ValueError('stroke source is too long')
    if not raw.strip():
        return []
    fields = raw.split(',')
    stride = 3 if bezier else 2
    if len(fields) % stride or len(fields) > _MAX_POINTS * stride:
        raise ValueError('invalid stroke coordinate count')
    paths, current, controls = [], [], []
    count = 0

    def append(point):
        nonlocal count
        if count == _MAX_POINTS:
            raise ValueError('stroke exceeds the point limit')
        budget.take_point(new_part=not current)
        count += 1
        current.append(point)

    def cut():
        nonlocal current
        if controls:
            raise ValueError('unpaired stroke controls')
        if current:
            paths.append(current)
            if len(paths) > _MAX_PARTS:
                raise ValueError('stroke exceeds the subpath limit')
            current = []

    for i in range(0, len(fields), stride):
        x, y = [(_NAN if s.strip() == 'NaN' else _float(s)) for s in fields[i:i + 2]]
        code = _float(fields[i + 2]) if bezier else 0
        if x is _NAN and y is _NAN and code == 0:
            cut()
        elif x is None or y is None or x is _NAN or y is _NAN or code not in (0, 1, 3, 4):
            raise ValueError('invalid stroke coordinate or segment code')
        elif code == 1:                       # move to
            cut()
            append((x, y))
        elif code == 4 and current and len(controls) < 2:
            controls.append((x, y))
        elif code == 3 and len(controls) == 2:
            _flatten(current[-1], *controls, (x, y), tolerance, append)
            controls.clear()
        elif code == 0 and not controls:       # line to, or a legacy sample
            append((x, y))
        else:
            raise ValueError('invalid stroke segment sequence')
    cut()
    return paths


def read_ink(entry, scan, namespace, index, budget):
    """Preserve valid report payloads and say which ones have no visible mark."""
    info = entry['info']
    if info['type'] != 'penstroke':
        return []
    label = info['label']
    if 'stroke' not in info:
        detail = 'В файле нет сохранённых координат штриха.'
        entry.update(status='untranslated', reason='unsupported_signature', detail=detail)
        scan['dropped'].setdefault('ink', []).append(label)
        return [{'code': 'ink_geometry_missing', 'ggb_name': label, 'detail': detail}]
    try:
        ink = pen_stroke(info, scan['view'], namespace, index, budget)
    except PenStrokeRefused as exc:
        entry.update(status='untranslated', reason=exc.reason, detail=str(exc))
        scan['dropped'].setdefault('ink', []).append(label)
        return []
    if ink is None:
        return []
    entry['ink'] = ink
    warnings = []
    if not ink['parts']:
        warnings.append({'code': 'ink_empty', 'ggb_name': label,
                         'detail': 'В сохранённом штрихе нет точек для отрисовки.'})
    if info.get('show_object') is False:
        warnings.append({'code': 'ink_hidden', 'ggb_name': label,
                         'detail': 'Штрих скрыт в исходном положении. Его координаты доступны только в отчёте.'})
    return warnings


def pen_stroke(info, view, namespace, index, budget):
    """Return a pen payload or report a budget or invalid-style refusal."""
    if 'stroke' not in info:
        return None
    scale = view.find('coordSystem') if view is not None else None
    if scale is None:
        return None
    sx = _float(scale.get('scale'))
    sy = _float(scale.get('yscale', scale.get('scale')))
    line = info.get('line_style') or {}
    rgb = (info.get('color') or {}).get('rgb')
    thickness = line.get('thickness')
    if 'type' in line and line['type'] is None:
        raise PenStrokeRefused('ink_style_invalid', 'Некорректный целочисленный тип пера (lineStyle type).')
    opacity = line.get('opacity', 255)
    if opacity is None or not 0 <= opacity <= 255:
        raise PenStrokeRefused('ink_style_invalid', 'Некорректная непрозрачность пера (lineStyle opacity).')
    if sx is None or sy is None or min(sx, sy) <= 0 or thickness is None or thickness <= 0:
        return None
    if rgb is None or not all(0 <= c <= 255 for c in rgb) or line.get('type') != 0:
        return None                       # cannot reproduce a dashed stroke with this payload
    px = thickness / 2
    width = px / sx
    if not math.isfinite(width) or not width:
        return None
    kind, raw = info['stroke']
    try:
        paths = _paths(raw, kind == 'strokeBezierCoords', 0.25 / max(sx, sy), budget)
    except PenStrokeRefused:
        raise
    except ValueError:
        return None
    layer = info.get('layer', 0)
    return {
        'kind': 'pen', 'color': {'hex': '#%02x%02x%02x' % tuple(rgb)},
        'widthWorld': width, 'widthGgbPx': px, 'viewScale': {'x': sx, 'y': sy}, 'opacity': opacity / 255,
        'layer': layer, 'zOrder': layer * 10_000 + index, 'renderLayer': 'over', 'renderMode': 'annotation',
        'parts': [{'id': element_id(namespace, f'ggb:{info["label"]}#ink/{k}'),
                   'points': [[x, y, t] for t, (x, y) in enumerate(path)]} for k, path in enumerate(paths)],
    }
