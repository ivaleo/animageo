"""The report distinguishes a verified XML slot from a unique motion history."""
import pytest

from animageo import native
from tests.native.ggb_synth import command, ggb_bytes, point
from tests.native.test_native_ggb_degenerate import coords, indexed_body, two_circles_body
from tests.native.test_native_ggb_known_intersection import cc_body, lc_body
from tests.native.test_native_ggb_output_slots import segment_circle_body, slots, undefined
from tests.native.test_native_l5_ggb import NS, _check


def read(body):
    doc, report = native.from_ggb(ggb_bytes(body), id_namespace=NS)
    _check(doc, report)
    notices = [w for w in report['warnings'] if w['code'] == 'intersection_branch_ambiguous']
    assert len(notices) == len({w['ggb_name'] for w in notices})
    return doc, {e['ggb_name']: e for e in report['elements']}, {w['ggb_name']: w['detail'] for w in notices}


@pytest.mark.parametrize('reverse', [False, True])
def test_a_single_admissible_named_output_keeps_the_xml_assignment_and_reports_the_alternative(reverse):
    args = ['k', 's'] if reverse else ['s', 'k']
    body = (segment_circle_body() + command('Intersect', args, ['U', 'P'])
            + undefined('U') + point('P', 2., 0.))
    doc, items, warnings = read(body)
    assert slots(doc, items, 'U', 'P') == ['first', 'second']
    assert set(warnings) == {'U', 'P'}
    for name in ('U', 'P'):
        assert items[name]['category'] == 'editable' and items[name]['value_check'] == 'passed'
        assert 'first' in warnings[name] and 'second' in warnings[name]


def test_two_filtered_roots_leave_the_future_names_unresolved():
    body = (segment_circle_body().replace(point('B', 3., 0.), point('B', 1., 0.))
            + command('Intersect', ['s', 'k'], ['P', 'Q']) + undefined('P') + undefined('Q'))
    doc, items, warnings = read(body)
    assert slots(doc, items, 'P', 'Q') == ['first', 'second']
    assert set(warnings) == {'P', 'Q'}
    assert all('outside' in detail for detail in warnings.values())


@pytest.mark.parametrize('finite', [False, True])
def test_second_index_flags_a_double_root_without_overwriting_the_saved_state(finite):
    body = indexed_body()
    if finite:
        for n, y in [('J', 1.), ('M', .5)]:
            body = body.replace(coords('point', n, 'NaN', 'NaN', 'NaN'), point(n, 0., y))
    doc, items, warnings = read(body)
    assert list(warnings) == ['J'] and 'contact' in warnings['J']
    assert items['J']['category'] == 'editable'
    state = native.evaluate(doc).elements[items['J']['native_ids'][0]]
    assert (state['state'] == 'defined') == finite


def test_a_tangent_first_index_is_not_affected_by_the_second_index_policy():
    _, _, warnings = read(two_circles_body())
    assert set(warnings) == {'J'}


@pytest.mark.parametrize('body', [cc_body, lc_body, lambda: indexed_body(height=0.)])
def test_unique_intersections_never_warn_just_for_being_indexed_or_named(body):
    _, _, warnings = read(body())
    assert warnings == {}
