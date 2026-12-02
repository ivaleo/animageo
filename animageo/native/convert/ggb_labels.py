"""Lower GeoGebra labels after the native output type is known."""
from __future__ import annotations

import math
import re

_VALUE_TYPES = frozenset({
    'segment', 'vector', 'polygon', 'region', 'angle', 'circle', 'arc', 'sector', 'circlesegment',
})
_MODES = {1: 'name_value', 2: 'value'}
_CAPTION_TOKEN = re.compile(r'\\[\\%_&#${}^~ ,:;!]|%[^\n]?')
_TEX_DELIMITERS = (('$$', '$$'), ('$', '$'), (r'\(', r'\)'), (r'\[', r'\]'))


def value_precision(decimals):
    """The established import rule for live values (None leaves style in charge)."""
    return int(decimals) if decimals is not None and 0 <= decimals <= 15 and int(decimals) == decimals else None


def _saved_undefined(info):
    return info.get('value_undefined') or info.get('matrix_undefined')


def _invalid_saved_scalar(info):
    # A missing tag allows a geometry fallback. A present but invalid
    # payload must not silently turn into the value of the rebuilt object.
    coords = info.get('coords')
    kind = info['type']
    if coords is not None and kind in ('point', 'line', 'segment', 'vector'):
        if any(coords.get(axis) is None for axis in 'xyz') or None in coords.values():
            return True
        if (kind == 'point' and coords['z'] == 0) or (kind == 'vector' and coords['z'] != 0):
            return True
    return (('value' in info and info['value'] is None)
            or ('matrix' in info and None in info['matrix']))


def _scalar(entry, classic_of):
    """A saved scalar, preferring XML values to recomputed geometry."""
    from ...labels import label_value_of

    if _invalid_saved_scalar(entry['info']):
        return None
    saved = entry['ggb_value'] or {}
    kind, value = saved.get('kind'), saved.get('value')
    if value is not None:
        if kind == 'angle':
            return value, 'angle'
        if kind == 'circle':
            return value['radius'], 'number'
        if kind in ('segment', 'vector'):
            return math.dist(*value), 'number'
        if kind == 'polygon':
            area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(value, value[1:] + value[:1])) / 2
            return abs(area), 'number'
    lv = label_value_of(classic_of(entry['name']))
    if lv is not None and lv.kind in ('number', 'angle'):
        return lv.value, lv.kind
    return None


def _angle_degrees(entry, value):
    reflex = entry['info'].get('angle_style') == 2
    if (reflex and value < math.pi) or (not reflex and value > math.pi):
        value = 2 * math.pi - value
    return value * 180.0 / math.pi


def _formatted_scalar(entry, classic_of, precision):
    from ...labels import _format_number

    if _saved_undefined(entry['info']):
        return '?'
    scalar = _scalar(entry, classic_of)
    if scalar is None or not math.isfinite(scalar[0]):
        return None
    value, kind = scalar
    if kind == 'angle':
        return _format_number(_angle_degrees(entry, value), precision, True) + r'^{\circ}'
    return _format_number(value, precision, True)


def _placeholder_value(key, entry, classic_of, places):
    from ..expr.template import format_value

    info = entry['info']
    saved = entry['ggb_value'] or {}
    kind, value = saved.get('kind'), saved.get('value')
    if key in 'cdf':
        raise ValueError(f'Подстановка %{key} не поддерживается.')
    if key == 'v' and _saved_undefined(info):
        return '?'
    if _invalid_saved_scalar(info):
        raise ValueError(f'Нет представимого сохранённого значения для %{key}.')
    if key in 'xyz':
        axis = 'xyz'.index(key)
        if kind in ('point', 'vector') and value is not None:
            xy = value if kind == 'point' else [b - a for a, b in zip(*value)]
            return format_value((*xy, 0.)[axis], places)
        if kind == 'line' and info.get('type') == 'line':
            coord = (info.get('coords') or {}).get(key)
            if coord is not None:
                return format_value(coord, places)
    elif key == 'v':
        if kind in ('point', 'vector') and value is not None:
            xy = value if kind == 'point' else [b - a for a, b in zip(*value)]
            return '(' + ', '.join(format_value(x, places) for x in xy) + ')'
        if info.get('type') in ('angle', 'segment', 'polygon'):
            scalar = _scalar(entry, classic_of)
            if scalar is not None:
                number, scalar_kind = scalar
                if scalar_kind == 'angle':
                    return format_value(_angle_degrees(entry, number), places) + '°'
                return format_value(number, places)
    raise ValueError(f'Нет представимого сохранённого значения для %{key}.')


