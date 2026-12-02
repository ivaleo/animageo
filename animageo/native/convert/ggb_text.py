"""Conservative, value-checked GGB texts lowered to existing registry ops."""
from __future__ import annotations

import copy
import math
import re
import unicodedata

from .construction import Record
from .ggb_expr import MAX_CHARS, REAL_LITERAL
from .keys import element_id, operation_id

# Only ordinary TeX: definitions, file access and unknown user macros never
# become an editable native text. This is a conversion subset, not a TeX sandbox.
_COMMANDS = frozenset(('alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi pi rho '
    'sigma tau upsilon phi chi psi omega varepsilon vartheta varpi varrho varsigma varphi '
    'Gamma Delta Theta Lambda Xi Pi Sigma Upsilon Phi Psi Omega '
    'frac dfrac tfrac sqrt text mbox textrm textbf textit mathrm mathbf mathit mathsf mathtt '
    'mathcal mathbb overline underline vec hat bar dot ddot widehat widetilde '
    'left right big Big bigg Bigg displaystyle textstyle scriptstyle scriptscriptstyle '
    'sin cos tan cot sec csc arcsin arccos arctan sinh cosh tanh log ln exp lim min max '
    'sum prod int iint oint infty partial nabla pm mp cdot times div circ degree '
    'angle triangle square perpendicular perp parallel neq ne approx sim simeq equiv '
    'le leq leqslant ge geq geqslant ll gg in notin ni subset supset subseteq supseteq '
    'cup cap emptyset varnothing forall exists neg land lor to mapsto rightarrow leftarrow '
    'leftrightarrow Rightarrow Leftarrow Leftrightarrow ldots cdots dots '
    'langle rangle lbrace rbrace vert Vert quad qquad enspace thinspace medspace thickspace').split())
_ESCAPES = frozenset(' ,:;!%&#_{}$|')
_LITERAL_TEXT = re.compile(r'"(?:\\"|\\(?!")|[^"\\])*"')
_LITERAL_POINT = re.compile(rf'\(\s*({REAL_LITERAL})\s*,\s*({REAL_LITERAL})\s*\)')


def inline_tex(text, latex):
    """Return native inline math only when the source has the same meaning."""
    if any(unicodedata.category(ch)[0] == 'C' and ch not in '\n\t' for ch in text):
        # direction overrides, zero-width and private characters: not a text the renderers agree on
        raise ValueError('управляющий символ в тексте')
    if not latex:
        if '$' in text:
            raise ValueError('обычный текст с долларом требует буквального отображения')
        return text
    s = text.strip()
    display = s.startswith(r'\[') and s.endswith(r'\]')
    if display:
        s = s[2:-2]
    elif s.startswith(r'\(') and s.endswith(r'\)'):
        s = s[2:-2]
    depth = 0
    i = 0
    while i < len(s):
        ch = s[i]
        if ch == '\\':
            m = re.match(r'\\([A-Za-z]+|.)', s[i:])
            if m is None or m[1] not in _COMMANDS | _ESCAPES:
                raise ValueError('неподдержанная команда TeX: ' + (m[0] if m else '\\'))
            i += len(m[0])
            continue
        if ch in '&#%':
            # an alignment tab, a macro parameter or a comment outside its
            # environment is a TeX error (a comment would also eat the closing $)
            raise ValueError('неподдержанный символ TeX: ' + ch)
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
        if depth < 0:
            raise ValueError('несогласованные скобки TeX')
        i += 1
    if depth:
        raise ValueError('несогласованные скобки TeX')
    if '$$' in s:
        raise ValueError('двойные доллары TeX пока не переносятся')
    parts = re.split(r'(?<!\\)\$', s)
    if len(parts) == 1:
        return '$' + (r'\displaystyle ' if display else '') + s + '$'
    if display or len(parts) % 2 == 0 or any(not p.strip() for p in parts[1::2]):
        raise ValueError('несогласованные разделители TeX')
    if any(re.search(r'[\\{}&#_^%~]', p) for p in parts[::2]):
        raise ValueError('TeX вне математического фрагмента пока не переносится')
    return s


def _source_ok(expr, labels):
    # split_text_parts is intentionally permissive for the classic renderer;
    # editable import also requires a complete concatenation, including quotes.
    names = '|'.join(re.escape(n) for n in sorted(labels, key=len, reverse=True))
    token = r'(?:(?:"(?:\\"|[^"])*")' + ('|' + names if names else '') + ')'
    return len(expr) <= 10000 and re.fullmatch(r'\s*' + token + r'(?:\s*\+\s*' + token + r')*\s*', expr) is not None


