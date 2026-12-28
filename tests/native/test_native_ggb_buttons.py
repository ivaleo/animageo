"""A finite action grammar for GeoGebra buttons. No script is retained."""
import copy
import json
from xml.sax.saxutils import quoteattr

import pytest

from animageo import native
from animageo.native.convert import report_problems
from tests.native.conftest import number_input
from tests.native.ggb_synth import element, expression, ggb_bytes
from tests.native.test_native_ggb_bounded import slider
from tests.native.test_native_ggb_inline import eid
from tests.native.test_native_ggb_live_visibility import checkbox, governed, live
from tests.native.test_native_l5_ggb import _by_name, _import


def button(name='next', script='SetValue(step, Min(step + 1, 5))', label='Next', *,
           show=True, extra='', attrs=''):
    caption = f'<caption val={quoteattr(label)}/>' if label is not None else ''
    return element('button', name, show=show, extra=caption + f'<ggbscript val={quoteattr(script)} {attrs}/>' + extra)


def count():
    return element('numeric', 'step', show=False, extra='<value val="2"/><slider min="0" max="8"/>')


def body():
    return (button() + button('back', 'SetValue(step, Max(step - 1, 0))', 'Back') + count()
            + button('reset', 'SetValue(step, 0)', None) + governed('P', 'step ≥ 3'))


def test_visible_buttons_attach_to_a_hidden_free_number_and_keep_their_own_caps():
    doc, report, rows = live(body())
    target = eid(rows, 'step')
    appearance = doc['appearance'][target]
    assert appearance['visible'] is False
    assert appearance['control'] == {'kind': 'buttons', 'buttons': [
        {'name': 'next', 'label': 'Next', 'action': {'kind': 'add', 'value': 1., 'max': 5.}},
        {'name': 'back', 'label': 'Back', 'action': {'kind': 'add', 'value': -1., 'min': 0.}},
        {'name': 'reset', 'label': 'reset', 'action': {'kind': 'set', 'value': 0.}}]}
    for name in ('next', 'back', 'reset'):
        assert rows[name]['control'] == {'kind': 'button', 'target': target}
        assert rows[name]['category'] == 'interactive' and rows[name]['native_ids'] == []
    assert report['summary']['interactive'] == 3 and 'interactivity' not in report
    assert not any(d['kind'] == 'script' for d in report['dropped'])
    assert 'SetValue' not in json.dumps([doc, report])
    assert native.min_registry_version(doc) == '1.17'
    restored = native.load(native.dumps(doc))
    assert native.dump(restored) == doc
    # Import itself leaves the value untouched.
    assert restored.inputs[target] == number_input(2.)
    assert native.evaluate(restored).elements[eid(rows, 'P')]['visible'] is False
    assert native.evaluate(restored, inputs={target: number_input(3.)}).elements[eid(rows, 'P')]['visible'] is True
    old, old_report = _import(ggb_bytes(body()))
    assert 'control' not in old['appearance'][target] and 'control' not in _by_name(old_report)['next']
    assert old_report['interactivity'] == ['button', 'condition', 'script']


@pytest.mark.parametrize('script, action', [
    ('SetValue(step, -1.25)', {'kind': 'set', 'value': -1.25}),
    ('SetValue(step, step + 2)', {'kind': 'add', 'value': 2.}),
    ('SetValue ( step , Max ( step − 0.5, -3 ))', {'kind': 'add', 'value': -.5, 'min': -3.}),
])
def test_bounded_targets_and_plain_text_labels(script, action):
    doc, report, rows = live(slider('step', 1., 'min="0" max="hi"')
                             + element('numeric', 'hi', extra='<value val="3"/>')
                             + button(script=script, label='A & B'))
    target = eid(rows, 'step')
    assert doc['appearance'][target]['control']['buttons'] == [{'name': 'next', 'label': 'A & B', 'action': action}]
    assert 'interactivity' not in report


@pytest.mark.parametrize('script', [
    'SetValue(step, 0); SetValue(step, 1)', 'SetValue(step, 1)\nSetValue(step, 2)',
    'SetValue[step, 1]', 'SetValue(step, Min(other + 1, 5))', 'SetValue(step, 0) trailing',
    'SetValue(step, step * 2)', 'SetValue(step, NaN)', 'SetValue(step, 1E9999)',
    'SetValue(step, Min(step + 1, other))', 'SetValue(step, RunClickScript(other))',
    'SetValue(step, random())', 'SetValue(other, 1)', 'SetValue(step, true)', 'SetValue(step, 1 + 2)',
    'SetValue(step, ' + '0'*1000 + ')', 'SetValue(step, 3) // comment',
])
def test_an_unknown_action_is_never_partially_recovered(script):
    doc, report, rows = live(count() + button(script=script))
    assert 'control' not in doc['appearance'][eid(rows, 'step')]
    assert 'control' not in rows['next']
    assert report['interactivity'] == ['button', 'script']
    assert {'kind': 'script', 'count': 1, 'names': ['next']} in report['dropped']
    assert any(w['code'] == 'button_action_dropped' for w in report['warnings'])
    assert 'SetValue' not in json.dumps([doc, report])


