"""Parse GeoGebra show conditions for a saved frame or live, typed bindings."""
from __future__ import annotations

import math
import re

from ..visibility import COMPARISONS, matches, rule_problem
from .ggb import ggb_value
from .ggb_expr import MAX_CHARS, _NAME, _NUMBER, _Reader, _tokens, strip_strings

_REFERENCE_TOKEN = re.compile(rf'(?:{_NUMBER.pattern})|({_NAME.pattern})')
_COORDINATE_CALL = re.compile(r'\s*\(')


class _Condition(_Reader):
    """One grammar. A name resolves to either saved data or a typed reference."""

    def __init__(self, source, resolve):
        if len(source) > MAX_CHARS:
            raise ValueError('condition too long')
        super().__init__(_tokens(source, visibility=True), {})
        self.resolve = resolve

    @staticmethod
    def boolean(node):
        if 'num' in node or 'ref' in node:
            raise ValueError('expected a Boolean')
        return node

    def read(self):
        value = self.disjunction()
        if self.peek()[0] is not None:
            raise ValueError('extra tokens in condition')
        return self.boolean(value)

    def disjunction(self):
        value = self.conjunction()
        while self.is_op('||'):
            self.take()
            value = {'or': [self.boolean(value), self.boolean(self.conjunction())]}
        return value

    def conjunction(self):
        value = self.negation()
        while self.is_op('&&'):
            self.take()
            value = {'and': [self.boolean(value), self.boolean(self.negation())]}
        return value

    def negation(self):
        if not self.is_op('!'):
            return self.comparison()
        self.take()
        self.deeper()
        value = {'not': [self.boolean(self.negation())]}
        self.depth -= 1
        return value

    def comparison(self):
        left = self.atom()
        result = None
        while self.is_op(*COMPARISONS):
            op = self.take()[1]
            right = self.atom()
            if any('num' not in arg and 'ref' not in arg for arg in (left, right)):
                raise ValueError('expected numbers in comparison')
            test = {'cmp': op, 'args': [left, right]}
            result = test if result is None else {'and': [result, test]}
            left = right
        return result if result is not None else left

    def atom(self):
        if self.is_op('('):
            self.take()
            self.deeper()
            value = self.disjunction()
            self.expect(')')
            self.depth -= 1
            return value
        sign = self.take()[1] if self.is_op('-', '+') else None
        kind, token = self.take()
        if kind == 'num':
            if self.peek()[0] == 'deg':
                self.take()
                token = math.radians(token)
            node = {'num': token}
        elif kind == 'name':
            if token in ('x', 'y') and self.is_op('('):
                self.take()
                kind, label = self.take()
                self.expect(')')
                if kind != 'name':
                    raise ValueError('expected a point name')
                node = self.resolve(label, token)
            elif token in ('true', 'false'):
                node = {'bool': token == 'true'}
            else:
                node = self.resolve(token, None)
        else:
            raise ValueError('expected a saved value')
        if sign is not None and 'num' not in node and 'ref' not in node:
            raise ValueError('expected a number after sign')
        if sign == '-':
            if 'num' not in node:
                raise ValueError('negative reference')
            node = {'num': -node['num']}
        if 'num' in node and not math.isfinite(node['num']):
            raise ValueError('non-finite operand')
        return node


def resolve_visibility(infos, by_label, point_of):
    """Update visibility only when the complete saved condition is supported."""
    def saved(name, coordinate):
        if coordinate:
            point = point_of(name)
            if point is None or not all(math.isfinite(x) for x in point):
                raise ValueError('no saved point coordinates')
            return {'num': point[coordinate == 'y']}
        info = by_label.get(name, {})
        if info.get('type') == 'boolean' and info.get('boolean_value') is not None:
            return {'bool': info['boolean_value']}
        snapshot = ggb_value(info, point_of)
        value = snapshot.get('value') if snapshot else None
        if value is not None:
            kind = snapshot['kind']
            if kind in ('number', 'angle'):
                return {'num': value}
            if kind == 'segment':
                return {'num': math.dist(*value)}
            if kind == 'polygon':
                area = sum(p[0]*q[1] - p[1]*q[0] for p, q in zip(value, value[1:] + value[:1]))
                return {'num': abs(area) / 2}
        raise ValueError('no saved Boolean or numeric value')

    unresolved = {}
    for info in infos:
        if 'condition' not in info:
            continue
        source = info['condition']
        try:
            ast = _Condition(source, saved).read()
            info['show_object'] = matches({'ast': ast, 'refs': []}, {})
        except (ValueError, OverflowError):
            unresolved[info['label']] = f'Условие показа не вычислено: {source[:460]!r}'[:500]
    return unresolved


def _live_rule(source, ids, doc):
    refs = {}

    def resolve(name, coordinate):
        eid = ids.get(name)
        if eid is None:
            raise ValueError('condition refers to an unavailable element')
        kind = doc['elements'][eid]['type']
        field = coordinate or {'number': 'value', 'segment': 'length', 'polygon': 'area', 'angle': 'size'}.get(kind)
        if field is None or coordinate and kind != 'point':
            raise ValueError('unsupported field')
        ref = {'ref': refs.setdefault(eid, len(refs)), 'field': field}
        if doc['appearance'].get(eid, {}).get('control', {}).get('kind') == 'checkbox':
            return {'cmp': '=', 'args': [ref, {'num': 1}]}
        return ref

    ast = _Condition(source, resolve).read()
    rule = {'version': 1, 'ast': ast, 'refs': list(refs)}
    if error := rule_problem(rule, doc['elements']):
        raise ValueError(error)
    return rule


def bind_conditions(doc, entries, dropped):
    """Bind only retained elements. Preserve all other saved flags and losses."""
    ids = {e['name']: e['native_ids'][0] for e in entries
           if e['category'] in ('editable', 'differs') and len(e['native_ids']) == 1}
    pending = []
    by_name = {e['name']: e for e in entries}
    for label in dropped.get('conditional_visibility', ()):
        try:
            if label not in ids:
                raise ValueError('condition has no native target')
            rule = _live_rule(by_name[label]['info']['condition'], ids, doc)
        except ValueError:
            pending.append(label)
            continue
        # The saved flag already includes the condition. Leave the base
        # enabled so that an initially hidden element can become visible.
        doc['appearance'].setdefault(ids[label], {}).update(visible=True, showIf=rule)
    if pending:
        dropped['conditional_visibility'] = pending
    else:
        dropped.pop('conditional_visibility', None)


def condition_report(info, by_label, unresolved):
    """Describe known source references even if the condition could not run."""
    source = info['condition']
    text = strip_strings(source)
    names = {}
    for match in _REFERENCE_TOKEN.finditer(text):
        name = match[1]
        if name not in by_label or name in ('true', 'false'):
            continue
        if name in ('x', 'y') and _COORDINATE_CALL.match(text, match.end()):
            continue
        names.setdefault(name, {'ggb_name': name, 'ggb_type': by_label[name]['type'][:40] or 'unknown'})
    return {'expression': source, 'refs': list(names.values()),
            'value': None if unresolved else info['show_object']}
