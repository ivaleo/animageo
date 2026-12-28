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


@pytest.mark.parametrize('command_name,source_type,arguments,extra', [
    ('Circle', 'conic', ['O', 'A'], '<matrix A0="1" A1="1" A2="-4" A3="0" A4="0" A5="0"/>'),
    ('CircleArc', 'conicpart', ['O', 'A', 'B'], '<matrix A0="1" A1="1" A2="-4" A3="0" A4="0" A5="0"/>'),
    ('CircleSector', 'conicpart', ['O', 'A', 'B'], '<matrix A0="1" A1="1" A2="-4" A3="0" A4="0" A5="0"/>'),
    ('Line', 'line', ['O', 'A'], '<coords x="0" y="2" z="0"/>'),
    ('Segment', 'segment', ['O', 'A'], '<coords x="0" y="2" z="0"/>'),
    ('Ray', 'ray', ['O', 'A'], '<coords x="0" y="2" z="0"/>'),
    ('Vector', 'vector', ['O', 'A'], '<coords x="2" y="0" z="0"/>'),
    ('Polygon', 'polygon', ['O', 'A', 'B'], ''),
])
def test_a_locked_figure_retains_moving_anchors(command_name, source_type, arguments, extra):
    sides = ['s', 'u', 'v'] if source_type == 'polygon' else []
    body = (point('O', 0., 0.) + point('A', 2., 0.) + point('B', 0., 2.)
            + command(command_name, arguments, ['f'] + sides)
            + element(source_type, 'f', extra=extra + FIXED)
            + ''.join(element('segment', name) for name in sides))
    doc, rows = imported(body)
    figure = eid(rows, 'f')
    assert rows['f']['category'] == 'editable'
    assert doc['appearance'][figure]['locked'] is True
    assert all('locked' not in doc['appearance'].get(eid(rows, name), {}) for name in arguments + sides)
    before = native.evaluate(doc).elements[figure]
    after = native.evaluate(doc, inputs={eid(rows, 'A'): {'kind': 'point', 'value': [3., 1.]}}).elements[figure]
    assert before['state'] == after['state'] == 'defined'
    assert before['value'] != after['value']
    assert native.dump(native.load(native.dumps(doc))) == doc
