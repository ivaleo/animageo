"""Visibility depends on evaluated values and never on the drawing order."""
import copy
import math

import pytest

from animageo import native
from tests.native.conftest import DocBuilder, number_input, point_input


def condition(field='value', *, op='>=', limit=1, index=0):
    return {'cmp': op, 'args': [{'ref': index, 'field': field}, {'num': limit}]}


def rule(ast=None, refs=('n',)):
    return {'version': 1, 'ast': ast if ast is not None else condition(), 'refs': list(refs)}


def example(*, visible=True):
    b = DocBuilder(registry_version='1.17')
    b.free('A', 0., 0.).free('B', 2., 0.).segment('s', 'A', 'B').number('n', 0.)
    b.doc['appearance'] = {'A': {'visible': visible, 'showIf': rule()}}
    return b.doc


def test_show_if_does_not_hide_geometry_from_its_dependents():
    doc = example()
    assert native.min_registry_version(doc) == '1.17'
    restored = native.load(native.dumps(doc))
    assert native.dump(restored) == doc
    assert not native.validate(restored)
    for value in (0., 1., 2., -2.):
        states = native.evaluate(restored, inputs={'n': number_input(value)}).elements
        assert states['A']['visible'] is (value >= 1)
        assert states['A']['state'] == 'defined' and states['s']['value']['length'] == 2.
        assert 'visible' not in states['B']
    assert native.evaluate(example(visible=False), inputs={'n': number_input(2.)}).elements['A']['visible'] is False
    doc['operationRegistryVersion'] = '1.16'
    assert any(i.code == 'needs_newer_registry' and i.elementId == 'A' for i in native.validate(doc))


def test_self_and_mutual_references_use_geometry_and_do_not_create_cycles():
    doc = example()
    doc['appearance'] = {
        'A': {'showIf': rule({'and': [condition('x', op='=', limit=0),
                                      {'or': [condition('length', index=1), {'bool': False}]}]}, ('A', 's'))},
        's': {'showIf': rule({'not': [condition('y', op='!=', limit=0)]}, ('A',))}}
    assert native.validate(doc) == []
    assert native.closure(doc, ['s']) == ['s']
    for a, flags in [((0, 0), (True, True)), ((0, 2), (True, False)), ((1, 0), (False, True))]:
        states = native.evaluate(doc, inputs={'A': point_input(*a)}).elements
        assert tuple(states[x]['visible'] for x in ('A', 's')) == flags


def test_an_undefined_operand_hides_the_whole_condition_even_under_not_or_or():
    b = DocBuilder(registry_version='1.17')
    b.free('A', 1., 0.).free('O', 0., 0.).free('B', 0., 1.).angle('a', 'A', 'O', 'B')
    b.doc['appearance'] = {'O': {'showIf': rule({'or': [{'bool': True},
                                                     {'not': [condition('size', limit=1.)]}]}, ('a',))}}
    for pt, flag in [((0, 1), True), ((0, 0), False), ((-1, 0), True)]:
        states = native.evaluate(b.doc, inputs={'B': point_input(*pt)}).elements
        assert states['O']['visible'] is flag


def timeline():
    return {'version': 2, 'keyframes': [
        {'t': 0, 'values': {'n': 0.}, 'visible': {'A': True}},
        {'t': 1, 'values': {'n': 2.}, 'easing': 'linear'},
        {'t': 2, 'hide': ['A']}]}


def test_timeline_can_override_the_base_visibility_but_not_the_rule():
    doc = example(visible=False)
    for t, visible in [(0., False), (.25, False), (.5, True), (1., True), (2., False)]:
        ev = native.evaluate(doc, timeline=timeline(), t=t)
        assert ev.elements['A']['visible'] is ev.visible['A'] is visible
        assert native.sample_timeline(doc, timeline(), t)['visible']['A'] is visible
    ev = native.evaluate(doc, timeline=timeline(), t=0., inputs={'n': number_input(1.)})
    assert ev.elements['A']['visible'] is ev.visible['A'] is True


@pytest.mark.parametrize('bad', [
    None, [], {}, {'version': True, 'ast': {'bool': True}, 'refs': []},
    dict(rule(), version=2), dict(rule(), code='bad'), rule({'bool': 1}, ()),
    rule({'bool': True, 'x': 2}, ()), rule(condition('x')), rule(condition('value'), ('B',)),
    rule(refs=('absent',)), rule(condition(index=True)), rule(condition(index=-1)), rule(condition(index=1)),
    rule(condition(limit=math.inf)), rule(condition(limit=False)), rule(condition(op='==')),
    rule({'cmp': '>=', 'args': [{'num': 0}, {'num': 2}], 'unknown': 1}, ()),
    rule({'and': []}), rule({'not': [{'bool': False}, {'bool': False}]}),
    rule({'not': 'abc'}), rule({'cmp': [], 'args': []}), rule({'cmp': '=', 'args': [[], {}]}),
    rule({'cmp': '=', 'args': [{'ref': 0, 'field': []}, {'num': 1}]}),
    rule(refs=([],)), rule(refs=('n', 'n')), rule(refs=('n', 'A')), rule(refs=('n',)*257),
])
def test_bad_appearance_rules_are_rejected_on_load(bad):
    doc = example()
    doc['appearance']['A']['showIf'] = bad
    with pytest.raises(native.LoadError):
        native.load(doc)


