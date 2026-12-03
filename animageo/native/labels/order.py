"""ID-free ordering at the document → classic label-task boundary."""
from __future__ import annotations

import struct


def bind_label_order(construction, names, doc):
    """Attach document metadata without changing bridge names or construction order."""
    construction._native_label_order = {
        names.by_id[eid]: (el.get('displayName') or '', el.get('paintOrder'))
        for eid, el in doc.elements.items()
    }


def _string(value: str) -> str:
    # Preserve code-point order, including for prefixes and embedded NUL.
    return value.replace('\0', '\0\1') + '\0\0'


def _number(value: float) -> str:
    # Sortable binary64. No decimal rounding (nearby anchors are distinct).
    bits, = struct.unpack('>Q', struct.pack('>d', value or 0.0))
    sign = 1 << 63
    return f'{bits ^ ((1 << 64) - 1 if bits & sign else sign):016x}'


def _encode(value) -> str:
    if value is None:
        return 'z'
    if isinstance(value, bool):
        return 't' if value else 'f'
    if isinstance(value, (int, float)):
        return 'n' + _number(value)
    if isinstance(value, str):
        return 's' + _string(value)
    if isinstance(value, list):
        return '[' + ''.join(map(_encode, value)) + ']'
    return '{' + ''.join(_string(k) + _encode(value[k]) for k in sorted(value)) + '}'


def _key(display_name, paint_order, label, render_spot, paint):
    rest = {k: v for k, v in label.items() if k not in ('id', 'sortKey', 'text', 'kind', 'anchor')}
    return (_string(display_name) + ('~' if paint_order is None else f'{paint_order:014x}')
            + _string(label['text']) + _string(label['kind']) + _encode(label['anchor'])
            + _encode(render_spot) + _encode(paint) + _encode(rest))


def order_native_task(task, metadata, presentation):
    """Order native task inputs only. IDs are still carried for correspondence."""
    for row in task['labels']:
        name, rank = metadata.get(row['id'], (row['id'], None))
        spot, paint = presentation(row['id'])
        row['sortKey'] = _key(name, rank, row, spot, paint)
    # Stable ties retain the producer/slot sequence, which does not use
    # element IDs for a well-formed construction.
    task['labels'].sort(key=lambda row: row['sortKey'])
    # Some geometry costs add floats in traversal order. Also, a point hint
    # can select the first representative of near-coincident segment ends.
    for field in ('obstacles', 'figureGeometry'):
        for rows in task[field].values():
            rows.sort()
