"""``native.from_construction``: the classic graph as a native document; keys and IDs (kernel stage L5, plan §3.3–§3.4)."""
import uuid

import pytest

from animageo import native
from animageo.geo.construction import Construction
from animageo.native.convert.keys import document_id, element_id
from animageo.native.convert.values import compare
from animageo.parsers.dsl import run

NS = uuid.UUID('0b7e7a43-34a1-4bd8-9f0e-3a4c2f6b9d21')

SCENE = """
A = Point(0, 0)
B = Point(4, 0)
C = Point(1, 3)
M = Midpoint(A, B)
k = Circle(M, C)
s = Segment(A, C)
t = Polygon(A, B, C)
r = Distance(A, B)
q = Circle(C, r)
g = Line(A, B)
E, F = Intersect(g, q)
"""


def _constr(code):
    c = Construction()
    run(c, code)
    return c


def _by_name(rep):
    return {e['name']: e for e in rep['elements']}


def test_a_scene_translates_whole():
    doc, rep = native.from_construction(_constr(SCENE), id_namespace=NS)
    assert rep['untranslated'] == [] and rep['warnings'] == []
    e = _by_name(rep)
    assert all(x['category'] == 'editable' and x['value_check'] == 'passed' for x in rep['elements'])
    assert e['M']['key'] == 'dsl:M' and e['M']['signature'] == 'midpoint_pp'
    assert e['M']['native_ids'] == [element_id(NS, 'dsl:M')]
    assert doc['documentId'] == document_id(NS)
    assert doc['bindings']['legacyNames'][e['M']['native_ids'][0]] == 'M'
    loaded = native.load(doc)
    assert native.validate(loaded) == []
    ev = native.evaluate(loaded)
    m = ev.elements[e['M']['native_ids'][0]]['value']
    assert (m['x'], m['y']) == pytest.approx((2.0, 0.0))
    # the intersection points keep the classic order (byValue)
    xs = sorted(ev.elements[e[n]['native_ids'][0]]['value']['x'] for n in ('E', 'F'))
    assert xs == pytest.approx([1 - (16 - 9) ** 0.5, 1 + (16 - 9) ** 0.5])
    # free inputs from the classic values
    assert doc['inputs'][e['C']['native_ids'][0]] == {'kind': 'point', 'value': [1.0, 3.0]}


def test_strict_and_partial():
    code = SCENE + 'h = Ellipse(A, B, 3)\nP = Point(h)\nu = Segment(P, A)\n'
    with pytest.raises(native.ConvertError) as exc:
        native.from_construction(_constr(code), id_namespace=NS)
    assert {i['name'] for i in exc.value.items} == {'h', 'P', 'u'}
    doc, rep = native.from_construction(_constr(code), id_namespace=NS, mode='partial')
    e = _by_name(rep)
    assert (e['h']['category'], e['h']['reason']) == ('unsupported', 'no_registry_op')
    assert e['P']['category'] == e['u']['category'] == 'closure'
    assert e['u']['reason'] == 'depends_on_unsupported'
    assert {u['name'] for u in rep['untranslated']} == {'h', 'P', 'u'}
    assert all(not e[n]['native_ids'] for n in ('h', 'P', 'u'))
    assert native.validate(native.load(doc)) == []


def test_nothing_translates():
    doc, rep = native.from_construction(_constr('h = Ellipse(Point(0, 0), Point(2, 0), 3)'),
                                        id_namespace=NS, mode='partial')
    assert doc is None or not any(x['category'] == 'editable' and x['name'] == 'h' for x in rep['elements'])


def test_custom_keys_and_origin():
    doc, rep = native.from_construction(_constr(SCENE), id_namespace=NS, key_of=lambda name: f'ggb:{name}_x',
                                        origin_of=lambda name: {'source': 'dsl', 'dslName': name})
    m = _by_name(rep)['M']
    assert m['key'] == 'ggb:M_x' and m['native_ids'] == [element_id(NS, 'ggb:M_x')]
    assert doc['elements'][m['native_ids'][0]]['origin'] == {'source': 'dsl', 'dslName': 'M'}
    assert native.validate(native.load(doc)) == []


def test_compare():
    assert compare({'kind': 'point', 'value': [0, 0]}, {'kind': 'point', 'value': [0, 1e-9]}, 1.0)[0] == 'passed'
    state, delta = compare({'kind': 'point', 'value': [0, 0]}, {'kind': 'point', 'value': [0, 0.1]}, 1.0)
    assert state == 'failed' and delta == pytest.approx(0.1)
    assert compare(None, {'kind': 'point', 'value': [0, 0]}, 1.0)[0] == 'not_checked'


# ── every row of the table on a general case (plan §3.10) ─────────────────

