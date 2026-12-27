"""Resolve named slider limits on the same graph as the construction."""
from __future__ import annotations


def read_bounds(info, by_label, norm):
    """Read literals and exact numeric/angle labels only.

    Invalid or unsupported ranges keep the existing import warning and
    the saved free number. A linked bound is a dependency, even when it
    appears later in the source.
    """
    if info.get('command') or info['type'] not in ('numeric', 'angle'):
        return {}
    slider = info.get('slider') or {}
    if 'step' in slider and (slider['step'] is None or slider['step'] <= 0):
        return {}
    refs = {}
    for slot in ('min', 'max'):
        if slot in slider and slider[slot] is None:
            label = info['slider_raw'][slot].strip()
            if by_label.get(label, {}).get('type') not in ('numeric', 'angle'):
                return {}
            refs[slot] = norm[label]
    return refs


def bound_arguments(builder, rec, refs):
    """Use a number directly or take the size of a constructed angle."""
    from .ggb_inline import argument_helper
    ids = {slot: builder.element_of.get(label) for slot, label in refs.items()}
    if any(eid is None or builder.doc['elements'][eid]['type'] not in ('number', 'angle')
           for eid in ids.values()):
        return None
    out = {}
    for slot, eid in ids.items():
        arg = {'kind': 'ref', 'elementId': eid}
        if builder.doc['elements'][eid]['type'] == 'angle':
            arg = argument_helper(builder, rec, 'slider/' + slot, 'measure.angle', {'angle': arg}, 'number')
        out[slot] = arg
    return out