def _literal_only(expr):
    # a concatenation of string literals refers to no object: its value never changes
    rest = re.sub(r'"(?:\\"|[^"])*"', '', expr)
    return not rest.replace('+', '').strip()


def literal_anchor(position):
    """Read a finite literal 2D position without evaluating an expression."""
    match = _LITERAL_POINT.fullmatch(position) if len(position) <= MAX_CHARS else None
    if match is not None:
        xy = [float(x.replace('−', '-')) for x in match.groups()]
        if all(math.isfinite(x) for x in xy):
            return xy


def positioned_literal(info):
    """Decode the string argument independently of whether its anchor is usable."""
    raw = info['inputs'][0]
    if len(raw) > 10000:
        return None
    text = raw.strip()
    if _LITERAL_TEXT.fullmatch(text):
        return text[1:-1].replace(r'\"', '"')


def positioned_anchor(info, by_label, point_of):
    """Accept a literal 2D point or live point reference matching the saved anchor."""
    position = info['inputs'][1].strip()
    if info.get('screen') is not None:
        return None
    if position in by_label:
        if by_label[position]['type'] != 'point':
            return None
        anchor = point_of(position)
        ref = position
    else:
        anchor, ref = literal_anchor(position), None
    if anchor is None or not all(math.isfinite(x) for x in anchor):
        return None
    if 'start' in info and info['start'] != anchor:
        return None
    if 'start_ref' in info:
        saved = info['start_ref'].strip()
        if saved != ref and (ref or literal_anchor(saved) != anchor):
            return None
    return {'anchor': anchor, **({'anchor_ref': ref} if ref else {})}


def snapshot_captions(infos, point_of, view, decimals, classic_of, split):
    """Freeze referenced GeoText values, including hidden/unplaced sources.

    Reuse the saved-value text evaluation, without requiring a live native
    text or introducing a dependency from the caption owner to its source.
    """
    from .ggb import text_extras
    by_name = {info['label']: info for info in infos}
    snapshots = {}
    for info in infos:
        if 'dynamic_caption' not in info:
            continue
        ref = info['dynamic_caption']
        if ref not in snapshots:
            try:
                source = by_name.get(ref)
                if not source or source['type'] != 'text':
                    raise ValueError('источник динамической подписи не является GeoText')
                if source.get('command') != 'Expression' or not source.get('inputs') or not _source_ok(
                        source['inputs'][0], by_name):
                    raise ValueError('выражение текста подписи не поддерживается')
                value = text_extras(source, by_name, point_of, view, decimals, classic_of, split)
                if 'shown' not in value:
                    raise ValueError('текущее значение текста подписи не получено')
                shown = inline_tex(value['shown'], source.get('latex'))
                if not source.get('latex') and '\\' in shown:
                    inline_tex(shown, True)  # labels also accept bare TeX commands
                # GeoGebra substitutes %n/%v/%x/%y/%z in a caption: such a text is not constant
                snapshots[ref] = ('caption_snapshot', shown, _literal_only(source['inputs'][0])
                                  and not re.search(r'%[nvxyz]', shown))
            except ValueError as exc:
                snapshots[ref] = ('caption_error', str(exc), False)
        key, value, static = snapshots[ref]
        info[key] = value
        if static and info.get('label_mode', 0) == 3:  # other modes show the name/value
            info['caption_static'] = True  # a constant text: the snapshot never goes stale


