"""Source paint order is document data, not a geometry or style mutation."""
import json

import pytest

from animageo import native
from animageo.native.commands import parse_commands
from animageo.native.document import LoadError
from animageo.native.paint_fixtures import _Doc, _ggb_stroke_order, _rows
from tests.native.ggb_synth import command, element, ggb_bytes, line_style, point


def _overlap():
    d = _Doc('stroke-order').free('A', -2, 0).free('B', 1, 0).free('C', -1, 0).free('D', 2, 0)
    for name in ('a', 'z'):
        d.segment(name, 'A', 'B')
    return d.segment('m', 'C', 'D').doc


def _strokes(plan, ids):
    return [p['id'] for p in plan['partOrder'] if p['part'] == 'stroke' and p['id'] in ids]


def test_order_is_round_tripped_and_hashed():
    doc = _overlap()
    before = native.content_hash(doc)
    doc['elements']['z']['paintOrder'] = 0
    assert native.validate(doc) == []
    assert native.dump(native.load(json.dumps(doc))) == doc
    assert native.content_hash(doc) != before


@pytest.mark.parametrize('bad', [-1, True, False, None, 1.0, 0.5, '2'])
def test_order_must_be_a_nonnegative_integer(bad):
    doc = _overlap()
    doc['elements']['z']['paintOrder'] = bad
    with pytest.raises(LoadError, match=r'/elements/z/paintOrder.*integer'):
        native.load(doc)


def test_ranked_strokes_precede_unranked_strokes_in_same_tier():
    doc = _overlap()
    assert _strokes(native.resolve_paint(doc), 'azm') == ['a', 'm', 'z']
    doc['elements']['z']['paintOrder'] = 10
    doc['elements']['m']['paintOrder'] = 100
    plan = native.resolve_paint(doc)
    assert _strokes(plan, 'azm') == ['z', 'm', 'a']
    assert plan['elements']['z']['z'] == 5


def test_edit_stamps_only_new_elements_after_max_and_delete_keeps_order():
    base = _overlap()
    base['elements']['z']['paintOrder'] = 18
    base['elements']['a']['paintOrder'] = 9
    edited = parse_commands(native.print_commands(base).text + '\nP = (0, 2)\nQ = (3, 2)', base=base)
    assert not edited.issues
    by_name = {el['displayName']: el for el in edited.document.elements.values()}
    assert [by_name[k]['paintOrder'] for k in ('P', 'Q')] == [19, 20]
    assert by_name['z']['paintOrder'] == 18
    assert 'paintOrder' not in by_name['m']
    deleted = native.delete(edited.document, [by_name['P']['id']])
    assert deleted.document.elements[by_name['Q']['id']]['paintOrder'] == 20


@pytest.mark.parametrize('namespace', [1, 2])
def test_ggb_type_priority_beats_construction_order(namespace):
    from uuid import UUID

    decoration = line_style(opacity=255) + '<ordering val="0"/>'
    body = (point('A', -2, 0, show=False) + point('B', 2, 0, show=False) + point('O', 0, 0, show=False)
            + command('Line', ['A', 'B'], ['g']) + element('line', 'g', label_shown=False, extra=decoration)
            + command('Circle', ['O', 'B'], ['c'])
            + element('conic', 'c', label_shown=False, extra=line_style() + '<ordering val="42"/>'))
    doc, report = native.from_ggb(ggb_bytes(body), id_namespace=UUID(int=namespace))
    ids = {e['ggb_name']: e['native_ids'][0] for e in report['elements'] if e['native_ids']}
    assert sorted(e['paintOrder'] for e in doc['elements'].values()) == list(range(len(doc['elements'])))
    assert doc['elements'][ids['c']]['paintOrder'] < doc['elements'][ids['g']]['paintOrder']
    assert _strokes(native.resolve_paint(doc), {ids['c'], ids['g']}) == [ids['c'], ids['g']]


def test_source_slots_sort_numerically_not_by_attribute_order():
    from xml.etree import ElementTree as ET
    from animageo.native.convert.ggb import scan
    from animageo.native.convert.ggb_paint_order import apply_ggb_paint_order

    root = ET.fromstring('<geogebra><construction><command name="Polygon">'
                         '<input/><output a10="far" a2="near"/></command>'
                         '<element type="segment" label="far"/><element type="segment" label="near"/>'
                         '</construction></geogebra>')
    infos = scan(root)['elements']
    doc = {'elements': {i['label']: {'producer': {'operationId': 'one'}} for i in infos}}
    apply_ggb_paint_order(doc, [{'info': i, 'native_ids': [i['label']]} for i in infos])
    assert [doc['elements'][e]['paintOrder'] for e in ('near', 'far')] == [0, 1]


def test_automatic_mark_group_and_condition_helpers_get_new_ranks():
    d = _Doc('automatic-ranks').free('A', 0, 0).free('B', 4, 0).free('C', 0, 3)
    d.two('point.midpoint', 'M', 'A', 'B', 'point')
    d.doc['elements']['C']['paintOrder'] = 7
    marks = native.add_auto_marks(d.doc, ['op_M'])
    assert [marks.document.elements[e]['paintOrder'] for e in marks.elements] == [8, 9, 10]
    result = native.apply_condition(d.doc, {'mode': 'construct', 'source': 'panel',
        'statement': {'kind': 'on', 'point': {'ref': 'C'}, 'object': {'pair': ['A', 'B']}}},
        receiver='C', marks=False)
    assert result.refusal is None
    new = set(result.document.elements) - set(d.doc['elements'])
    assert [result.document.elements[e]['paintOrder'] for e in new] == [8]
    assert result.document.elements['C']['paintOrder'] == 7


@pytest.mark.parametrize('name,expected', [
    ('side-last-1', ['accent', 'edge']), ('side-last-2', ['accent', 'edge']),
    ('accent-last-1', ['edge', 'accent']), ('accent-last-2', ['edge', 'accent']),
    ('side-layer-top', ['accent', 'edge']),
    ('hidden-accent-shown-by-timeline', ['edge', 'accent']),
    ('partial-overlap-with-unranked-segment', ['c', 'b', 'a']),
])
def test_stroke_parity_witness(name, expected):
    row, = _rows(scene for scene in _ggb_stroke_order() if scene[0] == name)
    doc = row['document']
    if row['timeline'] is not None:
        assert all(doc['elements'][p['id']]['displayName'] != 'accent'
                   for p in native.resolve_paint(doc)['partOrder'])
    assert [doc['elements'][p['id']]['displayName'] for p in row['expect']['partOrder']] == expected


@pytest.mark.manim
def test_native_renderer_uses_the_same_rank():
    from animageo import AnimaGeoScene

    doc = _overlap()
    doc['elements']['z']['paintOrder'] = 1
    doc['elements']['a']['paintOrder'] = 2
    scene = AnimaGeoScene()
    scene.loadDocument(doc)
    strokes = [scene.native_names.by_name[mob._animageo_owner]
               for mob in scene._ordered_display_family()
               if getattr(mob, '_animageo_part', None) == 'stroke' and len(mob.points)]
    assert strokes == ['z', 'a', 'm']
