"""Validate and evaluate the closed visibility grammar of registry 1.17."""
from __future__ import annotations

import math
import operator

MAX_DEPTH = 32
MAX_NODES = 256
MAX_REFS = 256
COMPARISONS = {'<': operator.lt, '<=': operator.le, '>': operator.gt, '>=': operator.ge,
               '=': operator.eq, '!=': operator.ne}
FIELDS = {'x': 'point', 'y': 'point', 'value': 'number', 'length': 'segment',
          'area': 'polygon', 'size': 'angle'}


def finite_number(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def rule_problem(rule, elements):
    """Check the entire tree and all reference types, including inactive arms."""
    if (not isinstance(rule, dict) or rule.keys() != {'version', 'ast', 'refs'}
            or type(rule['version']) is not int or rule['version'] != 1):
        return 'expected a version 1 rule with ast and refs'
    refs = rule['refs']
    if (not isinstance(refs, list) or len(refs) > MAX_REFS
            or not all(isinstance(e, str) and isinstance(elements.get(e), dict) for e in refs)
            or len(set(refs)) != len(refs)):
        return 'refs must list up to 256 distinct existing element IDs'
    pending = [(rule['ast'], 1, False)]
    count = 0
    used = set()
    while pending:
        node, depth, operand = pending.pop()
        count += 1
        if count > MAX_NODES or depth > MAX_DEPTH:
            return 'a visibility rule is limited to 256 nodes and 32 levels'
        if not isinstance(node, dict):
            return 'expected a visibility node'
        if operand:
            if node.keys() == {'num'} and finite_number(node['num']):
                continue
            if node.keys() != {'ref', 'field'}:
                return 'expected a finite number or a reference and field'
            index, field = node['ref'], node['field']
            if type(index) is not int or not 0 <= index < len(refs):
                return 'invalid reference index'
            if (not isinstance(field, str) or field not in FIELDS
                    or elements[refs[index]].get('type') != FIELDS[field]):
                return 'reference field does not match its element type'
            used.add(index)
            continue
        if node.keys() == {'bool'} and isinstance(node['bool'], bool):
            continue
        compare = node.keys() == {'cmp', 'args'}
        if compare and isinstance(node['cmp'], str) and node['cmp'] in COMPARISONS:
            children, size = node['args'], 2
        elif len(node) == 1 and next(iter(node)) in ('not', 'and', 'or'):
            children, size = next(iter(node.values())), 1 if 'not' in node else 2
        else:
            return 'expected a Boolean constant, comparison or logical operator'
        if not isinstance(children, list) or len(children) != size:
            return 'wrong number of arguments in visibility rule'
        pending.extend((child, depth + 1, compare) for child in children)
    if len(used) != len(refs):
        return 'unused visibility reference'


def matches(rule, values):
    """Read only geometry. A missing operand invalidates even a negated test."""
    refs = rule['refs']
    if any(values.get(e) is None for e in refs):
        return False

    def operand(node):
        if 'num' in node:
            return node['num']
        return values[refs[node['ref']]][node['field']]

    def visit(node):
        if 'bool' in node:
            return node['bool']
        if 'cmp' in node:
            a, b = node['args']
            return COMPARISONS[node['cmp']](operand(a), operand(b))
        if 'not' in node:
            return not visit(node['not'][0])
        if 'and' in node:
            a, b = node['and']
            return visit(a) and visit(b)
        a, b = node['or']
        return visit(a) or visit(b)

    return visit(rule['ast'])


def rules_of(doc):
    appearance = doc.data.get('appearance') or {}
    return {e: entry['showIf'] for e, entry in appearance.items()
            if isinstance(entry, dict) and 'showIf' in entry}


def apply_rules(doc, states, visible=None):
    """Annotate conditional elements after geometry and any timeline override."""
    rules = rules_of(doc)
    if not rules:
        return
    values = {e: states[e].get('value') for rule in rules.values() for e in rule['refs']}
    for e, rule in rules.items():
        base = visible[e] if visible is not None else doc.data['appearance'][e].get('visible') is not False
        flag = base and matches(rule, values)
        states[e]['visible'] = flag
        if visible is not None:
            visible[e] = flag