VARIANTS = {
    'p': ['Point(0.3, 0.2)', 'Point(4.1, 0.5)', 'Point(1.2, 3.3)', 'Point(5.2, 2.7)'],
    'c': ['Circle(Point(1, 1), 2.5)', 'Circle(Point(3, 1.5), 2)'],
    'l': ['Line(Point(-2, 0.5), Point(4, 1.7))', 'Line(Point(-1, 3), Point(3, -1.5))'],
    's': ['Segment(Point(-2, 1.2), Point(4, 0.3))', 'Segment(Point(-1, 3), Point(3, -1.5))'],
    'r': ['Ray(Point(-2, 2.0), Point(4, -1))', 'Ray(Point(-1, 3), Point(3, -1.5))'],
    'S': ['CircleSector(Point(1, 1), Point(3.5, 1), Point(1, 3.5))'],
    'C': ['CircleArc(Point(1, 1), Point(3.5, 1), Point(1, 3.5))'],
    'P': ['Polygon(Point(0, 0), Point(4, 0), Point(1, 3))',
          'Polygon(Point(-1, -1), Point(3, -2), Point(2, 2), Point(-2, 1))'],
    'v': ['Vector(Point(0, 0), Point(1, 0.5))', 'Vector(Point(1, 2), Point(-1, 0.5))'],
    'i': ['2', '3'],
    'm': ['Distance(Point(0, 0), Point(1.5, 0))', 'Distance(Point(1, 1), Point(3, 2))'],
    'A': ['AngleSize(0.7)', 'AngleSize(2.4)'],
    'K': ['Ellipse(Point(-2, 0), Point(2, 0), Point(0, 3))',
          'Ellipse(Point(-1, 1), Point(3, 1), Point(1, 4))'],
}
VARIANTS['p'].append('Point(-2.3, 2.1)')
VARIANTS['S'].append('CircleSector(Point(-1, 0), Point(1.5, -1), Point(-2, 2))')
VARIANTS['C'].append('CircleArc(Point(-1, 0), Point(1.5, -1), Point(-2, 2))')
VARIANTS['F'] = ['Function("x^2")', 'Function("x^3+1")']
OVERRIDE = {
    'tangent_cc': 'X1, X2, X3, X4 = Tangent(Circle(Point(0, 0), 1), Circle(Point(4, 0), 1))',
    'tangent_pK': 'X1, X2 = Tangent(Point(8, 1), Ellipse(Point(-2, 0), Point(2, 0), Point(0, 3)))',
    'tangent_Kp': 'X1, X2 = Tangent(Ellipse(Point(-2, 0), Point(2, 0), Point(0, 3)), Point(8, 1))',
    'tangent_pc': 'X1, X2 = Tangent(Point(6, 1), Circle(Point(1, 1), 2.5))',
    'tangent_pci': 'X = Tangent(Point(6, 1), Circle(Point(1, 1), 2.5), 2)',
    'polygon_ppi': 'X = Polygon(Point(0, 0), Point(1, 0), 5)',
    'locus_pp': 'k = Circle(Point(0, 0), 2)\nM = Point(k)\nT = Midpoint(M, Point(3, 0))\nX = Locus(T, M)',
    # the classic np.abs of an int is an int64 the classic cannot keep (undefined): a float
    'abs_i': 'X = Abs(-2.5)',
    # the classic adds a number to a dimensionless measure only (a ratio of lengths)
    'add_mi': 'X = Add(Div(Distance(Point(0, 0), Point(1.5, 0)), Distance(Point(1, 1), Point(3, 2))), 2)',
}
# DSL loci have no saved source evidence for the definition check.
UNCHECKED_ROWS = {'locus_pp'}


def _row_scene(key, row, shift=0):
    """The scene of a row: ``shift = 0`` the general case, ``1`` another
    configuration (the next variant of every input; the other output of an
    indexed row)."""
    overrides = OTHER if shift else OVERRIDE
    if key in overrides:
        return overrides[key]
    used = {}
    args = []
    setup = []
    for n, ch in enumerate(key.rpartition('_')[2]):
        if ch == 'i' and row.get('index') and n == row['index']['input']:
            args.append(str(1 + shift))
            continue
        k = used.get(ch, 0)
        if ch == 'L':
            mover, trace = f'LocusMover{n}', f'LocusTrace{n}'
            segment = VARIANTS['s'][(k + shift) % len(VARIANTS['s'])]
            anchor = VARIANTS['p'][(k + shift) % len(VARIANTS['p'])]
            setup += [f'{mover} = Point({segment})', f'{trace} = Midpoint({mover}, {anchor})']
            args.append(f'Locus({trace}, {mover})')
            used[ch] = k + 1
            continue
        args.append(VARIANTS[ch][(k + shift) % len(VARIANTS[ch])])
        used[ch] = k + 1
    out = row.get('outputs')
    target = ', '.join(f'X{k+1}' for k in range(4 if key == 'vertex_K' else 2)) \
        if isinstance(out, dict) and 'byValue' in out and not row.get('index') else 'X'
    return '\n'.join(setup + [f"{target} = {row['factory']}({', '.join(args)})"])


# rows a DSL construction cannot reach: their input is a function, and a classic
# function of the DSL is not translated (``function_T`` is unmapped); a .ggb
# reaches them through the function the import reads itself
GGB_ONLY_ROWS = {'closest_point_Fp': 'tests/native/test_native_ggb_paths.py'}


def _op_rows():
    from animageo.native.convert import dsl_map
    return sorted((k, r) for k, r in dsl_map().commands.items()
                  if 'op' in r and k != 'polygon' and k not in GGB_ONLY_ROWS)


@pytest.mark.parametrize('key, row', _op_rows(), ids=[k for k, _ in _op_rows()])
def test_every_row_translates_a_general_case(key, row):
    doc, rep = native.from_construction(_constr(_row_scene(key, row)), id_namespace=NS, mode='partial')
    outs = [e for e in rep['elements'] if e['name'].startswith('X')]
    assert outs and {e['signature'] for e in outs} == {key}
    expected = ('differs', 'value_unchecked') if key in UNCHECKED_ROWS else ('editable', None)
    assert all((e['category'], e.get('reason')) == expected for e in outs), outs
    assert native.validate(native.load(doc)) == []
    ops = {doc['operations'][doc['elements'][e['native_ids'][0]]['producer']['operationId']]['op'] for e in outs}
    assert ops == {row['op']}


@pytest.mark.parametrize('code, name', [
    # no intersection in the classic and in native: both undefined — the same value
    ('X = Intersect(Ray(Point(-2, 2.0), Point(4, 0.9)), Segment(Point(-2, 1.2), Point(4, 0.3)))', 'X'),
    ('X = Intersect(Line(Point(0, 0), Point(1, 0)), Line(Point(0, 1), Point(1, 1)))', 'X'),
    ('X = Intersect(Line(Point(-5, 9), Point(5, 9)), Circle(Point(0, 0), 2), 1)', 'X'),
    ('X = Tangent(Point(0.5, 0), Circle(Point(0, 0), 2), 1)', 'X'),
    ('X = Midpoint(Point(1, 1), Point(1, 1))', 'X'),
])
def test_degenerate_cases_agree(code, name):
    doc, rep = native.from_construction(_constr(code), id_namespace=NS, mode='partial')
    entry = _by_name(rep)[name]
    assert entry['category'] == 'editable' and entry['value_check'] == 'passed'


