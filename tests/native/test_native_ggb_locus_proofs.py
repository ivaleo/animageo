"""Analytic locus imports, using only synthetic GeoGebra constructions."""
import copy
import importlib
import math

import pytest

from animageo import native
from tests.native.ggb_synth import command, element, point
from tests.native.test_native_ggb_inline import eid, imported
from tests.native.test_native_ggb_texts import text
from tests.native.test_native_l3a4_timeline import timeline


def _add(a, b):
    return a[0] + b[0], a[1] + b[1]


def _sub(a, b):
    return a[0] - b[0], a[1] - b[1]


def _rot(p, t):
    x, y = p
    c, s = math.cos(t), math.sin(t)
    return c*x - s*y, s*x + c*y


def _cross(a, b):
    return a[0]*b[1] - a[1]*b[0]


def _meet(a, v, b, w):
    f = _cross(_sub(b, a), w) / _cross(v, w)
    return _add(a, (f*v[0], f*v[1]))


def _line(name, args, a, direction, cmd='Line'):
    x, y = -direction[1], direction[0]
    return (command(cmd, args, [name]) + element('line', name,
            extra=f'<coords x="{x}" y="{y}" z="{-x*a[0]-y*a[1]}"/>'))


def _matrix(center, r):
    x, y = center
    return f'<matrix A0="1" A1="1" A2="{x*x+y*y-r*r}" A3="0" A4="{-x}" A5="{-y}"/>'


def _locus(trace, mover, *, color):
    return command('Locus', [trace, mover], ['loc']) + element('locus', 'loc', color=color).replace(
        '<layer val="0"/>', '<layer val="3"/>')


def affine_locus_scene(*, dependent=False):
    a, b, c, x = (0., 0.), (4., 0.), (4., 3.), (2., 0.)
    r = -math.pi / 3
    d = _rot(_sub(c, a), r)
    o = _add(x, _rot(_sub(a, x), r))
    z = _meet(b, _sub(c, b), o, d)
    y = _add(x, _rot(_sub(z, x), -r))
    t = tuple((u+v+w)/3 for u, v, w in zip(x, z, y))
    body = (point('A', *a) + point('B', *b) + point('C', *c)
            + _line('f', ['A', 'B'], a, _sub(b, a))
            + _line('g', ['B', 'C'], b, _sub(c, b)) + _line('h', ['A', 'C'], a, _sub(c, a))
            + command('Point', ['f'], ['X']) + point('X', *x)
            + _line('turned', ['h', '-60°', 'X'], o, d, cmd='Rotate')
            + command('Intersect', ['g', 'turned'], ['Z']) + point('Z', *z)
            + command('Polygon', ['X', 'Z', '3'], ['triangle', 's1', 's2', 's3', 'Y'])
            + element('polygon', 'triangle') + element('segment', 's1') + element('segment', 's2')
            + element('segment', 's3') + point('Y', *y)
            + command('Centroid', ['triangle'], ['T']) + point('T', *t)
            + _locus('T', 'X', color=(204, 0, 0)))
    if dependent:
        body += command('Point', ['loc'], ['Q']) + point('Q', *t)
    return body


