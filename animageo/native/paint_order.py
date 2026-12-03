"""Allocation of paint ranks for new document elements."""

from math import inf

MAX_PAINT_ORDER = 2**53 - 1
PAINT_ORDER_REQUIREMENT = f'paintOrder must be an integer from 0 to {MAX_PAINT_ORDER}'


def valid_paint_order(value):
    return type(value) is int and 0 <= value <= MAX_PAINT_ORDER


def append_paint_order(data, before, *, source_ranks=None):
    """Append new elements to the paint order of an already ranked document.

    A copy can supply ``{new_element_id: effective_source_rank}``. Equal or
    absent source ranks keep creation order, with absent ranks sorted last.
    """
    existing = before['elements']
    highest = max((el['paintOrder'] for el in existing.values() if 'paintOrder' in el), default=None)
    if highest is None:
        return
    elements = data['elements']
    new = [eid for eid in elements if eid not in existing]
    if not new:
        return
    if highest + len(new) > MAX_PAINT_ORDER:
        raise ValueError(f'paintOrder exhausted: {len(new)} new elements would exceed {MAX_PAINT_ORDER}')
    if source_ranks is not None:
        new.sort(key=lambda eid: source_ranks.get(eid, inf))
    for rank, eid in enumerate(new, highest + 1):
        elements[eid]['paintOrder'] = rank