@pytest.mark.parametrize('code', [
    'k = Circle(Point(0, 0), 2)\nm = Circle(Point(2, 0), 2)\nE, F = Intersect(k, m)',
    'k = Circle(Point(0, 0), 2)\nm = Circle(Point(2, 0), 2)\nF, E = Intersect(m, k)',
    'g = Line(Point(-3, 1), Point(3, 1))\nk = Circle(Point(0, 0), 2)\nE, F = Intersect(k, g)',
    'k = Circle(Point(0, 0), 2)\nT1, T2 = Tangent(Point(5, 1), k)',
    'a = Line(Point(0, 0), Point(1, 0))\nb = Line(Point(0, 0), Point(1, 1))\nu, w = AngularBisector(a, b)',
])
def test_by_value_slots_follow_the_classic_outputs(code):
    c = _constr(code)
    doc, rep = native.from_construction(c, id_namespace=NS, mode='partial')
    ev = native.evaluate(native.load(doc))
    outs = [e for e in rep['elements'] if e.get('signature', '').startswith(('intersect', 'tangent', 'angular'))]
    assert len(outs) == 2 and all(e['category'] == 'editable' for e in outs)
    assert outs[0]['native_ids'] != outs[1]['native_ids']
    slots = {doc['elements'][e['native_ids'][0]]['producer']['slot'] for e in outs}
    assert len(slots) == 2
    for e in outs:
        assert ev.elements[e['native_ids'][0]]['state'] == 'defined'


# ── three cases per row: general, another configuration, degenerate (plan §3.10, 1.10.0a2) ──
#
# The general case is above. «Another configuration» takes the next variant of
# every input — for a byValue row the classic outputs meet the slots in
# another order (a sector, tangents), for an indexed row it is the other
# output. «Degenerate» keeps the inputs well-formed and puts them in a
# degenerate configuration (coincident or collinear points, parallel lines,
# a tangency, a zero factor or vector); a row without one names the reason.

OTHER = {
    'tangent_cc': 'X1, X2, X3, X4 = Tangent(Circle(Point(2, 2), 1), Circle(Point(-4, 0), 2))',
    'tangent_pK': 'X1, X2 = Tangent(Point(-8, 2), Ellipse(Point(-1, 1), Point(3, 1), Point(1, 4)))',
    'tangent_Kp': 'X1, X2 = Tangent(Ellipse(Point(-1, 1), Point(3, 1), Point(1, 4)), Point(-8, 2))',
    'tangent_pc': 'X1, X2 = Tangent(Point(-3, 4), Circle(Point(0, 0), 2))',
    'tangent_pci': 'X = Tangent(Point(-3, 4), Circle(Point(0, 0), 2), 2)',
    'polygon_ppi': 'X = Polygon(Point(2, 1), Point(-1, 0), 7)',
    'locus_pp': 'k = Circle(Point(1, 1), 3)\nM = Point(k)\nT = Midpoint(M, Point(-2, 0))\nX = Locus(T, M)',
    'abs_i': 'X = Abs(3.5)',
    'add_mi': 'X = Add(Div(Distance(Point(1, 1), Point(3, 2)), Distance(Point(0, 0), Point(1.5, 0))), -3)',
    'pow_mi': 'X = Pow(Distance(Point(1, 1), Point(3, 2)), 2)',     # the classic squares a measure only
}
for _shift, _overrides in enumerate((OVERRIDE, OTHER)):
    for _kind, _factory in (('l', 'Line'), ('r', 'Ray'), ('s', 'Segment')):
        for _order in (_kind + 'K', 'K' + _kind):
            for _indexed in ('', 'i'):
                _args = [VARIANTS['K'][_shift] if ch == 'K' else
                         f'{_factory}(Point(-10, {_shift}), Point(10, {_shift}))' for ch in _order]
                _overrides['intersect_' + _order + _indexed] = (
                    ('X' if _indexed else 'X1, X2') + ' = Intersect(' +
                    ', '.join(_args + ([str(1 + _shift)] if _indexed else [])) + ')')
# the rows outside the generator: (general, another configuration)
OWN_SCENES = {
    'polygon': ('X = Polygon(Point(0, 0), Point(4, 0), Point(1, 3))',
                'X = Polygon(Point(-1, -1), Point(3, -2), Point(2, 2), Point(-2, 1))'),
    'point_ii': ('X = Point(0.3, 0.2)', 'X = Point(-2, 5)'),
    'angle_size_i': ('X = AngleSize(0.7)', 'X = AngleSize(5)'),
}

_K = 'Circle(Point(0, 0), 2)'
_LX = 'Line(Point(0, 0), Point(4, 0))'
_SX = 'Segment(Point(0, 0), Point(4, 0))'
_RX = 'Ray(Point(0, 0), Point(4, 0))'
_FLAT = 'Polygon(Point(0, 0), Point(1, 1), Point(2, 2))'
_TRI = 'Polygon(Point(0, 0), Point(4, 0), Point(1, 3))'
_ARC0 = 'CircleArc(Point(1, 1), Point(3, 1), Point(5, 1))'          # a zero angle
_ARC = 'CircleArc(Point(0, 0), Point(2, 0), Point(-2, 0))'
_SECT = 'CircleSector(Point(0, 0), Point(2, 0), Point(0, 2))'
_ZV = 'Vector(Point(2, 2), Point(2, 2))'
_ZM = 'Distance(Point(2, 2), Point(2, 2))'
_TOUCH = 'Point(-5, 2), Point(5, 2)'                                  # a line touching _K at (0, 2)
_FAR = 'Line(Point(-5, 9), Point(5, 9))'
_PAR = 'Point(0, 2), Point(4, 2)'                                     # parallel to _LX
_D = 'Distance(Point(0, 0), Point(1.5, 0))'