def circular_locus_scene(*, gliders=True, chord_steps=4., deep_zero=False,
                        anchors=((-1., 0.), (1., 1.), (2., -1.)), midpoint_gliders=()):
    d, e = (0., 0.), (2., 0.)
    t = .31
    step = math.tau / 3

    def trace(angle):
        fs = [_rot(e, angle + k*step) for k in range(3)]
        directions = [_sub(fs[(k+1)%3], fs[k]) for k in range(3)]
        vertices = [_meet(anchors[k], directions[k], anchors[(k+1)%3], directions[(k+1)%3])
                    for k in range(3)]
        center = tuple(sum(p[j] for p in vertices)/3 for j in (0, 1))
        return fs, directions, vertices, center

    fs, directions, vertices, center = trace(t)
    body = (point('D', *d) + point('E', *e)
            + command('Circle', ['D', 'E'], ['c']) + element('conic', 'c', extra=_matrix(d, 2.))
            + command('Point', ['c'], ['F0']) + point('F0', *fs[0]))
    for k in (1, 2):
        body += command('Rotate', [f'F{k-1}', '120°', 'D'], [f'F{k}']) + point(f'F{k}', *fs[k])
    for k in range(3):
        body += (point(f'A{k}', *anchors[k]) + _line(f'b{k}', [f'F{k}', f'F{(k+1)%3}'], fs[k], directions[k])
                 + _line(f'l{k}', [f'A{k}', f'b{k}'], anchors[k], directions[k]))
    for k in range(3):
        body += command('Intersect', [f'l{k}', f'l{(k+1)%3}'], [f'P{k}']) + point(f'P{k}', *vertices[k])
    body += (command('Circle', ['P0', 'P1', 'P2'], ['circ'])
             + element('conic', 'circ', extra=_matrix(center, math.dist(center, vertices[0])))
             + command('Center', ['circ'], ['T']) + point('T', *center))
    if len(midpoint_gliders) < 3:
        body += _locus('T', 'F0', color=(20, 33, 55))
    if gliders:
        mid = 2 if chord_steps == 4 else .5
        step_size = math.tau / 256
        a = trace((mid - chord_steps / 2) * step_size)[-1]
        b = trace((mid + chord_steps / 2) * step_size)[-1]
        xy = ((a[0]+b[0])/2, (a[1]+b[1])/2)
        if midpoint_gliders:
            x, y = xy
            body += (point('B', x-1, y) + point('W', x+1, y)
                     + command('Circle', ['B', 'W'], ['base'])
                     + element('conic', 'base', extra=_matrix((x-1, y), 2.))
                     + command('Point', ['base'], ['U']) + point('U', x+1, y)
                     + command('Midpoint', ['U', 'B'], ['V']) + point('V', x, y)
                     + command('Locus', ['V', 'U'], ['simple']) + element('locus', 'simple'))
        for label in ('M', 'N', 'O'):
            body += command('Point', ['simple' if label in midpoint_gliders else 'loc'], [label]) + point(label, *xy)
        body += (command('Circle', ['M', 'N', 'O'], ['zero'])
                 + element('conic', 'zero', extra=_matrix(xy, 0.))
                 + command('Center', ['zero'], ['C0']) + point('C0', *xy))
        if deep_zero:
            p = tuple((x+y)/2 for x, y in zip(xy, anchors[0]))
            q = tuple((x+y)/2 for x, y in zip(p, anchors[1]))
            body += (command('Midpoint', ['C0', 'A0'], ['Down1']) + point('Down1', *p)
                     + command('Midpoint', ['Down1', 'A1'], ['Down2']) + point('Down2', *q))
    return body


def test_affine_locus_is_a_live_full_line_with_a_stable_id():
    doc, items = imported(affine_locus_scene())
    repeat, repeated = imported(affine_locus_scene())
    loc = eid(items, 'loc')
    assert repeat == doc and loc == eid(repeated, 'loc')
    assert items['loc']['category'] == 'editable'
    assert doc['elements'][loc]['type'] == 'line'
    assert doc['appearance'][loc]['visible'] is True
    assert doc['appearance'][loc]['overrides']['stroke'] == '#cc0000'
    assert doc['appearance'][loc]['overrides']['z_index'] > 300
    before = native.evaluate(doc).elements[loc]
    after = native.evaluate(doc, inputs={eid(items, 'C'): {'kind': 'point', 'value': [4., 4.]}}).elements[loc]
    assert before['state'] == after['state'] == 'defined'
    assert before['value'] != after['value']


def test_affine_locus_with_a_path_consumer_is_not_retyped():
    doc, items = imported(affine_locus_scene(dependent=True))
    assert doc['elements'][eid(items, 'loc')]['type'] == 'locus'
    assert items['loc']['reason'] == 'value_unchecked'