def test_rule_budget_includes_operands_and_all_branches():
    doc = example()
    root = condition()
    for _ in range(30):
        root = {'not': [root]}
    doc['appearance']['A']['showIf'] = rule(root)
    native.load(doc)
    doc['appearance']['A']['showIf'] = rule({'not': [root]})
    with pytest.raises(native.LoadError):
        native.load(doc)
    root = {'bool': True}
    for _ in range(7):
        root = {'or': [root, copy.deepcopy(root)]}
    doc['appearance']['A']['showIf'] = rule({'not': [root]}, ())
    native.load(doc)
    doc['appearance']['A']['showIf'] = rule({'not': [{'not': [root]}]}, ())
    with pytest.raises(native.LoadError):
        native.load(doc)


def test_delete_and_redefine_drop_only_stale_visibility_rules():
    doc = example()
    doc['appearance']['B'] = {'showIf': rule(condition('length'), ('s',))}
    original = native.load(doc)
    gone = native.delete(original, ['n'])
    assert 'A' in gone.document.elements and gone.effects['removed']['showIf'] == ['A']
    assert gone.document.data['appearance']['A'] == {'visible': True}
    changed = native.redefine(original, 'op_s', {'op': 'line.by_points', 'args': doc['operations']['op_s']['args']},
                              slot_map={'segment': 'line'})
    assert changed.effects['removed']['showIf'] == ['B']
    assert 'showIf' not in changed.document.data['appearance']['B']
    assert not native.validate(changed.document)
    assert native.dump(original) == doc


def test_schema_has_a_closed_grammar_and_an_existing_target_is_required():
    from tests.native.conftest import read_json
    from tests.native.test_native_document import SCHEMA_PATH

    jsonschema = pytest.importorskip('jsonschema')
    validator = jsonschema.Draft202012Validator(read_json(SCHEMA_PATH))
    doc = example()
    assert validator.is_valid(doc)
    doc['appearance']['A']['showIf'] = rule({'script': 'unknown'})
    assert not validator.is_valid(doc)
    doc['appearance'] = {'missing': {'showIf': rule()}}
    with pytest.raises(native.LoadError):
        native.load(doc)


def test_excessive_nesting_is_a_load_error_before_generic_json_copy():
    doc = example()
    ast = {'bool': False}
    for _ in range(1500):
        ast = {'not': [ast]}
    doc['appearance']['A']['showIf'] = rule(ast, ())
    with pytest.raises(native.LoadError):
        native.load(doc)


def _threshold_scene():
    doc = example()
    doc['appearance'] = {'A': {'visible': True, 'label': {'mode': 'none'},
                               'showIf': rule(condition(op='>', limit=.5))},
                         's': {'visible': False}, 'B': {'visible': False}}
    track = {'version': 2, 'keyframes': [
        {'t': 0., 'values': {'n': .499999}},
        {'t': 1., 'values': {'n': .500001}, 'easing': 'linear'},
    ]}
    return doc, track


def test_close_values_can_cross_a_visibility_threshold_in_the_bridge():
    from animageo.style.resolver import resolve
    from tests.native.test_native_l3a4_timeline import _classic_at

    doc, track = _threshold_scene()
    bridge = native.timeline_to_bridge(doc, track)
    for t in (0., .25, .5, .75, 1.):
        wanted = t > .5
        assert native.evaluate(doc, timeline=track, t=t).visible['A'] is wanted
        classic, names = _classic_at(doc, bridge, t)
        assert resolve(None, classic.element(names.by_id['A']), 'visible') is wanted


def test_native_close_points_and_parameters_are_not_rounded_to_a_hold():
    from animageo.keyframes import KeyframeSequence
    from animageo.native.kernel.bridge import build_construction

    b = DocBuilder(registry_version='1.17')
    b.free('A', .5, 0.).free('B', 1., 0.).segment('s', 'A', 'B').on_path('P', 's', .5)
    keys = {'version': 2, 'keyframes': [
        {'t': t, 'values': {'P': {'tparam': x}, 'A': [x, 0.]}}
        for t, x in [(0., .499999), (1., .500001), (2., .500001)]]}
    classic, names = build_construction(b.doc)
    seq = KeyframeSequence.from_json(native.timeline_to_bridge(b.doc, keys), classic)
    assert {i.name for i in seq.intervals[0].interpolators} == {names.by_id[e] for e in ('P', 'A')}
    assert not seq.intervals[1].interpolators


@pytest.mark.manim
def test_tiny_slider_motion_still_changes_the_svg_and_video(tmp_path):
    pytest.importorskip('manim')
    from tests.native.test_native_frame_equals_video import _video_frames

    doc, track = _threshold_scene()
    for t in (.25, .75):
        report = native.render(doc, fmt='svg', out=tmp_path / 'threshold.svg', timeline=track, t=t).report
        assert report['elements']['A']['visible'] is (t > .5)
    frames, _, times = _video_frames(doc, track, {2, 8})
    assert times[2] < .5 < times[8]
    assert frames[2][:, :, :3].min() == 255
    assert frames[8][:, :, :3].min() < 200