DEGENERATE = {
    # arithmetic (number.expression, 1.10.0a2): a zero, a pole, a domain, the dimension guard of the classic
    'abs_i': 'X = Abs(0.0)',
    'abs_m': f'X = Abs({_ZM})',
    'add_mi': f'X = Add({_D}, 2)',
    'add_mm': f'X = Add({_D}, Area({_TRI}))',
    'ctan_i': 'X = Ctan(0)',
    'div_ii': 'X = Div(2, 0)',
    'div_mi': f'X = Div({_D}, 0)',
    'div_mm': f'X = Div({_D}, {_ZM})',
    'mult_ii': 'X = Mult(0, 3)',
    'mult_im': f'X = Mult(2, {_ZM})',
    'mult_mi': f'X = Mult({_ZM}, 2)',
    'mult_mm': f'X = Mult({_ZM}, {_D})',
    'pow_ii': 'X = Pow(0, -1)',
    'pow_mi': f'X = Pow({_D}, 3)',
    'sqrt_i': 'X = Sqrt(-1)',
    'sub_mm': f'X = Sub({_D}, Area({_TRI}))',
    'tan_i': 'X = Tan(1.5707963267948966)',
    'u_sub_m': f'X = USub({_ZM})',
    'angle_ppp': 'X = Angle(Point(4, 1), Point(4, 1), Point(1, 3))',
    'angle_size_i': 'X = AngleSize(0)',
    'angular_bisector_ll': f'X1, X2 = AngularBisector({_LX}, Line({_PAR}))',
    'angular_bisector_ppp': 'X = AngularBisector(Point(1, 1), Point(1, 1), Point(4, 2))',
    'angular_bisector_ss': f'X1, X2 = AngularBisector({_SX}, Segment({_PAR}))',
    'arc_cpp': f'X = Arc({_K}, Point(2, 0), Point(2, 0))',
    'area_P': f'X = Area({_FLAT})',
    'centroid_P': f'X = Centroid({_FLAT})',
    'circle_arc_ppp': 'X = CircleArc(Point(1, 1), Point(1, 1), Point(1, 3))',
    'circle_pi': 'X = Circle(Point(1, 1), 0)',
    'circle_pm': f'X = Circle(Point(1, 1), {_ZM})',
    'circle_pp': 'X = Circle(Point(1, 1), Point(1, 1))',
    'circle_ppp': 'X = Circle(Point(0, 0), Point(1, 1), Point(2, 2))',
    'circle_ps': 'X = Circle(Point(1, 1), Segment(Point(2, 2), Point(2, 2)))',
    'circle_sector_ppA': 'X = CircleSector(Point(1, 1), Point(3, 1), AngleSize(0))',
    'circle_sector_ppi': 'X = CircleSector(Point(1, 1), Point(3, 1), 0)',
    'circle_sector_ppp': 'X = CircleSector(Point(1, 1), Point(1, 1), Point(1, 3))',
    'circular_arc_ppp': 'X = CircularArc(Point(1, 1), Point(1, 1), Point(1, 3))',
    'circular_sector_ppA': 'X = CircularSector(Point(1, 1), Point(3, 1), AngleSize(0))',
    'circular_sector_ppi': 'X = CircularSector(Point(1, 1), Point(3, 1), 0)',
    'circular_sector_ppp': 'X = CircularSector(Point(1, 1), Point(1, 1), Point(1, 3))',
    'circumcircle_arc_ppp': 'X = CircumcircleArc(Point(0, 0), Point(1, 1), Point(2, 2))',
    'circumcircle_sector_ppp': 'X = CircumcircleSector(Point(0, 0), Point(1, 1), Point(2, 2))',
    'circumcircular_arc_ppp': 'X = CircumcircularArc(Point(0, 0), Point(1, 1), Point(2, 2))',
    'circumcircular_sector_ppp': 'X = CircumcircularSector(Point(0, 0), Point(1, 1), Point(2, 2))',
    'closest_point_cp': f'X = ClosestPoint({_K}, Point(0, 0))',
    'closest_point_lp': f'X = ClosestPoint({_LX}, Point(1, 0))',
    'closest_point_rp': f'X = ClosestPoint({_RX}, Point(-2, 1))',
    'closest_point_sp': f'X = ClosestPoint({_SX}, Point(6, 1))',
    'dilate_Pip': f'X = Dilate({_TRI}, 0, Point(1, 1))',
    'dilate_Pmp': f'X = Dilate({_TRI}, {_ZM}, Point(1, 1))',
    'dilate_cip': f'X = Dilate({_K}, 0, Point(1, 1))',
    'dilate_cmp': f'X = Dilate({_K}, {_ZM}, Point(1, 1))',
    'dilate_lip': f'X = Dilate({_LX}, 0, Point(1, 1))',
    'dilate_lmp': f'X = Dilate({_LX}, {_ZM}, Point(1, 1))',
    'dilate_pip': 'X = Dilate(Point(3, 2), 0, Point(1, 1))',
    'dilate_pmp': f'X = Dilate(Point(3, 2), {_ZM}, Point(1, 1))',
    'dilate_sip': f'X = Dilate({_SX}, 0, Point(1, 1))',
    'dilate_smp': f'X = Dilate({_SX}, {_ZM}, Point(1, 1))',
    'distance_cp': f'X = Distance({_K}, Point(2, 0))',
    'distance_lp': f'X = Distance({_LX}, Point(1, 0))',
    'distance_pc': f'X = Distance(Point(2, 0), {_K})',
    'distance_pl': f'X = Distance(Point(1, 0), {_LX})',
    'distance_pp': 'X = Distance(Point(1, 1), Point(1, 1))',
    'distance_pr': f'X = Distance(Point(-2, 1), {_RX})',
    'distance_ps': f'X = Distance(Point(6, 0), {_SX})',
    'distance_rp': f'X = Distance({_RX}, Point(-2, 1))',
    'distance_sp': f'X = Distance({_SX}, Point(6, 0))',
    'incircle_ppp': 'X = Incircle(Point(0, 0), Point(1, 1), Point(2, 2))',
    'intersect_Cri': f'X = Intersect({_ARC}, Ray({_TOUCH}), 1)',
    'intersect_Sl': f'X1, X2 = Intersect({_SECT}, {_FAR})',
    'intersect_Sli': f'X = Intersect({_SECT}, {_FAR}, 1)',
    'intersect_cc': 'X1, X2 = Intersect(Circle(Point(0, 0), 2), Circle(Point(0, 0), 3))',
    'intersect_cci': 'X = Intersect(Circle(Point(0, 0), 2), Circle(Point(0, 0), 3), 1)',
    'intersect_cl': f'X1, X2 = Intersect({_K}, Line({_TOUCH}))',
    'intersect_cli': f'X = Intersect({_K}, Line({_TOUCH}), 2)',
    'intersect_cr': f'X1, X2 = Intersect({_K}, Ray({_TOUCH}))',
    'intersect_cri': f'X = Intersect({_K}, Ray({_TOUCH}), 2)',
    'intersect_cs': f'X1, X2 = Intersect({_K}, Segment({_TOUCH}))',
    'intersect_csi': f'X = Intersect({_K}, Segment({_TOUCH}), 2)',
    'intersect_lS': f'X1, X2 = Intersect({_FAR}, {_SECT})',
    'intersect_lSi': f'X = Intersect({_FAR}, {_SECT}, 1)',
    'intersect_lc': f'X1, X2 = Intersect(Line({_TOUCH}), {_K})',
    'intersect_lci': f'X = Intersect(Line({_TOUCH}), {_K}, 2)',
    'intersect_ll': f'X = Intersect({_LX}, Line({_PAR}))',
    'intersect_lr': f'X = Intersect({_LX}, Ray({_PAR}))',
    'intersect_ls': f'X = Intersect({_LX}, Segment({_PAR}))',
    'intersect_rCi': f'X = Intersect(Ray({_TOUCH}), {_ARC}, 1)',
    'intersect_rc': f'X1, X2 = Intersect(Ray({_TOUCH}), {_K})',
    'intersect_rci': f'X = Intersect(Ray({_TOUCH}), {_K}, 2)',
    'intersect_rl': f'X = Intersect({_RX}, Line({_PAR}))',
    'intersect_rr': f'X = Intersect({_RX}, Ray({_PAR}))',
    'intersect_rs': f'X = Intersect({_RX}, Segment({_PAR}))',
    'intersect_sc': f'X1, X2 = Intersect(Segment({_TOUCH}), {_K})',
    'intersect_sci': f'X = Intersect(Segment({_TOUCH}), {_K}, 2)',
    'intersect_sl': f'X = Intersect({_SX}, Line({_PAR}))',
    'intersect_sr': f'X = Intersect({_SX}, Ray({_PAR}))',
    'intersect_ss': f'X = Intersect({_SX}, Segment({_PAR}))',
    'length_C': f'X = Length({_ARC0})',
    'length_s': 'X = Length(Segment(Point(1, 1), Point(1, 1)))',
    'length_v': f'X = Length({_ZV})',
    'line_bisector_pp': 'X = LineBisector(Point(1, 1), Point(1, 1))',
    'line_bisector_s': 'X = LineBisector(Segment(Point(1, 1), Point(1, 1)))',
    'line_pl': f'X = Line(Point(1, 0), {_LX})',
    'line_pp': 'X = Line(Point(1, 1), Point(1, 1))',
    'line_pr': f'X = Line(Point(1, 0), {_RX})',
    'line_ps': f'X = Line(Point(1, 0), {_SX})',
    'line_s': 'X = Line(Segment(Point(1, 1), Point(1, 1)))',
    'midpoint_pp': 'X = Midpoint(Point(1, 1), Point(1, 1))',
    'midpoint_s': 'X = Midpoint(Segment(Point(1, 1), Point(1, 1)))',
    'mirror_cl': f'X = Mirror({_K}, Line(Point(-1, -1), Point(1, 1)))',
    'mirror_cp': f'X = Mirror({_K}, Point(0, 0))',
    'mirror_ll': f'X = Mirror({_LX}, {_LX})',
    'mirror_lp': f'X = Mirror({_LX}, Point(1, 0))',
    'mirror_ls': f'X = Mirror({_LX}, {_SX})',
    'mirror_pl': f'X = Mirror(Point(1, 0), {_LX})',
    'mirror_pp': 'X = Mirror(Point(1, 1), Point(1, 1))',
    'mirror_ps': f'X = Mirror(Point(6, 0), {_SX})',
    'orthogonal_line_pl': f'X = OrthogonalLine(Point(1, 0), {_LX})',
    'orthogonal_line_pr': f'X = OrthogonalLine(Point(-1, 0), {_RX})',
    'orthogonal_line_ps': f'X = OrthogonalLine(Point(6, 0), {_SX})',
    'perimeter_P': f'X = Perimeter({_FLAT})',
    'perpendicular_bisector_pp': 'X = PerpendicularBisector(Point(1, 1), Point(1, 1))',
    'perpendicular_bisector_s': 'X = PerpendicularBisector(Segment(Point(1, 1), Point(1, 1)))',
    'perpendicular_line_pl': f'X = PerpendicularLine(Point(1, 0), {_LX})',
    'perpendicular_line_pr': f'X = PerpendicularLine(Point(-1, 0), {_RX})',
    'perpendicular_line_ps': f'X = PerpendicularLine(Point(6, 0), {_SX})',
    'point_C': f'X = Point({_ARC0})',
    'point_L': 'M = Point(Segment(Point(1, 1), Point(1, 1)))\nT = Midpoint(M, Point(3, 0))\n'
               'X = Point(Locus(T, M))',
    'point_P': f'X = Point({_FLAT})',
    'point_pv': f'X = Point(Point(1, 1), {_ZV})',
    'point_r': 'X = Point(Ray(Point(1, 1), Point(1, 1)))',
    'point_s': 'X = Point(Segment(Point(1, 1), Point(1, 1)))',
    'polygon': f'X = {_FLAT}',
    'polygon_ppi': 'X = Polygon(Point(1, 1), Point(1, 1), 5)',
    'ray_pp': 'X = Ray(Point(1, 1), Point(1, 1))',
    'ray_pv': f'X = Ray(Point(1, 1), {_ZV})',
    'reflect_cl': f'X = Reflect({_K}, Line(Point(-1, -1), Point(1, 1)))',
    'reflect_cp': f'X = Reflect({_K}, Point(0, 0))',
    'reflect_ll': f'X = Reflect({_LX}, {_LX})',
    'reflect_lp': f'X = Reflect({_LX}, Point(1, 0))',
    'reflect_ls': f'X = Reflect({_LX}, {_SX})',
    'reflect_pl': f'X = Reflect(Point(1, 0), {_LX})',
    'reflect_pp': 'X = Reflect(Point(1, 1), Point(1, 1))',
    'reflect_ps': f'X = Reflect(Point(6, 0), {_SX})',
    'rotate_lAp': f'X = Rotate({_LX}, AngleSize(0), Point(1, 0))',
    'rotate_pAp': 'X = Rotate(Point(1, 1), AngleSize(0.7), Point(1, 1))',
    'rotate_pip': 'X = Rotate(Point(1, 1), 2, Point(1, 1))',
    'rotate_vAp': f'X = Rotate({_ZV}, AngleSize(0.7), Point(1, 1))',
    'segment_pp': 'X = Segment(Point(1, 1), Point(1, 1))',
    'semicircle_pp': 'X = Semicircle(Point(1, 1), Point(1, 1))',
    'tangent_pc': f'X1, X2 = Tangent(Point(2, 0), {_K})',
    'tangent_cc': 'X1, X2, X3, X4 = Tangent(Circle(Point(0, 0), 1), Circle(Point(2, 0), 1))',
    'tangent_pci': f'X = Tangent(Point(2, 0), {_K}, 2)',
    'translate_cv': f'X = Translate({_K}, {_ZV})',
    'translate_pv': f'X = Translate(Point(1, 1), {_ZV})',
    'translate_sv': f'X = Translate({_SX}, {_ZV})',
    'vector_pp': 'X = Vector(Point(1, 1), Point(1, 1))',
}
_NO_CIRCLE = 'the only degenerate circle — radius 0 — is undefined in the classic, so the command never gets one'
NO_DEGENERACY = {
    'center_c': _NO_CIRCLE,
    'circumference_c': _NO_CIRCLE,
    'length_c': _NO_CIRCLE,
    'point_c': _NO_CIRCLE,
    'radius_c': _NO_CIRCLE,
    'point_l': 'a line through two coincident points is undefined in the classic, so Point(line) never gets one',
    'point_ii': 'a free point has no degenerate configuration',
    'locus_pp': 'a DSL locus remains value_unchecked in every configuration',
    'add_ii': 'a sum of two numbers is defined for every pair',
    'sub_ii': 'a difference of two numbers is defined for every pair',
    'u_sub_i': 'the opposite of a number is defined for every number',
    'assign_i': 'a copy of a number is defined for every number',
    'sin_i': 'the sine is defined for every number',
    'cos_i': 'the cosine is defined for every number',
}
for _key in ('axes_K', 'center_K', 'focus_K', 'vertex_K', 'point_K'):
    NO_DEGENERACY[_key] = 'a degenerate conic is not supplied as a defined input to this command'
