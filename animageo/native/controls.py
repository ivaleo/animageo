"""Control metadata belongs to a free native numeric input."""
from __future__ import annotations

import unicodedata

from .visibility import finite_number

MAX_BUTTONS = 64
MAX_TEXT = 200


def _plain(text):
    return (isinstance(text, str) and 1 <= len(text) <= MAX_TEXT and bool(text.strip())
            and not any(unicodedata.category(ch) in ('Cc', 'Cf', 'Cs', 'Zl', 'Zp') for ch in text))


def _action_problem(action):
    if (not isinstance(action, dict) or not {'kind', 'value'} <= action.keys() <= {'kind', 'value', 'min', 'max'}
            or action['kind'] not in ('add', 'set')):
        return 'expected a set or add action with optional min and max'
    if not all(finite_number(action[k]) for k in ('value', 'min', 'max') if k in action):
        return 'button arguments must be finite numbers'
    if 'min' in action and 'max' in action and action['min'] > action['max']:
        return 'button minimum exceeds its maximum'


def _buttons_problem(buttons):
    if not isinstance(buttons, list) or not 1 <= len(buttons) <= MAX_BUTTONS:
        return 'expected between 1 and 64 buttons'
    names = set()
    for button in buttons:
        if (not isinstance(button, dict) or button.keys() != {'name', 'label', 'action'}
                or not _plain(button['name']) or not _plain(button['label'])):
            return 'expected a plain button name and label and an action'
        if button['name'] in names:
            return 'duplicate button name'
        names.add(button['name'])
        if problem := _action_problem(button['action']):
            return problem


def control_problem(data, eid, control):
    elements = data.get('elements')
    element = elements.get(eid) if isinstance(elements, dict) else None
    producer = element.get('producer') if isinstance(element, dict) else None
    oid = producer.get('operationId') if isinstance(producer, dict) else None
    ops = data.get('operations')
    op = ops.get(oid) if isinstance(oid, str) and isinstance(ops, dict) else None
    if (not isinstance(op, dict) or element.get('type') != 'number'
            or op.get('op') not in ('number.free', 'number.bounded') or producer.get('slot') != 'number'
            or op.get('outputs') != [{'slot': 'number', 'elementId': eid}]):
        return 'a control needs a free number'
    if isinstance(control, dict) and control.keys() == {'kind', 'buttons'} and control['kind'] == 'buttons':
        return _buttons_problem(control['buttons'])
    if control != {'kind': 'checkbox'}:
        return 'expected a checkbox or a button group'
    limits = {k: {'kind': 'number', 'value': v} for k, v in (('min', 0), ('max', 1), ('step', 1))}
    if op['op'] != 'number.free' or op.get('args') != limits:
        return 'a checkbox needs min 0, max 1 and step 1'


def checkbox_ids(doc):
    return {eid for eid, entry in (doc.data.get('appearance') or {}).items()
            if isinstance(entry, dict) and entry.get('control') == {'kind': 'checkbox'}}
