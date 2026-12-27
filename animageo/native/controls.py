"""Control metadata belongs to a free native numeric input."""
from __future__ import annotations


def control_problem(data, eid, control):
    if not isinstance(control, dict) or control != {'kind': 'checkbox'}:
        return 'expected a checkbox control'
    elements = data.get('elements')
    element = elements.get(eid) if isinstance(elements, dict) else None
    producer = element.get('producer') if isinstance(element, dict) else None
    oid = producer.get('operationId') if isinstance(producer, dict) else None
    ops = data.get('operations')
    op = ops.get(oid) if isinstance(oid, str) and isinstance(ops, dict) else None
    if (not isinstance(op, dict) or element.get('type') != 'number' or op.get('op') != 'number.free'
            or producer.get('slot') != 'number'
            or op.get('outputs') != [{'slot': 'number', 'elementId': eid}]):
        return 'a checkbox needs a free number'
    if op.get('args') != {k: {'kind': 'number', 'value': v} for k, v in (('min', 0), ('max', 1), ('step', 1))}:
        return 'a checkbox needs min 0, max 1 and step 1'


def checkbox_ids(doc):
    return {eid for eid, entry in (doc.data.get('appearance') or {}).items()
            if isinstance(entry, dict) and entry.get('control') == {'kind': 'checkbox'}}
