"""Compute the GeoGebra import layer, independently of scene and paint."""
from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace

from .import_colors import _lookup_import_color, json_rgba
from .ggb_resolver import resolve_ggb_style
from .import_policy import ImportPolicy, _FIELD_MAP, _get_raw_value


@dataclass(frozen=True)
class CompiledGgbImport:
    """Import maps and optional policy shared by all elements of a source."""

    enabled: bool = True
    colors: dict | None = None
    point_size: dict | None = None
    line_width: dict | None = None
    policy: ImportPolicy | None = None
    policy_constants: frozenset[str] = frozenset()
    map_tokens: dict | None = None
    policy_tokens: dict | None = None
    decode_color: object = json_rgba


@dataclass(frozen=True)
class GgbImportLayer:
    values: dict
    sources: dict
    tokens: dict
    literal_table_opacities: frozenset[str] = frozenset()


def select_import_policy(import_config, import_policy=None):
    """Select the Python override, configured policy, or faithful policy."""
    if import_config.get('enabled', True) is False:
        return None
    if import_policy is not None:
        return import_policy
    config = import_config.get('policy')
    return ImportPolicy.from_dict(config) if config else ImportPolicy.faithful()


def policy_constant_keys(policy):
    """Policy fields not computed from a GeoGebra value."""
    if not isinstance(policy, dict):
        return frozenset()
    return frozenset(
        key for key, value in policy.items()
        if key not in ('base', 'preset') and value is not None and not (
            isinstance(value, str) and (
                value in ('match_element', 'auto') or value.startswith(('scale:', 'quantize:', 'remap:')))
        )
    )


def compile_ggb_import(import_config, *, import_policy=None, maps_only=False,
                       map_tokens=None, policy_tokens=None, policy_directives=None, decode_color=json_rgba):
    """Compile the already expanded import section for a batch of elements.

    The classic adapter may defer policy construction to its layout phase.
    """
    return CompiledGgbImport(
        enabled=import_config.get('enabled', True) is not False,
        colors=import_config.get('colors'),
        point_size=import_config.get('point_size'),
        line_width=import_config.get('line_width'),
        policy=None if maps_only else select_import_policy(import_config, import_policy),
        policy_constants=(frozenset() if maps_only or import_policy is not None else
                          policy_constant_keys(policy_directives if policy_directives is not None
                                               else import_config.get('policy'))),
        map_tokens=map_tokens,
        policy_tokens=policy_tokens,
        decode_color=decode_color,
    )


def _map_lookup(mapping, *values):
    """Find a map entry by raw or already-scaled style value."""
    for value in values:
        if value is None:
            continue
        keys = [str(value)]
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            numeric = None
        if numeric is not None and numeric.is_integer():
            keys.append(str(int(numeric)))
        for key in keys:
            if key in mapping:
                return key, mapping[key]
    return None, None


def _number(value):
    if isinstance(value, str):
        try:
            numeric = float(value)
        except ValueError:
            return value
        return int(numeric) if numeric.is_integer() else numeric
    return value


def resolve_ggb_import_layer(record, compiled_style, *, baseline=None, font_size_px=None,
                             phase='all', elem=None, pt_unit=1.0, include_point_marker=True) -> GgbImportLayer:
    """Return fresh import-layer values and the producing phase of each key.

    ``record`` is canonical raw input (or the classic element's raw dict).
    Without a baseline, derive one from raw. Classic callers pass the parser's
    current layer and can run the maps, font and policy phases separately to
    preserve export-layout timing. Only Python policy callbacks receive the
    original element. The calculation itself does not mutate its inputs.
    A validator can suppress a malformed marker without changing the raw color.
    """
    raw = record or {}
    if baseline is None:
        values = resolve_ggb_style(raw, include_point_marker=include_point_marker) if raw else {}
        if 'text_font_size_px' in raw and raw.get('elem_type') == 'text':
            values['font_size_px'] = raw['text_font_size_px']
    else:
        values = dict(baseline)
    sources = dict.fromkeys(values, 'baseline')
    tokens = {}
    literal_table_opacities = set()

    def put(key, value, source, token=None):
        values[key] = value
        # The classic adapter replays each phase's assignments in write order.
        sources.pop(key, None)
        sources[key] = source
        if token is not None:
            tokens[key] = token
        else:
            tokens.pop(key, None)

    if not compiled_style.enabled:
        return GgbImportLayer(values, sources, tokens)

    if values and phase in ('all', 'maps'):
        map_tokens = compiled_style.map_tokens or {}
        if compiled_style.colors is not None:
            for channel in ('stroke', 'fill'):
                opacity = f'{channel}_opacity'
                key, target = _lookup_import_color(
                    compiled_style.colors, [values.get(channel), values.get(opacity)], decode=compiled_style.decode_color,
                )
                if target is not None:
                    token = map_tokens.get('colors', {}).get(key)
                    put(channel, target.color, 'map.colors', token)
                    if target.opacity is not None:
                        put(opacity, target.opacity, 'map.colors')
                        if token is None:
                            literal_table_opacities.add(opacity)
        for section, mapping, raw_key, style_key in (
            ('point_size', compiled_style.point_size, 'point_size', 'size_px'),
            ('line_width', compiled_style.line_width, 'line_thickness', 'stroke_width_px'),
        ):
            if mapping:
                key, target = _map_lookup(mapping, raw.get(raw_key), values.get(style_key))
                if target is not None:
                    put(style_key, _number(target), f'map.{section}', map_tokens.get(section, {}).get(key))

    if raw and phase in ('all', 'font'):
        font = font_size_px if font_size_px is not None else raw.get('font_size_px')
        if font and 'font_size_px' not in values:
            put('font_size_px', font, 'font')

    if raw and phase in ('all', 'policy') and compiled_style.policy is not None:
        subject = elem if elem is not None else SimpleNamespace(ggb_raw=raw, ggb_style=values)
        overrides = compiled_style.policy.resolve_overrides_only(subject, defaults={}, ptUnit=pt_unit)
        for key, value in overrides.items():
            token = (compiled_style.policy_tokens or {}).get(key)
            source = 'style' if key in compiled_style.policy_constants and token is None else 'policy'
            if elem is None:  # Source tracking does not run extra lookups on classic Python callbacks.
                targets = getattr(getattr(compiled_style.policy, key, None), '_remap_targets', None)
                if targets is not None:
                    raw_key, _ = _FIELD_MAP[key]
                    arg = None if raw_key is None else _get_raw_value(raw, raw_key)
                    source = 'policy.remap' if arg in targets else 'policy.remap_miss'
            literal_table_opacities.discard(key)
            put(key, value, source, token)
    return GgbImportLayer(values, sources, tokens, frozenset(literal_table_opacities))
