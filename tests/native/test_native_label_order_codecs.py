"""Contract tests for the portable document label sort key."""
import json
import random

from animageo.native.labels.order import _encode, _key


def test_solver_key_ignores_additive_record_fields_at_every_level():
    row = {
        'id': 'transport', 'text': '$P$', 'kind': 'Angle',
        'anchor': [0, 0], 'size': [0.2, 0.4], 'fontSizePx': 14, 'hintPx': None,
        'isPoint': False,
        'angle': {'range': 'minor', 'fittedMarker': {'right': True, 'labelRadiusPx': 14}},
        'manual': {'offsetPx': [0, 2]},
    }

    def key():
        return _key('P', None, row, None, {})

    expected = key()
    row.update(id='another-transport', debug={'ref': 'third-transport'})
    row['angle']['unused'] = 'another-transport'
    row['angle']['fittedMarker']['unused'] = 1
    row['manual']['unused'] = 'another-transport'
    assert key() == expected
    row['angle']['fittedMarker']['labelRadiusPx'] = 15
    assert key() != expected
    row['angle']['fittedMarker']['labelRadiusPx'] = 14
    row['manual']['autoPlaced'] = None
    assert key() != expected


def test_object_keys_cannot_be_confused_with_container_delimiters():
    assert _encode([{}, {'': None}]) != _encode([{'}{': None}])


def test_json_encoding_injective_on_generated_nested_values():
    rng = random.Random(431)
    strings = ['', '}{', 's', 'z', '\0', '\0\1', '\ue000', '\U00010000', '[]:{}', 'x']
    scalars = [None, False, True, 0, -1, 42, -2.5, 0.125, 1e-300, *strings]

    def value(depth):
        case = rng.randrange(3) if depth else 0
        if case == 0:
            return rng.choice(scalars)
        if case == 1:
            return [value(depth - 1) for _ in range(rng.randrange(5))]
        return {rng.choice(strings): value(depth - 1) for _ in range(rng.randrange(5))}

    seen = {}
    fixtures = ([{}, {'': None}], [{'}{': None}])
    for item in (*fixtures, *(value(4) for _ in range(4000))):
        canonical = json.dumps(item, sort_keys=True, ensure_ascii=False)
        encoded = _encode(item)
        assert seen.setdefault(encoded, canonical) == canonical
    assert len(seen) > 1600
