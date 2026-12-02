"""A named implicit GGB equation stays live in classic, with native diagnostics."""
import numpy as np
import pytest

from animageo.geo.curve_sampling import marching_squares
from tests.native.ggb_synth import command, element, expression, point
from tests.native.test_native_ggb_inline import imported
from tests.test_parametric_dependencies import load, move_point


def implicit_body():
    return (point('A', -2., 1.)
            + expression('curve', 'curve:= (x-x(A))^4 + (y-y(A))^2 = 1', 'implicitpoly')
            + element('implicitpoly', 'curve', label_shown=False))


def test_classic_named_implicit_contour_follows_point():
    constr = load(implicit_body())

    def contour_center():
        curve = constr.element('curve')
        assert curve is not None
        assert not curve.fixed
        contour = marching_squares(curve.data, (-6., -6., 6., 6.), grid_n=100)
        assert contour
        vertices = np.asarray(contour).reshape(-1, 2)
        return (vertices.min(axis=0) + vertices.max(axis=0)) / 2

    assert contour_center() == pytest.approx([-2., 1.], abs=.02)
    move_point(constr, 'A', (2., -1.))
    assert contour_center() == pytest.approx([2., -1.], abs=.02)


def test_native_does_not_make_an_implicit_curve_or_free_copy_of_its_point():
    _, items = imported(implicit_body() + command('Point', ['curve'], ['P']) + point('P', -1., 1.))
    assert (items['curve']['category'], items['curve']['reason']) == ('unsupported', 'no_registry_op')
    assert (items['P']['category'], items['P']['reason']) == ('closure', 'depends_on_unsupported')
    assert items['P']['depends_on'] == ['curve']
    assert not items['curve']['native_ids'] and not items['P']['native_ids']
