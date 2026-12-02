"""Evaluate saved GGB show conditions without executing source expressions."""
from __future__ import annotations

import math
import operator
import re

from .ggb import ggb_value
from .ggb_expr import MAX_CHARS, _NAME, _NUMBER, _Reader, _tokens, strip_strings

_COMPARISONS = {'<': operator.lt, '<=': operator.le, '>': operator.gt, '>=': operator.ge,
                '=': operator.eq, '!=': operator.ne}
_REFERENCE_TOKEN = re.compile(rf'(?:{_NUMBER.pattern})|({_NAME.pattern})')
_COORDINATE_CALL = re.compile(r'\s*\(')


class _Condition(_Reader):
    def __init__(self, source, by_label, point_of):
        super().__init__(_tokens(source, visibility=True), {})
        self.by_label = by_label
        self.point_of = point_of

    @staticmethod
    def boolean(value):
        if not isinstance(value, bool):
            raise ValueError('expected a Boolean')
        return value

    def read(self):
        value = self.disjunction()
        if self.peek()[0] is not None:
            raise ValueError('extra tokens in condition')
        return self.boolean(value)

    def disjunction(self):
        value = self.conjunction()
        while self.is_op('||'):
            self.take()
            other = self.conjunction()
            value = self.boolean(value) | self.boolean(other)
        return value

    def conjunction(self):
        value = self.negation()
        while self.is_op('&&'):
            self.take()
            other = self.negation()
            value = self.boolean(value) & self.boolean(other)
        return value

    def negation(self):
        if not self.is_op('!'):
            return self.comparison()
        self.take()
        self.deeper()
        value = not self.boolean(self.negation())
        self.depth -= 1
        return value

    def comparison(self):
        left = self.atom()
        result = True
        compared = False
        while self.is_op(*_COMPARISONS):
            op = self.take()[1]
            right = self.atom()
            if isinstance(left, bool) or isinstance(right, bool):
                raise ValueError('expected numbers in comparison')
            result &= _COMPARISONS[op](left, right)
            left, compared = right, True
        return result if compared else left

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
            value = token
            if self.peek()[0] == 'deg':
                self.take()
                value = math.radians(value)
        elif kind == 'name':
            value = self.named(token)
        else:
            raise ValueError('expected a saved value')
        if isinstance(value, bool):
            if sign is not None:
                raise ValueError('expected a number after sign')
            return value
        if not math.isfinite(value):
            raise ValueError('non-finite operand')
        return -value if sign == '-' else value

    def named(self, name):
        if name in ('x', 'y') and self.is_op('('):
            self.take()
            kind, label = self.take()
            self.expect(')')
            point = self.point_of(label) if kind == 'name' else None
            if point is None or not all(math.isfinite(x) for x in point):
                raise ValueError('no saved point coordinates')
            return point[name == 'y']
        if name in ('true', 'false'):
            return name == 'true'
        info = self.by_label.get(name, {})
        if info.get('type') == 'boolean' and info.get('boolean_value') is not None:
            return info['boolean_value']
        saved = ggb_value(info, self.point_of)
        value = saved.get('value') if saved else None
        if value is not None:
            kind = saved['kind']
            if kind in ('number', 'angle'):
                return value
            if kind == 'segment':
                return math.dist(*value)
            if kind == 'polygon':
                return abs(sum(p[0]*q[1] - p[1]*q[0] for p, q in zip(value, value[1:] + value[:1]))) / 2
        raise ValueError('no saved Boolean or numeric value')


def resolve_visibility(infos, by_label, point_of):
    """Update visibility only when the complete saved condition is supported."""
    unresolved = {}
    for info in infos:
        if 'condition' not in info:
            continue
        source = info['condition']
        try:
            if len(source) > MAX_CHARS:
                raise ValueError('condition too long')
            info['show_object'] = _Condition(source, by_label, point_of).read()
        except (ValueError, OverflowError):
            unresolved[info['label']] = f'Условие показа не вычислено: {source[:460]!r}'[:500]
    return unresolved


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