for _key in ('rotate_KA', 'rotate_KAp', 'rotate_Ki', 'rotate_Kip', 'reflect_Kp', 'reflect_Kl'):
    NO_DEGENERACY[_key] = 'the map is defined for all valid arguments'
NO_DEGENERACY['reflect_Ks'] = 'a collapsed carrier is covered by the native conic transform tests'
_K = 'Ellipse(Point(-2, 0), Point(2, 0), Point(0, 3))'
DEGENERATE['translate_Kv'] = f'X = Translate({_K}, {_ZV})'
for _key, _factor in (('Ki', '0'), ('Km', 'Distance(Point(0, 0), Point(0, 0))')):
    DEGENERATE['dilate_' + _key] = f'X = Dilate({_K}, {_factor})'
    DEGENERATE['dilate_' + _key + 'p'] = f'X = Dilate({_K}, {_factor}, Point(1, 0))'
NO_DEGENERACY['closest_point_Fp'] = 'a .ggb row only (GGB_ONLY_ROWS): a DSL function is not translated'
DEGENERATE['closest_point_Kp'] = 'X = ClosestPoint(Ellipse(Point(-2, 0), Point(2, 0), Point(0, 3)), Point(0, 0))'
DEGENERATE.update({
    'slope_l': 'X = Slope(Line(Point(0, 0), Point(0, 1)))',
    'tangent_iF': 'X = Tangent(0, Function("abs(x)"))',
    'tangent_mF': 'X = Tangent(Distance(Point(0, 0), Point(0, 0)), Function("abs(x)"))',
    'tangent_pF': 'X = Tangent(Point(0, 7), Function("abs(x)"))',
    'tangent_pK': 'X1, X2 = Tangent(Point(0, 0), Ellipse(Point(-2, 0), Point(2, 0), Point(0, 3)))',
    'tangent_Kp': 'X1, X2 = Tangent(Ellipse(Point(-2, 0), Point(2, 0), Point(0, 3)), Point(0, 0))',
    'tangent_lK': 'X1, X2 = Tangent(Line(Point(0, 0), Point(1, 1.7320508075688772)), Hyperbola(Point(-2, 0), Point(2, 0), Point(1, 0)))',
    'tangent_Kl': 'X1, X2 = Tangent(Hyperbola(Point(-2, 0), Point(2, 0), Point(1, 0)), Line(Point(0, 0), Point(1, 1.7320508075688772)))',
})
DEGENERATE.update({
    'ellipse_ppp': 'X = Ellipse(Point(-2, 0), Point(2, 0), Point(0, 0))',
    'hyperbola_ppp': 'X = Hyperbola(Point(-2, 0), Point(2, 0), Point(0, 3))',
    'conic_ppppp': 'X = Conic(Point(0, 0), Point(1, 0), Point(2, 0), Point(3, 0), Point(4, 0))',
})
NO_DEGENERACY.update({
    'directrix_K': 'ellipse and hyperbola have finite directrices; absent circle/parabola slots have source import tests',
    'major_axis_K': 'a defined nondegenerate conic always has its focal axis',
    'minor_axis_K': 'parabola has an absent conjugate slot, covered by source import tests',
})
DEGENERATE.update({
    'polar_pK': 'X = Polar(Point(0, 0), Ellipse(Point(-2, 0), Point(2, 0), Point(0, 3)))',
    'polar_Kp': 'X = Polar(Ellipse(Point(-2, 0), Point(2, 0), Point(0, 3)), Point(0, 0))',
    'polar_pc': 'X = Polar(Point(0, 0), Circle(Point(0, 0), 2))',
})
for _kind, _factory in (('l', 'Line'), ('r', 'Ray'), ('s', 'Segment')):
    DEGENERATE['parabola_p' + _kind] = f'X = Parabola(Point(1, 0), {_factory}(Point(0, 0), Point(4, 0)))'
    for _order in (_kind + 'K', 'K' + _kind):
        for _indexed in ('', 'i'):
            _args = [VARIANTS['K'][0] if ch == 'K' else f'{_factory}(Point(-1, 9), Point(1, 9))' for ch in _order]
            DEGENERATE['intersect_' + _order + _indexed] = (
                ('X' if _indexed else 'X1, X2') + ' = Intersect(' + ', '.join(_args + (['1'] if _indexed else [])) + ')')
