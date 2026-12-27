"""Draw exactly the elements allowed by ShowIf in static and animated frames."""
import pytest

from animageo import native
from animageo.native.rendering import appearance_plan
from tests.native.conftest import number_input
from tests.native.test_native_bridge import bridge_values
from tests.native.test_native_visibility_rules import example, timeline


def test_paint_and_appearance_use_the_effective_value_with_overrides():
    doc = example()
    for n, flag in [(0., False), (1., True)]:
        inputs = {'n': number_input(n)}
        plan, _ = appearance_plan(doc, 30., inputs=inputs)
        assert plan['A']['visible'] is flag
        paint = native.resolve_paint(doc, inputs=inputs)
        assert paint['elements']['A']['drawn'] is flag
        assert paint['elements']['s']['drawn'] is True
        assert ('A' in paint['order']) is flag
        for t in [0., 1.]:
            paint = native.resolve_paint(doc, inputs=inputs, t=t, timeline=timeline())
            assert paint['elements']['A']['drawn'] is flag


def test_rebuild_marks_the_target_dirty_without_a_geometry_edge():
    from animageo.native.rendering import apply_appearance
    from animageo.style.resolver import resolve

    doc = example()
    construction, names, _ = bridge_values(doc)
    plan, _ = appearance_plan(doc, 30.)
    apply_appearance(construction, names, plan)
    a = names.by_id['A']
    elem = construction.objectByName(a)
    assert not resolve(None, elem, 'visible')
    for value, flag in [(1., True), (2., True), (.9, False), (1., True)]:
        previous = resolve(None, elem, 'visible')
        construction.update(names.by_id['n'], value)
        changed = construction.rebuild()
        assert resolve(None, elem, 'visible') is flag
        assert (a in changed) is (previous != flag)
    elem.visible = False
    for value in (0., 1.):
        construction.update(names.by_id['n'], value)
        construction.rebuild()
        assert not resolve(None, elem, 'visible')


@pytest.mark.manim
def test_svg_seek_and_report_include_every_visibility_change(tmp_path):
    pytest.importorskip('manim')
    doc = example()
    for t, n, visible in [(0., None, False), (1., None, True), (0., 2., True), (1., 0., False)]:
        inputs = {'n': number_input(n)} if n is not None else None
        out = tmp_path / f'frame-{t}-{n}.svg'
        report = native.render(doc, out=out, fmt='svg', t=t, timeline=timeline(), inputs=inputs).report
        assert report['visible']['A'] is report['elements']['A']['visible'] is visible
        assert report['elements']['s']['visible'] is True
        assert (report['elements']['A']['box'] is not None) is visible