def _checked_tex_parts(raw):
    from ...labels import _split_math

    parts = _split_math(raw)
    for is_math, chunk in parts:
        if not is_math:
            continue
        for opening, closing in _TEX_DELIMITERS:
            if not chunk.startswith(opening):
                continue
            # The classic splitter also returns unclosed scopes as math,
            # since TeX reads those scopes to EOF. Refuse them at import.
            end = len(chunk) - len(closing)
            escape = end
            while escape > len(opening) and chunk[escape - 1] == '\\':
                escape -= 1
            if end < len(opening) or not chunk.endswith(closing) or (end - escape) % 2:
                raise ValueError('Несогласованные разделители TeX в подписи.')
            break
    return parts


def _static_caption(raw, entry, classic_of, places):
    """Classic TeX for ordinary captions; GeoGebra semantics for placeholders."""
    from ...geo.lib_elements import latex_escape_text
    from ...labels import name_tex

    parts = _checked_tex_parts(raw)
    has_math = any(is_math for is_math, _ in parts)
    if not any(token[0].startswith('%') for token in _CAPTION_TOKEN.finditer(raw)):
        return (raw if has_math else '$' + raw + '$'), False
    bare_math = not has_math and re.search(r'\\[A-Za-z]+', raw)
    frozen = False

    def expand(part, math_part):
        nonlocal frozen
        out, end = [], 0

        def literal(text):
            return text if math_part else latex_escape_text(text)

        for match in _CAPTION_TOKEN.finditer(part):
            out.append(literal(part[end:match.start()]))
            end = match.end()
            token = match[0]
            if token.startswith('\\'):
                out.append(token)  # Keep TeX escapes even in mixed prose.
                continue
            if token == '%%':
                out.append(r'\%\%')
                continue
            key = token[1:]
            if key == 'n':
                name = entry['name']
                out.append(name_tex(name) if math_part else latex_escape_text(name))
            elif key and key in 'vxyzcdf':
                frozen = True
                out.append(literal(_placeholder_value(key, entry, classic_of, places)))
            else:
                out.append(r'\%' + literal(key))
        out.append(literal(part[end:]))
        return ''.join(out)

    if bare_math:
        return '$' + expand(raw, True) + '$', frozen
    expanded = ''.join(expand(part, is_math) for is_math, part in parts)
    return expanded, frozen


def _dynamic_source(source, names, point_of, classic_of, places, split_text):
    """A supported GeoText snapshot (which need not have a drawable anchor)."""
    from ...geo.lib_elements import Text, latex_escape_text, text_to_display_latex
    from ...labels import _math_inner, _math_wrap
    from ..expr.template import format_value
    from .ggb import TEXT_INSERTS, _shown_value
    from .ggb_text import _literal_only, _source_ok, _text_control_check, inline_tex

    info = source['info']
    saved = source['ggb_value'] or {}
    inputs = info.get('inputs') or ()
    if info.get('positioned_text') and 'shown' in saved:
        constant = True
        shown = saved['shown']
    elif info.get('command') == 'Expression' and inputs and _source_ok(inputs[0], names):
        constant = _literal_only(inputs[0])
        parts = []
        # A caption is frozen text, not a text.free operation. Do not inherit
        # the editable template's decimal (or template size) limit.
        for kind, token in split_text(inputs[0]):
            if kind == 'str':
                parts.append(token)
                continue
            ref = names.get(token.strip(), {}).get('info', {})
            as_ = TEXT_INSERTS.get(ref.get('type'))
            if as_ and _saved_undefined(ref):
                value = '?'
            elif as_ and not _invalid_saved_scalar(ref):
                value = _shown_value(ref, as_, point_of, places, format_value, classic_of)
            else:
                value = None
            if value is None:
                raise ValueError('Текущее значение текста подписи не получено.')
            parts.append(value)
        shown = ''.join(parts)
    else:
        raise ValueError('Выражение текста подписи не поддерживается.')
    shown = shown.replace('\xa0', ' ')
    _text_control_check(shown)
    if not shown.strip():
        return '', constant
    if not info.get('latex'):
        return latex_escape_text(shown), constant
    inline_tex(shown, True)  # Keep the existing safe TeX subset for imported GeoText.
    content = text_to_display_latex(None, Text([('str', shown)], is_latex=True, latex_math_mode=True), 2)
    inner = _math_inner(content)
    return (_math_wrap(inner) if inner != content else content), constant


def _join_value(caption, value):
    from ...labels import _math_inner, _math_wrap, _split_math

    if not caption:
        return _math_wrap(' = ' + value)
    stripped = caption.strip()
    parts = _split_math(stripped)
    if parts == [(True, stripped)] and (inner := _math_inner(stripped)) != stripped:
        return _math_wrap(inner + ' = ' + value)
    return caption + ' ' + _math_wrap('= ' + value)