def test_circular_locus_is_closed_and_controls_visibility_without_faking_gliders():
    doc, items = imported(circular_locus_scene())
    loc = eid(items, 'loc')
    assert loc == eid(imported(circular_locus_scene())[1], 'loc')
    assert items['loc']['category'] == 'editable'
    assert doc['appearance'][loc]['overrides']['stroke'] == '#142137'
    ev = native.evaluate(doc)
    value = ev.elements[loc]['value']
    assert value['closed'] and value['range'] == [0, math.tau] and all(value['points'])
    center = (2/3, 0.)
    r = math.dist(center, value['points'][0])
    assert r > .1
    assert all(math.dist(center, p) == pytest.approx(r) for p in value['points'])
    assert value['points'][0] == pytest.approx(value['points'][len(value['points'])//2])
    tm = timeline({'t': 0, 'hide': [loc]}, {'t': 1, 'show': [loc]})
    assert not native.sample_timeline(doc, tm, 0)['visible'][loc]
    assert native.sample_timeline(doc, tm, 1)['visible'][loc]
    saved = native.resolve_paint(doc)['elements'][loc]
    assert saved['drawn'] and saved['stroke']['color'] == '#142137' and saved['z'] > 300
    assert not native.resolve_paint(doc, t=0, timeline=tm)['elements'][loc]['drawn']
    shown = native.resolve_paint(doc, t=1, timeline=tm)['elements'][loc]
    assert shown['drawn'] and shown['stroke'] == saved['stroke'] and shown['z'] == saved['z']
    assert len({tuple(items[n]['ggb_value']['value']) for n in ('M', 'N', 'O')}) == 1
    assert len({doc['inputs'][eid(items, n)]['value'] for n in ('M', 'N', 'O')}) == 1
    assert all(items[n]['reason'] == 'value_mismatch' for n in ('M', 'N', 'O', 'zero', 'C0'))
    assert 'проекцией' in items['M']['detail']
    assert 'нулевого радиуса' in items['zero']['detail']
    assert 'неопределённой' in items['C0']['detail']
    assert ev.elements[eid(items, 'zero')]['state'] == 'undefined'
    assert ev.elements[eid(items, 'C0')]['reason'] == 'upstream'


def test_finer_saved_chord_is_admitted_by_the_proved_circular_cap():
    _, items = imported(circular_locus_scene(chord_steps=.8))
    for label in ('M', 'N', 'O'):
        e = items[label]
        assert e['value_check'] == 'passed'
        assert math.dist(e['ggb_value']['value'], e['native_value']['value']) > 1.6e-5


def test_circle_and_transitive_consumers_are_rechecked_after_locus_lowering():
    m = (1.1552480731754653, -1.354031403466607)
    q = (1.1552480731754653, -1.3540314018666069)
    body = (circular_locus_scene(gliders=False, chord_steps=.8)
            + command('Point', ['loc'], ['M']) + point('M', *m) + point('Q', *q)
            + command('Circle', ['M', 'Q'], ['cc']) + element('conic', 'cc', extra=_matrix(m, math.dist(m, q)))
            + command('Center', ['cc'], ['Down1']) + point('Down1', *m)
            + command('Midpoint', ['Down1', 'A0'], ['Down2']) + point('Down2', (m[0]-1)/2, m[1]/2))
    doc, items = imported(body)
    assert items['loc']['category'] == items['M']['category'] == 'editable'
    ev = native.evaluate(doc)
    for label, reason in [('cc', 'nonpositive_radius'), ('Down1', 'upstream'), ('Down2', 'upstream')]:
        r = ev.elements[eid(items, label)]
        assert (r['state'], r['reason']) == ('undefined', reason)
        assert (items[label]['category'], items[label]['value_check']) == ('differs', 'failed')
        assert 'native_value' not in items[label] and 'delta' not in items[label]


def late_scale_locus_scene():
    m = (1.1552480731754653, -1.354031403466607)
    q = (1.1552480731754653, -1.354031393466607)
    return (circular_locus_scene(gliders=False, chord_steps=.8)
            + command('Point', ['loc'], ['M']) + point('M', *m) + point('Q', *q)
            + command('Circle', ['M', 'Q'], ['cc']) + element('conic', 'cc', extra=_matrix(m, math.dist(m, q)))
            + command('Center', ['cc'], ['Down1']) + point('Down1', *m)
            + command('Midpoint', ['Down1', 'A0'], ['Down2']) + point('Down2', (m[0]-1)/2, m[1]/2)
            + text('note', '"note"', latex=False, anchor='<startPoint x="98.972287123005" y="0" z="1"/>'))


def test_locus_dependants_use_the_final_text_anchor_scale():
    doc, items = imported(late_scale_locus_scene())
    assert all(items[label]['category'] == 'editable' for label in ('loc', 'M', 'note'))
    ev = native.evaluate(doc)
    assert ev.tolerances.decide_length == pytest.approx(9.9999998282e-9, abs=1e-18)
    for label, reason in [('cc', 'nonpositive_radius'), ('Down1', 'upstream'), ('Down2', 'upstream')]:
        r = ev.elements[eid(items, label)]
        assert (r['state'], r['reason']) == ('undefined', reason)
        assert (items[label]['category'], items[label]['value_check']) == ('differs', 'failed')
        assert 'native_value' not in items[label] and 'delta' not in items[label]


def test_locus_report_uses_the_returned_document_without_further_edits(monkeypatch):
    from animageo.native.convert.ggb_locus_proofs import _Source

    kernel = importlib.import_module('animageo.native.kernel.evaluate')
    evaluate, finish = kernel.evaluate, _Source.finish
    checking = False
    evaluated = []

    def finish_report(source, *args):
        nonlocal checking
        checking = True
        try:
            return finish(source, *args)
        finally:
            checking = False

    def remember(doc, **kwargs):
        if checking:
            evaluated.append(copy.deepcopy(native.dump(doc)))
        return evaluate(doc, **kwargs)

    monkeypatch.setattr(_Source, 'finish', finish_report)
    monkeypatch.setattr(kernel, 'evaluate', remember)
    doc, _ = imported(late_scale_locus_scene())
    assert evaluated == [native.dump(doc)]


def test_zero_radius_diagnostic_combines_gliders_from_two_verified_loci():
    body = circular_locus_scene(deep_zero=True)
    glider = command('Point', ['loc'], ['O'])
    body = body.replace(glider, command('Locus', ['T', 'F0'], ['other']) + element('locus', 'other')
                        + command('Point', ['other'], ['O']))
    doc, items = imported(body)
    assert items['loc']['category'] == items['other']['category'] == 'editable'
    ev = native.evaluate(doc)
    for label in ('zero', 'C0', 'Down1', 'Down2'):
        assert ev.elements[eid(items, label)]['state'] == 'undefined'
        assert items[label]['category'] == 'differs'
        assert 'нулевого радиуса' in items[label]['detail']


@pytest.mark.parametrize('midpoint_gliders', [('O',), ('M', 'N', 'O')])
def test_zero_radius_diagnostic_includes_midpoint_locus_proofs(midpoint_gliders):
    doc, items = imported(circular_locus_scene(deep_zero=True, midpoint_gliders=midpoint_gliders))
    assert items['simple']['category'] == 'editable'
    assert items['simple']['value_check'] == 'passed'
    if len(midpoint_gliders) == 1:
        assert items['loc']['category'] == 'editable'
        assert items['loc']['value_check'] == 'passed'
    else:
        assert 'loc' not in items
    states = native.evaluate(doc).elements
    for label in ('zero', 'C0', 'Down1', 'Down2'):
        assert states[eid(items, label)]['state'] == 'undefined'
        assert items[label]['reason'] == 'value_mismatch'
        assert 'нулевого радиуса' in items[label].get('detail', '')


def test_zero_radius_diagnostic_reaches_all_undefined_descendants():
    doc, items = imported(circular_locus_scene(deep_zero=True))
    ev = native.evaluate(doc)
    assert ev.elements[eid(items, 'zero')]['state'] == 'undefined'
    for label in ('C0', 'Down1', 'Down2'):
        assert ev.elements[eid(items, label)]['reason'] == 'upstream'
        assert items[label]['category'] == 'differs'
        assert 'окружности нулевого радиуса' in items[label]['detail']


def test_affine_proof_does_not_change_the_type_if_the_image_collapses_later():
    doc, items = imported(affine_locus_scene())
    ev = native.evaluate(doc, inputs={eid(items, 'C'): {'kind': 'point', 'value': [2., 2*math.sqrt(3)]}})
    assert ev.elements[eid(items, 'T')]['state'] == 'defined'
    assert ev.elements[eid(items, 'loc')]['reason'] == 'coincident_points'


def test_circular_locus_with_an_undefined_original_sample_remains_unchecked():
    doc, items = imported(circular_locus_scene(gliders=False, anchors=((0., 0.), (0., 0.), (math.sqrt(3), 1.))))
    assert items['T']['value_check'] == 'passed'
    assert native.evaluate(doc).elements[eid(items, 'loc')]['value']['points'][0] is None
    assert items['loc']['reason'] == 'value_unchecked'


def test_verified_circular_locus_can_degenerate_after_import():
    doc, items = imported(circular_locus_scene())
    overrides = {eid(items, f'A{k}'): {'kind': 'point', 'value': [0., 0.]} for k in range(3)}
    states = native.evaluate(doc, inputs=overrides).elements
    assert states[eid(items, 'loc')]['state'] == 'defined'
    assert states[eid(items, 'M')]['reason'] == 'degenerate_locus'
    states = native.evaluate(doc, inputs={eid(items, 'E'): {'kind': 'point', 'value': [0., 0.]}}).elements
    assert states[eid(items, 'loc')]['reason'] == 'upstream'