# registry 1.8, intersect.conic_conic: another configuration of a conic and an
# arc keeps both points on the arc (the next arc variant misses the ellipse);
# the degenerate one is a tangency at (0, 3) — the classic gives the touching
# point once, the kernel twice: the second classic output meets an absent slot
_ARC_MEET = 'CircleArc(Point(1, 1), Point(1, -2.3), Point(1, 4.3))'
_TOUCHING = {'K': 'Ellipse(Point(-2, 6), Point(2, 6), Point(0, 3))', 'c': 'Circle(Point(0, 6), 3)',
             'C': 'CircleArc(Point(0, 6), Point(-3, 6), Point(3, 6))'}
for _order in ('KK', 'Kc', 'cK', 'KC', 'CK'):
    for _indexed in ('', 'i'):
        _target = 'X' if _indexed else 'X1, X2'
        _other = _order.replace('K', '', 1) or 'K'
        _args = ([VARIANTS['K'][0], _TOUCHING[_other]] if _order[0] == 'K' else [_TOUCHING[_other], VARIANTS['K'][0]])
        DEGENERATE['intersect_' + _order + _indexed] = (
            f"{_target} = Intersect({', '.join(_args + (['1'] if _indexed else []))})")
        if 'C' in _order:
            _args = [VARIANTS['K'][1] if ch == 'K' else _ARC_MEET for ch in _order]
            OTHER['intersect_' + _order + _indexed] = (
                f"{_target} = Intersect({', '.join(_args + (['2'] if _indexed else []))})")