def promote_texts(doc, entries, namespace, *, label_placement='world', view=None):
    """Promote only texts whose shown value and anchor evaluate exactly.

    Private anchors/measures use UUID5 keys outside the public source IDs.
    Unknown expressions keep their explicit fallback reason and no native IDs.
    """
    from .. import evaluate, load, validate
    from .style import appearance
    by_name = {e['name']: e for e in entries}
    trial = copy.deepcopy(doc)
    built = []
    for entry in entries:
        info, value = entry['info'], entry['ggb_value']
        if info['type'] != 'text' or not value:
            continue
        if info.get('command') != 'Expression' and not info.get('positioned_text'):
            continue
        try:
            if 'template' not in value or 'shown' not in value or not _source_ok(info['inputs'][0], by_name):
                raise ValueError('выражение текста не входит в поддержанное объединение строк и объектов')
            template = inline_tex(value['template'], info.get('latex'))
            shown = inline_tex(value['shown'], info.get('latex'))
            from ..expr.template import template_problems
            if template_problems(template, len(value['refs'])):
                raise ValueError('неподдержанный шаблон текста')
            deps = [r['ggb_name'] for r in value['refs']]
            anchor_name = value.get('anchor_ref')
            if anchor_name:
                deps.append(anchor_name)
            if any(not by_name[n]['native_ids'] or by_name[n]['status'] != 'translated' for n in deps):
                raise ValueError('текст зависит от неперенесённого объекта')
            anchor = value.get('anchor')
            if not anchor_name and (not isinstance(anchor, list) or len(anchor) != 2 or
                                    not all(isinstance(v, (int, float)) and math.isfinite(v) for v in anchor)):
                raise ValueError('у текста нет конечного якоря')
        except ValueError as exc:
            entry['detail'] = str(exc)
            continue
        key = 'ggb:' + entry['name']
        added_ops, added_elements = [], []

        def emit(suffix, op, args, slot, type_):
            k = key + suffix
            oid, eid = operation_id(namespace, k), element_id(namespace, k)
            trial['operations'][oid] = {'id': oid, 'op': op, 'args': args,
                                        'outputs': [{'slot': slot, 'elementId': eid}]}
            trial['elements'][eid] = {'id': eid, 'type': type_, 'displayName': '' if suffix else entry['name'],
                                      'producer': {'operationId': oid, 'slot': slot}}
            added_ops.append(oid)
            added_elements.append(eid)
            if suffix:
                trial['appearance'][eid] = {'visible': False, 'locked': True, 'label': {'mode': 'none'}}
            return {'kind': 'ref', 'elementId': eid}

        if anchor_name:
            anchor_ref = {'kind': 'ref', 'elementId': by_name[anchor_name]['native_ids'][0]}
        else:
            anchor_ref = emit('#anchor', 'point.free', {}, 'point', 'point')
            trial['inputs'][anchor_ref['elementId']] = {'kind': 'point', 'value': anchor}
        refs = []
        for k, ref in enumerate(value['refs']):
            eid = by_name[ref['ggb_name']]['native_ids'][0]
            arg = {'kind': 'ref', 'elementId': eid}
            type_ = trial['elements'][eid]['type']
            measure = {'length': 'length', 'area': 'area'}.get(ref['as'])
            if ref['as'] == 'angle' and type_ == 'angle':
                measure = 'angle'
            if measure:
                arg = emit(f'#ref{k}', 'measure.' + measure, {'angle' if measure == 'angle' else 'of': arg},
                           'number', 'number')
            refs.append(arg)
        text = emit('', 'text.free', {'text': {'kind': 'template', 'value': template}, 'anchor': anchor_ref,
                    'refs': {'kind': 'list', 'items': refs},
                    'decimals': {'kind': 'number', 'value': value['decimals']}}, 'text', 'text')['elementId']
        trial['appearance'][text] = (
            appearance(info, 'text', view=view, label_placement=label_placement)
            if label_placement == 'ggb' else appearance(info, None)
        ) or {}
        built.append((entry, text, shown, deps, added_ops, added_elements))
    if not built:
        return
    # Check each text independently: a bad insert cannot suppress other texts.
    for entry, text, shown, deps, ops, elements in built:
        candidate = copy.deepcopy(doc)
        for section, ids in (('operations', ops), ('elements', elements), ('inputs', elements), ('appearance', elements)):
            candidate[section].update({k: trial[section][k] for k in ids if k in trial[section]})
        issues = validate(load(candidate, strict=False))
        if any(i.severity == 'error' for i in issues):
            entry['detail'] = 'шаблон текста не прошёл проверку native'
            continue
        ev = evaluate(candidate)
        state = ev.elements[text]
        actual = state.get('value') or {}
        if state['state'] != 'defined' or actual.get('text') != shown or actual.get('anchor') != entry['ggb_value']['anchor']:
            entry['detail'] = 'значение текста или якорь не совпадает с сохранённым GeoGebra'
            continue
        for section in ('operations', 'elements', 'inputs', 'appearance'):
            doc[section] = candidate[section]
        doc.setdefault('bindings', {}).setdefault('legacyNames', {})[text] = entry['name']
        rec = Record(entry['name'], 'ggb:' + entry['name'], entry['name'], type='text',
                     native_ids=[text], native_value={'kind': 'text', 'text': shown, 'anchor': actual['anchor']})
        entry.update(status='translated', reason=None, detail=None, value_check='passed', free=not deps,
                     native_ids=[text], depends_on=list(dict.fromkeys(deps)), rec=rec)
