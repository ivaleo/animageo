"""Drawing order of the GeoGebra 2D Geometry and Classic apps."""
from collections import defaultdict


# GeoGebra's GeoClass drawing priorities by XML name, not native value type.
# Angle and Numeric have a separate priority for independent objects.
_PRIORITY = {
    'axis': 10, 'boolean': 20, 'image': 20, 'list': 40, 'polygon': 50,
    'polyline': 51, 'implicitpoly': 60, 'conic': 70, 'conicpart': 70,
    'angle': 80, 'numeric': 80, 'function': 90, 'curvecartesian': 90,
    'line': 100, 'functionnvar': 102, 'ray': 110, 'segment': 110, 'vector': 120,
    'locus': 130, 'point': 140, 'turtle': 140, 'text': 150, 'formula': 150,
    'button': 155, 'textfield': 155, 'penstroke': 160,
}


def _priority(info):
    kind = info['type'].lower()
    if kind in ('angle', 'numeric') and 'command' not in info:
        return 130
    return _PRIORITY.get(kind)


def apply_ggb_paint_order(doc, entries):
    """Write a dense source paint order; place hidden helpers by their owner."""
    elements = doc['elements']
    layers = defaultdict(list)
    direct = set()
    owners = {}
    for entry in entries:
        info = entry['info']
        rank = _priority(info)
        for eid in entry['native_ids']:
            if eid not in elements or eid in direct:
                continue
            direct.add(eid)
            operation = elements[eid]['producer']['operationId']
            owners.setdefault(operation, eid)
            layers[info.get('layer', 0)].append((info['paint_position'], rank, eid))

    helpers = defaultdict(list)
    for eid, elem in elements.items():
        if eid not in direct:
            owner = owners.get((elem.get('origin') or {}).get('source'))
            helpers[owner].append(eid)

    ordered = []
    for layer in sorted(layers):
        source = sorted(layers[layer], key=lambda row: row[0])
        known = iter(sorted((row for row in source if row[1] is not None),
                            key=lambda row: (row[1], row[0])))
        # Without a known class there is no priority to assign. Leave such
        # objects in their construction positions within the source layer.
        for row in source:
            eid = (next(known) if row[1] is not None else row)[2]
            ordered.append(eid)
            ordered.extend(helpers.get(eid, ()))
    ordered.extend(helpers.get(None, ()))
    for rank, eid in enumerate(ordered):
        elements[eid]['paintOrder'] = rank
