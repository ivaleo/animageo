"""Point locks are editor metadata. The construction and saved motion stay live."""
import pytest

from animageo import native
from tests.native.ggb_synth import command, element, point
from tests.native.test_native_ggb_inline import eid, imported
from tests.native.test_native_l3a4_timeline import _classic_at

FIXED = '<fixed val="true"/>'


def test_imported_point_lock_survives_round_trip_without_freezing_dependents_or_saved_keys():
    body = (point('A', 0., 0., extra=FIXED) + point('B', 4., 0., extra='<fixed val="false"/>')
            + command('Midpoint', ['A', 'B'], ['M']) + point('M', 2., 0., extra=FIXED)
            + element('numeric', 'k', extra='<value val="1"/>' + FIXED))
    doc, rows = imported(body)
    a, b, m, k = (eid(rows, name) for name in ('A', 'B', 'M', 'k'))
    assert all(rows[key]['category'] == 'editable' for key in rows)
    assert native.validate(doc) == []
    assert native.dump(native.load(native.dumps(doc))) == doc
    for key in (a, m):
        assert doc['appearance'][key]['locked'] is True
        assert doc['appearance'][key]['visible'] is True
    assert all('locked' not in doc['appearance'].get(key, {}) for key in (b, k))
    assert a in doc['inputs'] and m not in doc['inputs']
    assert native.evaluate(doc, inputs={b: {'kind': 'point', 'value': [6., 4.]}}).elements[m]['value'] == {
        'x': 3., 'y': 2.}

    keys = {'version': 2, 'keyframes': [
        {'t': 0., 'values': {a: [0., 0.]}},
        {'t': 1., 'values': {a: [2., 4.]}, 'easing': 'linear'}]}
    for t in (0., .5, 1.):
        expected = {'x': 2. + t, 'y': 2.*t}
        assert native.evaluate(doc, timeline=keys, t=t).elements[m]['value'] == pytest.approx(expected)
        scene, names = _classic_at(doc, native.timeline_to_bridge(doc, keys), t)
        assert scene.element(names.by_id[m]).data.coords.tolist() == pytest.approx(list(expected.values()))


def test_only_an_explicit_true_flag_locks_a_point_and_hidden_points_stay_hidden():
    doc, rows = imported(point('A', 1., 1., extra=FIXED, show=False)
                         + point('B', 2., 2., extra='<fixed/>') + point('C', 3., 3.))
    a = doc['appearance'][eid(rows, 'A')]
    assert a['locked'] is True and a['visible'] is False
    for name in ('B', 'C'):
        assert 'locked' not in doc['appearance'][eid(rows, name)]
