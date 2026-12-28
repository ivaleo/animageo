"""Project direct or classic-backed GeoGebra paint into native style keys.

The report's direct appearance keeps exact GeoGebra dash patterns. The
classic-backed facade instead resolves paint through the shared import
layer and the caller's style snapshot. Neither path applies paint to the
document on its own.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import json
import math
from typing import NotRequired, TypedDict
import re

__all__ = ['ggb_style', 'appearance', 'layer_overrides', 'property_warnings',
           'GgbAppearancePatch', 'build_ggb_style_input', 'compile_ggb_appearance_style', 'resolve_ggb_appearance']

_FILLED = ('angle', 'polygon', 'arc', 'conic', 'conicpart', 'sector')
_GGB_PLACEMENT_TYPES = ('point', 'segment', 'line', 'ray', 'vector', 'polygon',
                        'circle', 'conic', 'conicpart', 'arc', 'sector', 'angle')
_GGB_DECORATION_CODES = {'angle': range(8), 'segment': range(7), 'vector': range(4)}


def _label_offset(info, view):
    from .ggb import _float
    offset = info.get('label_offset')
    cs = view.find('coordSystem') if view is not None else None
    if offset is None or None in offset or cs is None:
        return None
    sx = _float(cs.attrib.get('scale'))
    sy = _float(cs.attrib.get('yscale')) if 'yscale' in cs.attrib else sx
    if sx is None or sy is None or sx <= 0 or sy <= 0:
        return None
    result = [offset[0] / sx, -offset[1] / sy]
    return result if all(math.isfinite(v) for v in result) else None


def _hex(rgb) -> str:
    r, g, b = (max(0, min(255, int(v))) for v in rgb)
    return '#{:02x}{:02x}{:02x}'.format(r, g, b)


def ggb_style(info: dict, *, decoration_flipped=False) -> dict:
    """``{key: value}`` of ``appearance.overrides`` for the scanned element ``info``."""
    out: dict = {}
    type_ = info.get('type')
    color = info.get('color')
    if color is not None:
        hx = _hex(color['rgb'])
        out['label_color'] = hx
        alpha = color.get('alpha')
        if type_ in _FILLED and alpha is not None:     # alpha 0 too: no fill, not the default one
            out['fill'] = hx
            out['fill_opacity'] = round(float(alpha), 6)
        if type_ == 'point':
            try:
                from ...style.enums import ggb_point_style_to_elem_style
                patch = ggb_point_style_to_elem_style(int(info.get('point_style', 0)), hx)
            except Exception:        # noqa: BLE001 — no classic style module: the colour only
                patch = {'fill': hx, 'stroke': hx}
            for key, value in patch.items():
                out[key] = value
    line = info.get('line_style')
    if line is not None:
        if color is not None:
            out['stroke'] = _hex(color['rgb'])
        if line.get('opacity') is not None:
            out['stroke_opacity'] = round(max(0., min(255., line['opacity'])) / 255.0, 6)
        width = max(0., float(line.get('thickness') or 0)) / 2.0
        if line.get('thickness') is not None:
            out['stroke_width_px'] = width
        # GeoGebra EuclidianStatic.getStroke(width, type), in screen pixels.
        patterns = {0: [], 10: [4 + width, 4.], 15: [8 + width, 8.],
                    20: [width, 3.], 30: [8 + width, 4., width, 4.]}
        pattern = patterns.get(line.get('type', 0))
        if pattern is not None:
            out['stroke_dash_pattern_px'] = pattern
            # Keep a useful approximation for older consumers of the report.
            out['stroke_dash_ratio'] = pattern[0] / sum(pattern[:2]) if pattern else 0.
            if pattern:
                out['stroke_dash_period_px'] = sum(pattern[:2])
    if type_ == 'point' and info.get('point_size') is not None:
        out['size_px'] = float(info['point_size']) * 2.0
    if type_ in ('segment', 'angle') and info.get('decoration') in _GGB_DECORATION_CODES[type_]:
        # ticks or arcs, ticks across an arc, a head on it, chevrons (as the classic loadGGB)
        from ...style.ggb_resolver import ggb_decoration_style
        out.update(ggb_decoration_style(type_, info['decoration'], decoration_flipped))
    if type_ == 'angle':
        if _nonnegative(info.get('arc_size')):
            from ...style.scaling import ggb_arc_size_px

            out['arc_size_px'] = ggb_arc_size_px(info['arc_size'])
        if info.get('angle_style') is not None:
            out['angle_range'] = 'reflex' if info['angle_style'] == 2 else 'minor'
    return {k: out[k] for k in sorted(out)}


def _ggb_placement(info, view, font_size_px):
    from ..document import _ggb_label_number_in_range
    from .ggb import _float

    cs = view.find('coordSystem') if view is not None else None
    # Classic parse_view uses scale for ptUnit_ggb, even if yscale differs.
    unit = _float(cs.get('scale')) if cs is not None else None
    offset = info.get('label_offset', (0.0, 0.0))
    if not _ggb_label_number_in_range('sourceUnitPxPerWorld', unit) or any(
            not _ggb_label_number_in_range('offsetPx', v) for v in offset):
        return None
    result = {'version': 1, 'offsetPx': [offset[0] + 0.0, -offset[1] + 0.0],
              'sourceUnitPxPerWorld': unit}
    if _ggb_label_number_in_range('sourceFontSizePx', font_size_px):
        result['sourceFontSizePx'] = font_size_px
    if info.get('type') == 'point':
        size = info.get('point_size')
        if _ggb_label_number_in_range('sourcePointSizePx', size):
            result['sourcePointSizePx'] = size
    if info.get('type') == 'vector' and info.get('color') is not None:
        # Classic reads lineStyle within the objColor branch.
        thickness = info.get('line_style', {}).get('thickness')
        if _ggb_label_number_in_range('sourceLineThickness', thickness):
            result['sourceLineThickness'] = thickness
    return result


def _appearance_offset(info, native_type, view, label_placement, font_size_px=None):
    if label_placement == 'ggb':
        if native_type in _GGB_PLACEMENT_TYPES:
            return 'ggbPlacement', _ggb_placement(info, view, font_size_px)
        if native_type == 'text' and 'label_offset' in info:
            # Free text has a top-left position, not a geometric label base.
            source = _ggb_placement(info, view, None)
            unit = source['sourceUnitPxPerWorld'] if source is not None else None
            return 'offsetWorld', [v / unit for v in source['offsetPx']] if unit is not None else None
        if native_type == 'function':
            return 'offsetWorld', None
    return 'offsetWorld', _label_offset(info, view)


def appearance(info: dict, native_type: str | None, *, view=None,
               label_placement='world', font_size_px=None) -> dict:
    """Visibility, point lock and label settings of a source object."""
    entry: dict = {}
    if native_type == 'point' and info.get('fixed') is True:
        entry['locked'] = True
    if info.get('show_object') is not None:
        entry['visible'] = bool(info['show_object'])
    key, offset = _appearance_offset(info, native_type, view, label_placement, font_size_px)
    if offset is not None:
        entry['label'] = {key: offset}
    return entry


def layer_overrides(info, native_type):
    """Separate GGB layers by 100 native z units, including fills and labels."""
    base = 100 * info.get('layer', 0)
    z = {'image': 0, 'point': 50, 'angle': 3, 'polygon': .01, 'sector': .01, 'circlesegment': .01,
         'segment': 5, 'circle': 5, 'arc': 5, 'text': 50}.get(native_type, 4)
    out = {'z_index': base + z}
    if native_type in ('circle', 'arc', 'sector', 'circlesegment', 'conic'):
        out['z_index_fill'] = base + .01
    if native_type in ('point', 'segment', 'line', 'ray', 'vector', 'circle', 'arc', 'sector',
                       'circlesegment', 'conic', 'polygon', 'angle'):
        out['z_index_label'] = base + 60
    return out


def property_warnings(info, view, *, label_placement='world'):
    """Properties that have no faithful native representation; never run expressions."""
    out = []

    def warn(code, detail):
        out.append({'code': code, 'ggb_name': info['label'], 'detail': detail[:500]})
    if info.get('label_mode_invalid'):
        warn('label_mode_invalid', 'Некорректный режим подписи GeoGebra пропущен.')
    if 'layer_invalid' in info:
        warn('layer_unsupported', f'Слой GeoGebra {info["layer_invalid"]} не является целым числом от 0 до 9; не перенесён.')
    if info['type'] == 'numeric' and (info.get('show_label') or info.get('slider') is not None):
        warn('slider_display_dropped', 'Сохранено число; полоса ползунка и её подпись на холсте не переносятся.')
    if label_placement == 'ggb' and info['type'] == 'function':
        if info.get('show_label'):
            warn('label_type_unsupported', 'Подписи графиков функций не рисуются в native.')
    elif 'label_offset' in info and _appearance_offset(info, info['type'], view, label_placement)[1] is None:
        warn('label_offset_dropped', 'Смещение подписи не переносится: нет корректного масштаба вида или координат.')
    line = info.get('line_style', {})
    if info['type'] != 'penstroke' and line.get('type', 0) not in (0, 10, 15, 20, 30):
        warn('line_style_unsupported', f'Неизвестный вид линии GeoGebra {line["type"]}; используется сплошная линия.')
    elif line.get('type', 0) and info['type'] in ('polygon', 'angle', 'sector'):
        warn('line_style_unsupported', f'Пунктир для {info["type"]} не поддерживается рендерером; используется сплошная линия.')
    anim = info.get('animation')
    if anim is not None:
        settings = ', '.join(f'{k}={anim[k][:80]}' for k in ('playing', 'speed', 'type', 'step') if k in anim)
        warn('animation_settings_dropped', 'Сохранённые настройки движения GeoGebra не создают шкалу времени. '
                                           + settings)
    slider = info.get('slider')
    if slider is not None:
        if any(v is None for v in slider.values()) or (slider.get('step') is not None and slider['step'] <= 0) or (
                slider.get('min') is not None and slider.get('max') is not None and slider['min'] > slider['max']):
            warn('slider_range_dropped', 'Диапазон или шаг не являются допустимыми числовыми литералами; сохранено число без диапазона.')
    return out


def _finite(value):
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _nonnegative(value):
    return _finite(value) and value >= 0


def _integer(value):
    return _finite(value) and value == int(value)


def _between(value, limit):
    return _finite(value) and 0 <= value <= limit


def _raw_color(color):
    return (isinstance(color, dict)
            and all(type(color.get(ch)) is int and 0 <= color[ch] <= 255 for ch in 'rgb')
            and _between(color.get('alpha'), 1))


_STYLE_INPUT_VERSION = 1
_RAW_FIELDS = {
    'obj_color': _raw_color,
    'point_size': _nonnegative,
    'point_style': _integer,
    'line_thickness': _nonnegative,
    'line_type': _integer,
    'line_opacity': lambda v: _between(v, 255),
    'arc_size': _nonnegative,
    'angle_style': _integer,
    'decoration_lines': _integer,
    'decoration_flipped': lambda v: type(v) is bool,
    'show_object': lambda v: type(v) is bool,
    'show_label': lambda v: type(v) is bool,
    'label_mode': _integer,
    'label_caption': lambda v: isinstance(v, str),
    'label_dynamic_caption': lambda v: isinstance(v, str),
    'label_offset_px': lambda v: isinstance(v, (list, tuple)) and len(v) == 2 and all(map(_finite, v)),
    'font_size_px': _nonnegative,
    'text_font_size_px': _nonnegative,
}

_SCAN_KEYS = {
    'point_size': 'point_size', 'point_style': 'point_style',
    'arc_size': 'arc_size', 'angle_style': 'angle_style', 'decoration': 'decoration_lines',
    'decoration_flipped': 'decoration_flipped', 'show_object': 'show_object', 'show_label': 'show_label',
    'label_mode': 'label_mode', 'caption': 'label_caption', 'dynamic_caption': 'label_dynamic_caption',
    'label_offset': 'label_offset_px', 'text_font_size_px': 'text_font_size_px',
}


def _copy_raw_field(key, value):
    if key == 'obj_color' and isinstance(value, dict):
        return {k: value[k] for k in ('r', 'g', 'b', 'alpha') if k in value}
    if key == 'label_offset_px' and isinstance(value, (tuple, list)):
        return list(value)
    return value


def build_ggb_style_input(info: dict | None = None, *, raw: dict | None = None, name: str | None = None,
                          classic_style_type: str | None = None, font_size_px: float | None = None) -> dict | None:
    """Build a standalone v1 raw style record from scanner info and/or classic raw.

    ``name`` is the normalized classic name. If omitted, normalize the scanner
    label exactly as the classic parser does. Pass the actual classic style
    type when known, not a guess from an ambiguous XML type such as conicpart.
    A supplied classic raw record is authoritative, including its omissions.
    The scanner supplies paint only if there is no classic raw record.
    It can also supply the free text's local font, while ``font_size_px``
    is the optional source GUI font.
    """
    if not (info or raw):
        return None
    info = info or {}
    if name is None and info.get('label'):
        from ...geo.construction import normalize_name
        name = normalize_name(info['label'])
    result = {'version': _STYLE_INPUT_VERSION, 'name': name, 'elem_type': (raw or {}).get('elem_type', info.get('type')),
              'classic_style_type': classic_style_type}
    if raw is not None:
        result.update({k: raw[k] for k in _RAW_FIELDS if k in raw})
        if 'text_font_size_px' not in result and info.get('text_font_size_px') is not None:
            result['text_font_size_px'] = info['text_font_size_px']
    else:
        result.update({k: info[src] for src, k in _SCAN_KEYS.items() if src in info and info[src] is not None})
        color = info.get('color')
        if color is not None:
            result['obj_color'] = dict(zip('rgb', color['rgb']),
                                       alpha=info.get('style_alpha', color.get('alpha')))
        line = info.get('line_style')
        if line is not None:
            code = info.get('style_line_type', line.get('type'))
            result['line_type'] = int(code) if _integer(code) else code
            result['line_thickness'] = line.get('thickness')
            opacity = line.get('opacity')
            result['line_opacity'] = info.get('style_line_opacity', 255 if opacity is None else opacity)

    if font_size_px is not None:
        result['font_size_px'] = font_size_px
    return {k: _copy_raw_field(k, v) for k, v in result.items()}


class GgbAppearancePatch(TypedDict):
    """A sparse native appearance override and conversion diagnostics."""

    overrides: dict
    diagnostics: list[dict]
    sources: dict[str, str]
    library_version: str
    visible: NotRequired[bool]


@dataclass(frozen=True)
class _CompiledAppearanceStyle:
    classic: object
    native: object
    import_layer: object
    types: dict
    rendering: dict


def compile_ggb_appearance_style(style_config: dict | None, *,
                                 source_background: str | None = None) -> _CompiledAppearanceStyle:
    """Compile a JSON style snapshot for reuse across the objects of one source.

    An optional source background is used by classic resolver references
    when the snapshot does not set a concrete sheet color. It does not set
    the target document's background. Paths and Python policies aren't inputs.
    """
    from copy import deepcopy

    from ...style import _is_concrete_color, _resolve_import_refs
    from ...style.ggb_import import compile_ggb_import
    from ..labels.layout import _load_style
    from ..paint import style_keys

    if style_config is not None and not isinstance(style_config, dict):
        raise TypeError('style_config must be a JSON style object or None')
    json.dumps(style_config, allow_nan=False)
    snapshot = deepcopy(style_config) or {}
    native, rendering = _load_style(snapshot)
    # Map targets are expanded before the classic source background is bound.
    section = snapshot.get('import', {})
    presets = native.source.get('presets', {})
    expanded = _resolve_import_refs(section, presets)
    map_tokens = _map_preset_tokens(section, presets)
    policy = section.get('policy') or {}
    if section.get('enabled', True) is not False:
        _validate_arithmetic_policy(policy)
    policy_tokens = {key: _preset_token(value, native.presets)
                     for key, value in policy.items() if key in _PROJECTION_KEYS}
    classic = native
    if (_is_concrete_color(source_background)
            and not _is_concrete_color(snapshot.get('presets', {}).get('color', {}).get('background'))
            and not _is_concrete_color(snapshot.get('rendering', {}).get('background'))):
        classic = deepcopy(native)
        classic.presets.setdefault('color', {})['background'] = source_background
    imported = compile_ggb_import(expanded, map_tokens=map_tokens, policy_tokens=policy_tokens,
                                  policy_directives=policy)
    return _CompiledAppearanceStyle(classic, native, imported, style_keys()['types'], rendering)


_DASH_KEYS = ('stroke_dash_ratio', 'stroke_dash_period_px', 'stroke_dash_pattern_px')
# Include outlines that are dashed only in classic exporters, not in SVG.
# TikZ reads the polygon and sector dash. JSXGraph also reads it for points,
# angles and sampled circular segments.
_CLASSIC_DASH_TYPES = frozenset({
    'segment', 'line', 'ray', 'vector', 'circle', 'arc', 'conic', 'region',
    'function', 'implicitcurve', 'locuscurve', 'polygon', 'circlesector',
    'point', 'angle', 'circlesegment',
})
_MARK_KEYS = (
    'angle_range', 'arc_size_px', 'auto_radius', 'right_angle_marker',
    'right_angle_size_px', 'right_angle_joint', 'arc_shift_px', 'tick_count',
    'arc_style', 'arc_tick_count', 'tick_style', 'tick_length_px', 'tick_width_px',
    'tick_shift_px', 'tick_radius_px', 'arrow_head', 'arrow_length_px', 'arrow_width_px',
    'parallel_count', 'parallel_size_px', 'parallel_shift_px', 'parallel_direction',
)

# Stroke precedes a fill that follows it.
_PROJECTION_KEYS = (
    'stroke', 'stroke_opacity', 'stroke_width_px', 'stroke_linecap',
    'fill', 'fill_opacity', 'label_color', 'point_shape', 'point_fill', 'size_px', 'font_size_px',
    *_DASH_KEYS, *_MARK_KEYS,
    'fill_pattern', 'hatch_angle_deg', 'hatch_spacing_px', 'hatch_width_px', 'hatch_color', 'hatch_opacity',
    'z_index', 'z_index_fill', 'z_index_label',
)
_TYPE_ALIASES = {frozenset(('circle', 'conic')), frozenset(('implicitcurve', 'locuscurve'))}
_HEX_COLOR = re.compile(r'#[0-9a-fA-F]{6}')
_COLOR_KEYS = ('stroke', 'fill', 'label_color', 'hatch_color')
_IMPORT_COLOR_KEYS = ('stroke', 'fill', 'label_color')


def _preset_token(value, presets):
    from ...style.config import preset_ref_key, resolve_preset_ref

    token = preset_ref_key(value, presets)
    missing = object()
    if token is not None and resolve_preset_ref(token, presets, fallback=missing) is not missing:
        return token
    return None


def _map_preset_tokens(section, presets):
    tokens = {}
    for table, group in (('colors', 'color'), ('point_size', 'point_size'), ('line_width', 'line_width')):
        group_values = presets.get(group, {})
        table_tokens = tokens[table] = {}
        for key, value in section.get(table, {}).items():
            if not isinstance(value, str):
                continue
            if table == 'colors':
                value = value.split(' ')[0]  # Match expansion of color targets with opacity.
            token = _preset_token(value, {group: group_values})
            if token is None and isinstance(group_values, dict) and value in group_values:
                token = f'presets.{group}.{value}'
            if token is not None:
                table_tokens[key] = token
    return tokens


_NUMERIC_POLICY_INPUTS = frozenset({
    'point_size', 'point_style', 'line_thickness', 'line_type', 'line_opacity',
    'arc_size', 'angle_style', 'decoration_lines', 'label_mode', 'obj_color.opacity',
})


def _validate_arithmetic_policy(policy):
    from ...style.import_policy import _FIELD_MAP
    from ...style.schema import StyleSchemaError

    if not isinstance(policy, dict):
        return
    for key, value in policy.items():
        if (key in _FIELD_MAP and isinstance(value, str) and value.startswith(('scale:', 'quantize:'))
                and _FIELD_MAP[key][0] not in _NUMERIC_POLICY_INPUTS):
            raise StyleSchemaError(f'import.policy.{key} needs a numeric GeoGebra input for {value.split(":")[0]}:')


def _fallback(config, rendering, type_, key):
    from ...dash import dash_period_px
    from ..paint import _default

    colors = config.presets.get('color', {})
    strong = colors.get('strong', '#000000')
    if key in ('stroke', 'label_color'):
        return strong
    if key == 'fill':
        return strong if type_ == 'point' else colors.get('background', '#ffffff')
    if key == 'stroke_dash_period_px':
        return dash_period_px(rendering.get('dash_period_px'), config.rendering.get('dash_period_px'))
    if key == 'stroke_linecap':
        return rendering.get('line_cap', 'butt')
    return _default(config, type_, key)


def _follows_stroke(rule):
    return isinstance(rule, str) and rule.strip().lower() == 'stroke'


def _same_value(first, second, key):
    if key in _COLOR_KEYS and isinstance(first, str) and isinstance(second, str):
        return first.lower() == second.lower()
    return first == second


def _paint_value(value, key):
    # A numeric policy can return a fractional number of ticks. Classic and
    # native both draw the integral part, not an unrepresentable count.
    return int(value) if key == 'tick_count' and _finite(value) else value


def _dash_keys_in_use(config, subject, rendering):
    """The keys of the active outline pattern, in precedence order."""
    from ...dash import element_dash_px
    from ...style.resolver import resolve

    def value(elem, key, default=None):
        if key == 'stroke_dash_period_px':
            default = _fallback(config, rendering, elem.style_type, key)
        return resolve(config, elem, key, default)

    if element_dash_px(config, subject, resolve=value) is None:
        return ()
    if value(subject, 'stroke_dash_pattern_px') is not None:
        return ('stroke_dash_pattern_px',)
    return ('stroke_dash_ratio', 'stroke_dash_period_px')


def _representable(value, definition, key):
    unit = definition['unit']
    if value is None:
        return key in ('stroke_dash_ratio', 'right_angle_marker', 'tick_radius_px',
                       'z_index', 'z_index_fill', 'z_index_label')
    if unit == 'color':
        return isinstance(value, str) and (_HEX_COLOR.fullmatch(value) is not None
                                           or (key == 'hatch_color' and value == 'stroke'))
    if unit == 'enum':
        return isinstance(value, str) and value in definition['values']
    if unit in ('opacity', 'ratio'):
        return _between(value, 1)
    if unit == 'bool':
        return type(value) is bool
    if unit == 'count':
        return _integer(value) and value >= 0 and ('values' not in definition or value in definition['values'])
    if unit in ('number', 'deg'):
        return _finite(value)
    if unit == 'px':
        return _nonnegative(value) and (value > 0 or key not in ('stroke_dash_period_px', 'hatch_spacing_px'))
    if unit == 'px[]':
        from ...dash import explicit_dash_px

        return (isinstance(value, (list, tuple)) and all(map(_finite, value))
                and (not value or explicit_dash_px(value) is not None))
    return False


def _validated_raw(record, diagnostic=None):
    clean = {'elem_type': record['elem_type']}
    for key, check in _RAW_FIELDS.items():
        if key not in record:
            continue
        value = record[key]
        if check(value):
            clean[key] = _copy_raw_field(key, value)
        elif diagnostic is not None:
            diagnostic('ggb_style_input_invalid', key, 'invalid raw value')
    return clean


def _wire_ggb_style_input(info, *, name, elem, font_size_px):
    """Bound and validate the raw style before putting it on the report wire."""
    from ...style.resolver import etype_of

    record = build_ggb_style_input(
        info, raw=getattr(elem, 'ggb_raw', None) or None, name=name, font_size_px=font_size_px,
        classic_style_type=etype_of(elem) if getattr(elem, 'data', None) is not None else None,
    )
    kind = record['elem_type']
    # Normalizing the default 200-character GGB name can expand apostrophes
    # to six characters or add the four-character var_ prefix.
    if not (0 < len(name) <= 1204 and isinstance(kind, str) and 0 < len(kind) <= 40):
        return None
    clean = _validated_raw(record)
    # Omit overlong raw strings instead of publishing altered captions.
    for key, limit in (('label_caption', 500), ('label_dynamic_caption', 200)):
        if len(clean.get(key, '')) > limit:
            del clean[key]
    return {k: record[k] for k in ('version', 'name', 'classic_style_type')} | clean


def resolve_ggb_appearance(record: Mapping | None, style_config: dict | _CompiledAppearanceStyle | None, *,
                           native_type: str) -> GgbAppearancePatch:
    """Project winning GeoGebra import paint into native appearance overrides.

    Pass a JSON style snapshot or the result of
    :func:`compile_ggb_appearance_style` for repeated calls. This only returns
    a patch. Explicit visibility rules are returned separately from paint.
    The decoration is applied to its owner, not to a new mark operation.
    This does not edit the document, transfer label placement or set the view.
    """
    from ... import __version__
    from ...style.colorspace import normalize_hex
    from ...style.ggb_import import resolve_ggb_import_layer
    from ...style.resolver import _StyleSubject, resolve, trace

    compiled = style_config if isinstance(style_config, _CompiledAppearanceStyle) else (
        compile_ggb_appearance_style(style_config))
    patch = GgbAppearancePatch(overrides={}, diagnostics=[], sources={}, library_version=__version__)
    name = record.get('name') if isinstance(record, Mapping) else None

    def diagnostic(code, key, reason):
        patch['diagnostics'].append({'code': code, 'key': key, 'name': name if isinstance(name, str) else None,
                                     'reason': reason})

    if not record:
        diagnostic('ggb_style_input_missing', 'record', 'raw style record is absent')
        return patch
    if not isinstance(record, Mapping):
        diagnostic('ggb_style_input_invalid', 'record', 'expected a raw style object')
        return patch
    if type(record.get('version')) is not int or record['version'] != _STYLE_INPUT_VERSION:
        diagnostic('ggb_style_input_version', 'version', 'unsupported raw style version')
        return patch
    for key in ('name', 'elem_type'):
        if not isinstance(record.get(key), str) or not record[key]:
            diagnostic('ggb_style_input_invalid', key, 'expected a nonempty string')
            return patch

    classic_type = record.get('classic_style_type')
    native = compiled.types.get(native_type, {}) if isinstance(native_type, str) else {}
    target_type = native.get('style')
    if (not isinstance(classic_type, str) or target_type is None
            or (classic_type != target_type and frozenset((classic_type, target_type)) not in _TYPE_ALIASES)):
        diagnostic('style_type_alias', 'classic_style_type', 'no compatible classic and native style types')
        return patch
    if classic_type != target_type:
        diagnostic('style_type_alias', 'classic_style_type', f'{classic_type} uses {target_type} in native')

    raw = _validated_raw(record, diagnostic)
    if ('decoration_lines' in raw and raw['elem_type'] in _GGB_DECORATION_CODES
            and raw['decoration_lines'] not in _GGB_DECORATION_CODES[raw['elem_type']]):
        diagnostic('ggb_style_input_invalid', 'decoration_lines', 'unsupported decoration code')
        del raw['decoration_lines']
    # A corrupt code is not an absent tag (which has the default marker).
    layer = resolve_ggb_import_layer(
        raw, compiled.import_layer,
        include_point_marker='point_style' not in record or 'point_style' in raw,
    )
    classic_subject = _StyleSubject(name, classic_type, {}, layer.values)
    native_subject = _StyleSubject(None, target_type, {}, {})
    unsupported_dash = ()
    if classic_type in _CLASSIC_DASH_TYPES and not all(key in native['keys'] for key in _DASH_KEYS):
        unsupported_dash = _dash_keys_in_use(compiled.classic, classic_subject, compiled.rendering)
    # Saved/evaluated visibility belongs to the document, not its paint
    # overrides. Only an explicit style winner may replace that state here.
    for source, mapping in (
        ('per_name', compiled.classic.overlay.per_name.get(name, {})),
        ('style', compiled.classic.overlay.per_type.get(classic_type, {})),
        ('policy', layer.values if layer.sources.get('visible') in ('style', 'policy', 'policy.remap') else {}),
    ):
        if 'visible' in mapping:
            visible = compiled.classic.resolve_ref(mapping['visible'])
            if isinstance(visible, bool):
                patch['visible'] = visible
                patch['sources']['visible'] = source
            else:
                diagnostic('ggb_style_value_invalid', 'visible', 'expected a boolean visibility winner')
            break
    for key in _PROJECTION_KEYS:
        definition = native['keys'].get(key)
        if key in _DASH_KEYS and definition is None and key not in unsupported_dash:
            continue
        if definition is None and key in _MARK_KEYS:
            # The classic import policy can give e.g. tick_count to any element.
            # It changes nothing on types without that mark channel.
            continue
        original, rule = trace(compiled.classic, classic_subject, key)
        token = None
        phase = None
        if original == 'overlay.per_name':
            source = 'per_name'
        elif original == 'ggb_style':
            phase = layer.sources[key]
            if phase.startswith('map.'):
                source = 'table'
            elif phase in ('baseline', 'font'):
                source = 'ggb'
            elif phase in ('policy.remap', 'policy.remap_miss'):
                source = 'policy'
            else:
                source = phase
            token = layer.tokens.get(key)
            if phase == 'policy.remap' or (phase in ('style', 'policy') and key in compiled.import_layer.policy_constants):
                # Remap hits and const directives can return a reference verbatim.
                token = token or _preset_token(layer.values[key], compiled.classic.presets)
                if token:
                    source = 'policy'
        else:
            source = 'style'

        if definition is None:
            if source != 'style' or (key in unsupported_dash and original == 'ggb_style'):
                patch['sources'][key] = source
                diagnostic('ggb_style_key_unsupported', key, 'native type does not read this paint key')
            continue
        patch['sources'][key] = source
        value = resolve(compiled.classic, classic_subject, key,
                        _fallback(compiled.classic, compiled.rendering, classic_type, key))
        value = _paint_value(value, key)
        if key == 'hatch_spacing_px' and not _representable(value, definition, key):
            diagnostic('ggb_style_value_invalid', key, 'hatch spacing must be positive')
            continue
        subject = native_subject
        if (key == 'fill' and source == 'style' and 'stroke' in patch['overrides']
                and _follows_stroke(rule) and _follows_stroke(trace(compiled.native, native_subject, key)[1])):
            # Both stacks have the same dependent fill rule. Compare it with
            # the outline this patch supplies, without pinning its fill color.
            subject = _StyleSubject(None, target_type, {'stroke': patch['overrides']['stroke']}, {})
        current = resolve(compiled.native, subject, key,
                          _fallback(compiled.native, compiled.rendering, target_type, key))
        same = _same_value(value, _paint_value(current, key), key)
        if source == 'style':
            if not same:
                diagnostic('ggb_style_projection', key, 'classic style winner differs from the native style stack')
            continue
        if key == 'hatch_color' and value != 'stroke':
            try:
                value = normalize_hex(value)
            except ValueError:
                pass  # The normal representability diagnostic applies.
        if not _representable(value, definition, key):
            diagnostic('ggb_style_value_invalid', key, 'winner cannot be represented by this native paint key')
        elif token is not None:
            if not same:
                proposed = _StyleSubject(None, target_type, {**patch['overrides'], key: token}, {})
                resolved = resolve(compiled.native, proposed, key,
                                   _fallback(compiled.native, compiled.rendering, target_type, key))
                if _same_value(value, _paint_value(resolved, key), key):
                    patch['overrides'][key] = token
                else:
                    diagnostic('ggb_style_projection', key, 'native preset token does not resolve to the classic value')
        elif key in _IMPORT_COLOR_KEYS and phase in ('map.colors', 'policy.remap'):
            diagnostic('ggb_style_literal_color_omitted', key, 'literal color target is not pinned in native')
        elif key in _MARK_KEYS and phase == 'policy.remap':
            diagnostic('ggb_style_literal_remap_omitted', key, 'literal remap target is not pinned in native')
        elif phase == 'map.colors' and key in layer.literal_table_opacities:
            # The opacity came from a literal target, even if a different
            # rule now supplies the color.
            diagnostic('ggb_style_literal_color_omitted', key, 'opacity belongs to an omitted literal color target')
        elif definition['unit'] == 'color':
            patch['overrides'][key] = value.lower()
        elif definition['unit'] == 'px[]':
            patch['overrides'][key] = list(value)
        else:
            patch['overrides'][key] = value
    if classic_type == 'circlesector' and unsupported_dash:
        # The SVG paths are solid on both sides, but the classic renderer
        # still forces a butt cap on the open arc when a dash is active.
        subject = _StyleSubject(None, target_type, patch['overrides'], {})
        key = 'stroke_linecap'
        if (resolve(compiled.classic, classic_subject, 'sector_sides', False) is not True
                and resolve(compiled.native, subject, 'sector_sides', False) is not True
                and resolve(compiled.native, subject, key, _fallback(
                    compiled.native, compiled.rendering, target_type, key)) != 'butt'
                and not _dash_keys_in_use(compiled.native, subject, compiled.rendering)):
            source = patch['sources'].get(unsupported_dash[0], 'style')
            if source == 'style' and trace(compiled.classic, classic_subject, unsupported_dash[0])[0] == 'ggb_style':
                # The cap is derived from the import policy, not its literal
                # dash target (which is never stored).
                source = 'policy'
            if source == 'style':
                diagnostic('ggb_style_projection', key, 'classic sector dash forces a butt cap')
            else:
                # This is the effect of the dash on the cap, not a projection
                # of the unrepresentable dash or of a cap rule it overrides.
                patch['sources'][key] = source
                patch['overrides'][key] = 'butt'
    return patch