def _label(entry, native_type, sources, classic_of, caption_places, dynamic_text, placement):
    info = entry['info']
    if not info.get('show_label'):
        return {'mode': 'none'}, None
    mode = info.get('label_mode', 0)
    if native_type == 'function' and placement == 'ggb':
        return {'mode': 'none'}, None  # The source-placement warning is emitted with other properties.
    if native_type in ('number', 'text') or info['type'] in ('numeric', 'text'):
        # Free texts and numbers have no separate geometry label. Keep
        # their source metadata for report consumers, without mode warnings.
        if mode == 3 and (info.get('caption') or '').strip():
            return {'mode': 'caption', 'text': info['caption']}, None
        if mode in _MODES:
            return {'mode': 'none' if info['type'] == 'text' else _MODES[mode]}, None
        return {'mode': 'name' if mode in (0, 3) else 'none'}, None

    value_type = native_type in _VALUE_TYPES
    if mode not in (3, 9):
        return {'mode': _MODES.get(mode, 'name') if value_type else 'name'}, None
    raw = info.get('caption') or ''
    caption = None
    reasons = []
    try:
        ref = info.get('dynamic_caption')
        source = sources.get(ref)
        # Missing or non-text references use the classic static/name fallback.
        if source is not None and source['info']['type'] == 'text':
            caption, constant = dynamic_text(ref)
            if not constant:
                reasons.append('динамический GeoText')
        elif raw.strip():
            caption, frozen = _static_caption(raw, entry, classic_of, caption_places)
            if frozen:
                reasons.append('подстановка сохранённого значения GeoGebra')
        if caption is None:
            return {'mode': 'name_value' if mode == 9 and value_type else 'name'}, None
        if mode == 9 and value_type:
            scalar = _formatted_scalar(entry, classic_of, caption_places)
            if scalar is None:
                raise ValueError('Нет сохранённого скалярного значения для режима caption+value.')
            caption = _join_value(caption, scalar)
            reasons.append('режим caption+value')
    except (ValueError, OverflowError) as exc:
        return {'mode': 'none'}, ('label_caption_unsupported', f'Подпись скрыта: {exc}')
    warning = ('label_caption_simplified', 'Сохранён текущий текст подписи (' +
               ', '.join(reasons) + '); подпись не пересчитывается.') if reasons else None
    return {'mode': 'caption', 'text': caption}, warning


def apply_labels(document, entries, classic_of, decimals, *, point_of, split_text, label_placement):
    """Set imported labels and report warnings without changing geometry."""
    names = {e['name']: e for e in entries}
    precision = value_precision(decimals)
    caption_places = 2 if precision is None else precision
    dynamic_cache, warnings = {}, []

    def dynamic_text(ref):
        if ref not in dynamic_cache:
            try:
                dynamic_cache[ref] = _dynamic_source(names[ref], names, point_of, classic_of,
                                                     caption_places, split_text)
            except ValueError as exc:
                dynamic_cache[ref] = exc
        result = dynamic_cache[ref]
        if isinstance(result, ValueError):
            raise result
        return result

    for e in entries:
        info = e['info']
        ids = e['native_ids'] if e['category'] in ('editable', 'differs') else []
        type_ = document['elements'][ids[0]]['type'] if ids else info['type']
        label, warning = _label(e, type_, names, classic_of, caption_places, dynamic_text, label_placement)
        if warning is not None and ids:
            code, detail = warning
            warnings.append({'code': code, 'detail': detail[:500], 'ggb_name': e['name']})
            if code == 'label_caption_simplified' and e['category'] == 'editable':
                e.update(category='differs', reason='value_unchecked', value_check='not_checked', detail=detail)
        for eid in ids:
            app = document['appearance'].setdefault(eid, {})
            app['label'] = {**label, **app.get('label', {})}
            if label['mode'] in ('value', 'name_value') and precision is not None and info['type'] != 'numeric':
                app.setdefault('overrides', {})['label_value_precision'] = precision
        if info.get('show_label') is not None:
            # Keep the report's raw caption for plain static GeoGebra
            # captions. Report evaluated snapshots where the raw text no
            # longer describes what was imported.
            raw = info.get('caption')
            shown_text = label.get('text')
            caption = raw if raw is not None and (shown_text is None or shown_text == '$' + raw + '$') else shown_text
            e['label'] = {'visible': label['mode'] != 'none', 'mode': label['mode'],
                          **({'caption': caption[:500]} if caption is not None else {})}
    return warnings