@pytest.mark.parametrize('options', [
    {'show': False}, {'extra': '<condition showObject="step ≥ 1"/>'},
    {'extra': '<condition showObject="unknown"/>'}, {'extra': '<javascript val="unknown()"/>'},
    {'extra': '<ggbscript val="SetValue(step, 1)"/>'}, {'attrs': 'onUpdate="unknown()"'},
    {'extra': '<ggbscript val=""/>'}, {'extra': '<ggbscript onUpdate=""/>'},
    {'attrs': 'onUpdate=""'}, {'script': ''},
    {'label': 'A'*201}, {'label': 'unsafe\u202Elabel'},
])
def test_ambiguity_or_extra_handlers_keep_the_original_loss_diagnostics(options):
    doc, report, rows = live(count() + button(**options))
    assert not rows['next'].get('control')
    assert not doc['appearance'][eid(rows, 'step')].get('control')
    assert 'button' in report['interactivity'] and 'script' in report['interactivity']
    if 'condition' in options.get('extra', ''):
        assert any(w['code'] == 'conditional_visibility_dropped' for w in report['warnings'])


@pytest.mark.parametrize('target', [
    checkbox('step'), expression('step', 'a + 1', 'numeric') + count() + element('numeric', 'a', extra='<value val="1"/>'),
    element('numeric', 'step', extra='<value val="2"/><ggbscript val=""/>'),
    element('numeric', 'step', extra='<value val="2"/><javascript val="run()"/>')])
def test_targets_must_be_unambiguous_independent_numbers(target):
    _, report, rows = live(target + button())
    assert 'control' not in rows['next'] and 'script' in report['interactivity']


def test_transferred_and_refused_buttons_are_accounted_for_separately():
    doc, report, rows = live(count() + button() + button('other', 'unknown()'))
    assert 'control' in rows['next'] and 'control' not in rows['other']
    assert report['interactivity'] == ['button', 'script']
    assert {'kind': 'script', 'count': 1, 'names': ['other']} in report['dropped']
    rows['next']['control']['target'] = 'missing'
    assert report_problems(report, doc)


def test_button_count_is_bounded_per_input():
    doc, report, rows = live(count() + ''.join(button(f'b{i}') for i in range(65)))
    target = eid(rows, 'step')
    assert len(doc['appearance'][target]['control']['buttons']) == 64
    assert 'control' not in rows['b64'] and 'button' in report['interactivity']


@pytest.mark.parametrize('change', [
    {'kind': 'call'}, {'value': False}, {'value': 10**400}, {'value': '1'},
    {'min': 9., 'max': 2.}, {'script': 'anything'}, {'min': None},
])
def test_control_actions_are_checked_when_loading_hand_written_documents(change):
    doc, _, rows = live(body())
    target = eid(rows, 'step')
    items = doc['appearance'][target]['control']['buttons']
    items[0]['action'].update(change)
    with pytest.raises(native.LoadError):
        native.load(doc)


@pytest.mark.parametrize('change', ['empty', 'duplicate', 'wrong_owner', 'label', 'extra'])
def test_invalid_button_groups_are_rejected(change):
    doc, _, rows = live(body())
    target = eid(rows, 'step')
    control = doc['appearance'][target]['control']
    items = control['buttons']
    if change == 'empty':
        items.clear()
    elif change == 'duplicate':
        items.append(copy.deepcopy(items[0]))
    elif change == 'wrong_owner':
        doc['appearance'][eid(rows, 'P')]['control'] = control
    elif change == 'label':
        items[0]['label'] = 'bad\nlabel'
    else:
        control['extra'] = True
    with pytest.raises(native.LoadError):
        native.load(doc)


def test_the_report_cannot_omit_an_attached_button_or_hide_an_invalid_action():
    doc, report, rows = live(body())
    target = eid(rows, 'step')
    other = copy.deepcopy(report)
    del _by_name(other)['next']['control']
    assert report_problems(other, doc)
    doc['appearance'][target]['control']['buttons'][0]['action']['kind'] = 'not-an-action'
    assert report_problems(report, doc)


def test_enabling_controls_requires_a_boolean_option():
    with pytest.raises(ValueError, match='live_controls'):
        _import(ggb_bytes(body()), live_controls='false')
