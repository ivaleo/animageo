"""GeoGebra color-table matching with no renderer dependency."""
from dataclasses import dataclass
import re


_JSON_HEX = re.compile(r'(?:#|0x)([0-9a-f]{3,8})', re.IGNORECASE)
_NAMED_COLORS = {'white': '#ffffff', 'black': '#000000', 'red': '#fc6255',
                 'green': '#83c167', 'blue': '#58c4dd'}


class _JsonColor:
    """Decode JSON color values without instantiating renderer colors."""

    def __init__(self, value, alpha=1.0):
        if value is None:
            value = '#000000'
        if type(value) is int:
            value = f'#{value & 0xffffff:06x}'
        if isinstance(value, str):
            value = _NAMED_COLORS.get(value.lower(), value)
            match = _JSON_HEX.search(value)
            if match is None:
                raise ValueError(f'not a JSON color: {value!r}')
            digits = match[1]
            if len(digits) in (3, 4):
                digits = ''.join(c * 2 for c in digits)
            if len(digits) not in (6, 8):
                raise ValueError(f'not a hex color: {value!r}')
            channels = tuple(int(digits[i:i + 2], 16) / 255 for i in range(0, len(digits), 2))
        elif isinstance(value, (list, tuple)) and len(value) in (3, 4):
            divisor = 1 if all(isinstance(v, float) for v in value) else 255
            channels = tuple(float(v) / divisor for v in value)
        else:
            raise ValueError(f'not a JSON color: {value!r}')
        self._rgba = channels if len(channels) == 4 else (*channels, float(alpha))

    def to_rgb(self):
        return self._rgba[:3]

    def to_rgba(self):
        return self._rgba


class _FallbackColor:
    _NAMED = {
        'white': (1.0, 1.0, 1.0),
        'black': (0.0, 0.0, 0.0),
        'red': (1.0, 0.0, 0.0),
        'green': (0.0, 1.0, 0.0),
        'blue': (0.0, 0.0, 1.0),
    }

    def __init__(self, color, opacity=None):
        self.color = color
        self.opacity = opacity

    def _rgb(self):
        color = self.color
        if isinstance(color, str):
            color = color.strip()
            if color.startswith('#') and len(color) in (4, 7):
                if len(color) == 4:
                    vals = [int(ch * 2, 16) for ch in color[1:]]
                else:
                    vals = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
                return tuple(v / 255 for v in vals)
            lowered = color.lower()
            if lowered in self._NAMED:
                return self._NAMED[lowered]
            raise ValueError(f"unsupported fallback color: {color!r}")
        vals = list(color)
        if len(vals) < 3:
            raise ValueError("color sequence must have at least 3 channels")
        return tuple(float(v) for v in vals[:3])

    def to_rgb(self):
        return self._rgb()

    def to_rgba(self):
        rgb = self._rgb()
        alpha = 1.0 if self.opacity is None else float(self.opacity)
        return (*rgb, alpha)


def _rgba_with(arr, color_factory):
    """Convert a color specification to RGBA array. Accepts hex string, [r,g,b], [r,g,b,a]."""
    if isinstance(arr, str): arr = arr.split(' ')

    try:
        if len(arr) == 1:
            return color_factory(arr[0]).to_rgb()
        elif len(arr) == 2:
            if arr[1] is None: return color_factory(arr[0]).to_rgb()
            else: return color_factory(arr[0], arr[1]).to_rgba()
        elif len(arr) == 3:
            return color_factory(arr).to_rgb()
        elif len(arr) == 4:
            return color_factory(arr).to_rgba()
    except Exception:
        return None
    return None


def json_rgba(arr):
    return _rgba_with(arr, _JsonColor)


def _close(first, second, eps):
    return len(first) == len(second) and all(abs(a - b) <= eps for a, b in zip(first, second))


@dataclass(frozen=True)
class ImportColorTarget:
    """Normalized target for an ``import.colors`` mapping."""

    color: str
    opacity: float | None = None


def _split_color_opacity(value):
    """Return ``(color, opacity, has_opacity)`` for import color specs."""
    if isinstance(value, str):
        parts = value.split()
        if len(parts) >= 2:
            try:
                return parts[0], float(parts[1]), True
            except (TypeError, ValueError):
                return parts[0], None, False
        return value, None, False

    if isinstance(value, (list, tuple)):
        if len(value) == 2 and isinstance(value[0], str):
            if value[1] is None:
                return value[0], None, False
            try:
                return value[0], float(value[1]), True
            except (TypeError, ValueError):
                return value[0], None, False
        if len(value) == 4:
            try:
                return list(value[:3]), float(value[3]), True
            except (TypeError, ValueError):
                return list(value[:3]), None, False

    return value, None, False


def _rgb_to_hex(rgb):
    vals = []
    for channel in rgb[:3]:
        value = float(channel)
        if value <= 1:
            value *= 255
        vals.append(max(0, min(255, int(round(value)))))
    return '#{:02x}{:02x}{:02x}'.format(*vals)


def _color_to_hex(value, decode):
    if isinstance(value, str):
        color = value.strip()
        if color.startswith('#'):
            digits = color[1:]
            if len(digits) == 3:
                return '#' + ''.join(ch * 2 for ch in digits).lower()
            if len(digits) == 6:
                return '#' + digits.lower()

    rgb_value = decode(value)
    if rgb_value is None or len(rgb_value) < 3:
        return None
    return _rgb_to_hex(rgb_value[:3])


def _normalize_import_color_target(value, decode):
    color, opacity, has_opacity = _split_color_opacity(value)
    color_hex = _color_to_hex(color, decode)
    if color_hex is None:
        return None
    return ImportColorTarget(color=color_hex, opacity=opacity if has_opacity else None)


def _import_color_matches(source_rgba, key, eps, decode):
    key_rgba = decode(key)
    if key_rgba is None:
        return False
    _, _, key_has_opacity = _split_color_opacity(key)
    if key_has_opacity:
        return _close(source_rgba, key_rgba, eps)
    return len(source_rgba) >= 3 and len(key_rgba) >= 3 and _close(source_rgba[:3], key_rgba[:3], eps)


def _lookup_import_color(color_dict, col, eps=0.01, *, decode=json_rgba):
    """Return both the selected table key and its normalized target."""
    col = decode(col)
    if col is not None:
        keys = sorted(color_dict, key=lambda key: 0 if _split_color_opacity(key)[2] else 1)
        for key in keys:
            if _import_color_matches(col, key, eps, decode):
                return key, _normalize_import_color_target(color_dict[key], decode)
    return None, None