# Degenerate configurations where the classic and the kernel disagree. They are
# reported as differs — never editable — so «zero falsely editable» holds:
# at a tangency the classic gives one point (the second output is undefined),
# the kernel a double point; a zero factor, a zero vector of a ray, coincident
# points of a regular polygon or a semicircle — the classic builds a point-like
# figure, the kernel is undefined; parallel lines — the classic leaves both
# bisectors undefined, the kernel gives the midline; a flat polygon — the
# classic averages the vertices, the kernel's centroid is undefined.
DEGENERATE_DIFFERS = {
    'angle_ppp', 'angular_bisector_ll', 'angular_bisector_ss', 'centroid_P',
    'dilate_Pip', 'dilate_Pmp', 'dilate_lip', 'dilate_lmp', 'dilate_pip', 'dilate_pmp', 'dilate_sip', 'dilate_smp',
    'intersect_cl', 'intersect_cli', 'intersect_cr', 'intersect_cri', 'intersect_cs', 'intersect_csi',
    'intersect_lc', 'intersect_lci', 'intersect_rc', 'intersect_rci', 'intersect_sc', 'intersect_sci',
    # The classic keeps a point on a stationary locus; native reports degenerate_locus.
    'point_L', 'point_r', 'polygon_ppi', 'ray_pp', 'ray_pv', 'semicircle_pp', 'tangent_pc', 'tangent_pci',
    # the classic keeps the dimension of a measure: a sum of a length and an area, a length
    # plus a number, a cube of a length are undefined there; the kernel has no dimension
    'add_mi', 'add_mm', 'pow_mi', 'sub_mm',
}
DEGENERATE_DIFFERS.add('conic_ppppp')
# The classic parallel solver can emit an asymptote as its first tangent;
# native deliberately retains only finite contacts on the hyperbola.
DEGENERATE_DIFFERS.update({'tangent_lK', 'tangent_Kl'})


