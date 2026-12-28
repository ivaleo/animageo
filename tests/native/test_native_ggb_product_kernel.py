"""Two components of a distance-product cubic, independent of the view mesh."""
import cmath
import math

import pytest

from animageo.native.kernel.ggb_product import profile

QUAD = [[5., 0.], [3., 4.], [-5., 0.], [0., -5.]]


def phase(quad, p):
    a, b, c, d = (complex(*v) for v in quad)
    return (p-a)*(p-c)/((p-b)*(p-d))


def variants():
    yield QUAD
    yield QUAD[1:] + QUAD[:1]
    yield QUAD[::-1]
    yield [[10.-y/100, 20.+x/100] for x, y in QUAD]
    yield [[x*3.e5, -y*3.e5] for x, y in QUAD]


@pytest.mark.parametrize('quad', list(variants()))
def test_roots_recover_phase_are_distinct_and_do_not_exchange_at_the_complex_cut(quad):
    path = profile(quad, 1e-12)
    assert path is not None
    assert path.point(0, 0.) is None and path.point(0, math.tau) is None
    finite = path.point(1, 0.)
    assert finite is not None and path.point(1, math.tau) == finite
    assert abs(phase(quad, finite)-1.) < 2e-11
    last = finite
    for k in range(1, 1025):
        t = k*math.tau/1025
        p = path.point(1, t)
        q = path.point(0, t)
        assert abs(p-q) > 1e-6*path.scale
        assert abs(p-last) < .15*path.scale
        for z in (p, q):
            assert phase(quad, z) == pytest.approx(cmath.exp(1j*t), abs=1e-10)
            assert path.residual(z) < 1e-9*path.scale
        last = p
    assert abs(last-finite) < .15*path.scale
    for t in (-1e-7, 1e-7):
        assert abs(path.point(0, t)-finite) > path.scale*1e4
        assert abs(path.point(1, t)-finite) < 1e-4*path.scale


def test_simple_closed_point_at_phase_zero_and_four_origins_are_not_on_the_curve():
    path = profile(QUAD, 1e-12)
    assert path.point(1, 0.) == pytest.approx(15.+0j)
    for xy in QUAD:
        assert path.phase(complex(*xy)) is None
        assert path.residual(complex(*xy)) > .01


@pytest.mark.parametrize('branch', [0, 1])
def test_reprojection_stays_on_the_selected_component_and_keeps_off_mesh_points(branch):
    path = profile(QUAD, 1e-12)
    for t in (1e-5, .002345, .135, .9, 2., 3.14, 5., math.tau-.002):
        p = path.point(branch, t)
        assert path.project(branch, p, 1e-10) == pytest.approx(t, abs=1e-10)
        assert path.bind(p) == pytest.approx((branch, t), abs=1e-10)
    for target in (0j, 5+0j, 1+1j, -2-5j, 12-4j):
        result = path.project(branch, target, 1e-10)
        point = path.point(branch, result)
        assert path.residual(point) < 1e-9
        ceiling = min(abs(target-path.point(branch, math.tau*i/2048)) for i in range(1, 2048))
        assert abs(target-point) <= ceiling+1e-8


@pytest.mark.parametrize('quad', [
    [[0., 0.]]*4, QUAD[:3] + [QUAD[0]], QUAD[:3] + [[-3., -4.]],
    QUAD[:3] + [[0., -4.]], [QUAD[i] for i in (0, 2, 1, 3)],
    [[i, 0.] for i in range(4)], [[1e-12*x, 1e-12*y] for x, y in QUAD],
])
def test_singular_collinear_interlaced_or_noncyclic_inputs_do_not_pick_a_root(quad):
    assert profile(quad, 1e-9) is None


def test_mesh_breaks_and_clipping_never_introduce_a_chord_across_the_pole():
    path = profile(QUAD, 1e-12)
    for bounds in ([-8, -8, 8, 8], [-25, -25, 25, 25]):
        points = path.samples(bounds)
        assert 5 < len(points) < 2200
        assert points[0] is None
        assert any(p is None for p in points[1:-1])
        assert all(p is not None or q is not None for p, q in zip(points, points[1:]))
        for point in points:
            if point is None:
                continue
            x, y = point
            assert bounds[0] <= x <= bounds[2] and bounds[1] <= y <= bounds[3]
            assert path.residual(complex(x, y)) < 1.e-8
        assert any(abs(abs(x)-bounds[2]) < 1.e-6 or abs(abs(y)-bounds[3]) < 1.e-6
                   for x, y in (p for p in points if p is not None))
    assert path.samples([200., 20., 201., 21.]) == [None]


@pytest.mark.parametrize('bad', [None, [], [0., 1.], [[1., 2.], [], [], []], QUAD[:3]+[[None, 'z']],
                                 QUAD[:3]+[[math.inf, 1.]], QUAD[:3]+[[math.nan, 0.]],
                                 [[1.6e308, 1.6e308], [-1.6e308, 0.]]+QUAD[2:]])
def test_missing_malformed_or_nonfinite_metadata_has_no_phase(bad):
    assert profile(bad, 1e-9) is None
