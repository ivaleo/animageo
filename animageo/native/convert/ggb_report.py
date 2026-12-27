"""Classify saved controls and index the report's visibility references."""
from __future__ import annotations


def classify_controls(entries):
    """UI becomes report-only only if no untransferred dependency needs it."""
    required = {n for e in entries if e['category'] != 'ink' for n in e['depends_on']}
    for entry in entries:
        condition = entry.get('visibility_condition')
        if condition is not None and (condition['value'] is None or
                                      entry['category'] not in ('editable', 'differs', 'ink')):
            required.update(ref['ggb_name'] for ref in condition['refs'])
    for entry in entries:
        info = entry['info']
        if (entry['category'] == 'unsupported' and not info.get('command') and entry['name'] not in required
                and (info['type'] == 'button' or (info['type'] == 'boolean' and 'boolean_value' in info))):
            entry.update(category='interactive', reason=None, detail=None)


def interactivity_of(elements, dropped, document=None):
    """Return the lost kinds of interactivity in stable order."""
    kinds = {e['ggb_type'] for e in elements if e['category'] == 'interactive' and 'control' not in e}
    appearance = (document or {}).get('appearance', {})
    lost_conditions = (e for e in elements if e.get('visibility_condition', {}).get('value') is not None
                       and not any('showIf' in appearance.get(eid, {}) for eid in e['native_ids']))
    flags = [
        ('checkbox', 'boolean' in kinds),
        ('button', 'button' in kinds),
        ('condition', any(lost_conditions)),
        ('script', 'script' in dropped),
        ('animation', 'animation' in dropped),
    ]
    return [kind for kind, present in flags if present]


def boolean_dependents_of(elements):
    """Reverse index in report order, including report-only targets."""
    dependents = {}
    for e in elements:
        for ref in e.get('visibility_condition', {}).get('refs', ()):
            if ref['ggb_type'] == 'boolean':
                dependents.setdefault(ref['ggb_name'], []).append(
                    {'ggb_name': e['ggb_name'], 'native_ids': e['native_ids']})
    return dependents