def _all_rows():
    from animageo.native.convert import dsl_map
    return {k: r for k, r in dsl_map().commands.items() if 'op' in r or 'free' in r}


def _outputs(code, key):
    doc, rep = native.from_construction(_constr(code), id_namespace=NS, mode='partial')
    outs = [e for e in rep['elements'] if e['name'].startswith('X')]
    assert outs and {e['signature'] for e in outs} == {key}, outs
    assert native.validate(native.load(doc)) == []
    return doc, outs


def test_every_row_has_three_cases():
    rows = _all_rows()
    generated = {k for k, _ in _op_rows()}
    assert set(rows) == generated | set(OWN_SCENES) | set(GGB_ONLY_ROWS)
    assert set(DEGENERATE) | set(NO_DEGENERACY) == set(rows)
    assert not set(DEGENERATE) & set(NO_DEGENERACY)
    assert DEGENERATE_DIFFERS <= set(DEGENERATE)
    for key, row in _op_rows():
        assert _row_scene(key, row, 1) != _row_scene(key, row), key


@pytest.mark.parametrize('key', sorted(OWN_SCENES))
def test_the_rows_outside_the_generator(key):
    for code in OWN_SCENES[key]:
        _, outs = _outputs(code, key)
        assert all((e['category'], e['value_check']) == ('editable', 'passed') for e in outs)


@pytest.mark.parametrize('key, row', _op_rows(), ids=[k for k, _ in _op_rows()])
def test_every_row_translates_another_configuration(key, row):
    doc, outs = _outputs(_row_scene(key, row, 1), key)
    expected = ('differs', 'value_unchecked') if key in UNCHECKED_ROWS else ('editable', None)
    assert all((e['category'], e.get('reason')) == expected for e in outs), outs
    producers = [doc['elements'][e['native_ids'][0]]['producer'] for e in outs]
    assert len({(p['operationId'], p['slot']) for p in producers}) == len(outs)
    if isinstance(row.get('outputs'), dict) and 'byValue' in row['outputs']:
        ev = native.evaluate(native.load(doc))     # the slots were matched by a value, not by an undefined one
        assert all(ev.elements[e['native_ids'][0]]['state'] == 'defined' for e in outs)


@pytest.mark.parametrize('key', sorted(DEGENERATE))
def test_every_row_on_a_degenerate_configuration(key):
    _, outs = _outputs(DEGENERATE[key], key)
    for e in outs:
        assert e['category'] in ('editable', 'differs'), e
        assert (e['category'] == 'editable') == (e['value_check'] == 'passed'), e
    differs = any(e['category'] == 'differs' for e in outs)
    assert differs == (key in DEGENERATE_DIFFERS), outs


# ── arithmetic of numbers: number.expression (item 9 of stage 3, 1.10.0a2) ──

FORMULA_ROWS = {'abs_i', 'abs_m', 'add_ii', 'add_mi', 'add_mm', 'assign_i', 'cos_i', 'ctan_i', 'div_ii', 'div_mi',
                'div_mm', 'mult_ii', 'mult_im', 'mult_mi', 'mult_mm', 'pow_ii', 'pow_mi', 'sin_i', 'sqrt_i',
                'sub_ii', 'sub_mm', 'tan_i', 'u_sub_i', 'u_sub_m'}


def test_arithmetic_of_numbers_is_a_number_expression():
    rows = dsl_map_rows()
    assert {k for k, r in rows.items() if r.get('op') == 'number.expression'} == FORMULA_ROWS
    assert all('formula' in rows[k] for k in FORMULA_ROWS)
    left = {k for k, r in rows.items() if r.get('unmapped') == 'formula_unsupported'}
    # 70 arithmetic keys in 1.10.0a2; ``cpx_to_a`` is no command since 1.11.0rc1
    assert len(left) == 69 - len(FORMULA_ROWS)
    assert all(set(k.rpartition('_')[2]) & set('psvAa') for k in left), left


def dsl_map_rows():
    from animageo.native.convert import dsl_map
    return dsl_map().commands


def test_a_formula_refers_to_its_inputs():
    code = 'r = Distance(Point(0, 0), Point(3, 0))\nX = Mult(r, 2)\nY = Mult(Sqrt(X), USub(r))'
    doc, rep = native.from_construction(_constr(code), id_namespace=NS, mode='partial')
    e = _by_name(rep)
    assert all(x['category'] == 'editable' for x in rep['elements'])
    x_op = doc['operations'][doc['elements'][e['X']['native_ids'][0]]['producer']['operationId']]
    assert x_op['op'] == 'number.expression'
    assert x_op['args']['expr'] == {'kind': 'expr', 'ast': {'op': '*', 'args': [{'ref': 0}, {'num': 2.0}]}}
    assert x_op['args']['refs'] == {'kind': 'list', 'items': [{'kind': 'ref', 'elementId': e['r']['native_ids'][0]}]}
    loaded = native.load(doc)
    ev = native.evaluate(loaded)
    assert ev.elements[e['Y']['native_ids'][0]]['value']['value'] == pytest.approx(-3 * 6 ** 0.5)
    # the formula follows its input: move the end of the distance
    ends = [eid for eid, inp in doc['inputs'].items() if inp['kind'] == 'point']
    moved = native.evaluate(loaded, inputs={ends[1]: {'kind': 'point', 'value': [5.0, 0.0]}})
    assert moved.elements[e['X']['native_ids'][0]]['value']['value'] == pytest.approx(10.0)


def test_a_formula_past_the_limits_is_not_translated():
    doc, rep = native.from_construction(_constr('X = Pow(2, 100)'), id_namespace=NS, mode='partial')
    e = _by_name(rep)['X']
    assert (e['category'], e['reason']) == ('unsupported', 'formula_unsupported')
