"""Allocation of paint ranks for new document elements."""


def append_paint_order(data, before):
    """Append new elements in creation order when the original document uses ranks."""
    existing = before['elements']
    highest = max((el['paintOrder'] for el in existing.values() if 'paintOrder' in el), default=None)
    if highest is None:
        return
    for eid, elem in data['elements'].items():
        if eid not in existing:
            highest += 1
            elem['paintOrder'] = highest
