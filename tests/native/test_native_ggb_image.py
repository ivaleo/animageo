"""Opt-in image import keeps only verified, portable PNGs in construction coordinates."""
import io
import json
import random
import zipfile
from xml.sax.saxutils import quoteattr

import pytest

from animageo import native
from tests.native.conftest import point_input
from tests.native.ggb_synth import element, ggb_bytes, point
from tests.native.png_synth import chunk, encoded, png
from tests.native.test_native_ggb_inline import eid
from tests.native.test_native_l5_ggb import NS, _check
from tests.native.test_native_tangency_import import producer

FILE = 'local/image.png'
A = '<startPoint number="0" exp="A"/>'
B = '<startPoint number="1" exp="B"/>'
LITERAL = '<startPoint number="0" x="-4" y="-2" z="2"/>'
BASE = point('A', -2., -1.) + point('B', 2., -1.)


def picture(name='I', *, file=FILE, anchors=A+B, extra='', show=True, layer=0, alpha=1.):
    tags = f'<file name={quoteattr(file)}/>' + anchors + extra
    return element('image', name, show=show, label_shown=False, alpha=alpha,
                   extra=tags).replace('<layer val="0"/>', f'<layer val="{layer}"/>')


def read(raw, **kw):
    doc, report = native.from_ggb(raw, id_namespace=NS, embed_images=True, **kw)
    _check(doc, report)
    return doc, {e['ggb_name']: e for e in report['elements']}, report


def test_embedded_image_is_opt_in_and_metadata_never_enters_the_document_or_the_report(tmp_path):
    raw = ggb_bytes(BASE + picture(), extra={FILE: png(before=chunk(b'tEXt', b'key\x00private-metadata'))})
    legacy, old = native.from_ggb(raw, id_namespace=NS)
    assert native.from_ggb(raw, id_namespace=NS, embed_images=False) == (legacy, old)
    assert old['elements'][-1]['reason'] == 'image'
    assert any(d['kind'] == 'image' for d in old['dropped'])
    assert native.has('from_ggb.embed_images')
    doc, rows, report = read(raw, style_input=True, view_defaults=True, live_controls=True)
    assert rows['I']['category'] == 'editable' and rows['I']['value_check'] == 'passed'
    assert rows['I']['depends_on'] == ['A', 'B']
    assert not any(d['kind'] == 'image' for d in report['dropped'])
    assert not any(w['code'].startswith('image_') for w in report['warnings'])
    image = eid(rows, 'I')
    op = producer(doc, rows, 'I')
    assert op['op'] == 'image.by_corners'
    assert doc['appearance'][image]['png'] == encoded()
    assert doc['appearance'][image]['overrides']['z_index'] == 0
    assert native.dumps(doc).count(encoded()) == 1 and encoded() not in json.dumps(report)
    assert FILE not in native.dumps(doc) + json.dumps(report)
    assert native.evaluate(doc).elements[image]['value'] == {
        'a': [-2., -1.], 'b': [2., -1.], 'widthPx': 2, 'heightPx': 2}
    assert native.evaluate(doc, inputs={eid(rows, 'B'): point_input(0., 0.)}).elements[image]['value']['b'] == [0., 0.]
    path = tmp_path / 'scene.ggb'
    path.write_bytes(raw)
    file_doc, _, _ = read(path, style_input=True, view_defaults=True, live_controls=True)
    assert file_doc == doc
    assert read(raw, mode='strict')[0]['appearance'][image]['png'] == encoded()


def test_literal_corner_is_a_private_owned_helper_with_visibility_and_lock_on_the_picture():
    raw = ggb_bytes(picture(anchors=B+LITERAL, show=False, layer=4,
                            extra='<inBackground val="false"/><fixed val="true"/>') + BASE,
                    extra={FILE: png(4, 1)})
    doc, rows, report = read(raw)
    assert [e['ggb_name'] for e in report['elements']] == ['I', 'A', 'B']
    assert rows['I']['depends_on'] == ['B']
    image = eid(rows, 'I')
    op = producer(doc, rows, 'I')
    helper = op['args']['a']['elementId']
    assert doc['elements'][helper]['origin'] == {'kind': 'auto', 'source': op['id']}
    assert doc['inputs'][helper] == point_input(-2., -1.)
    assert doc['appearance'][helper]['locked'] and not doc['appearance'][helper]['visible']
    assert doc['appearance'][image]['locked'] and not doc['appearance'][image]['visible']
    assert doc['appearance'][image]['overrides']['z_index'] == 400
    assert op['args']['b']['elementId'] == eid(rows, 'B')
    assert len(doc['elements']) == 4
    assert helper not in native.delete(doc, [image]).document.elements


@pytest.mark.parametrize('file', ['../image.png', 'local/../image.png', '/image.png', 'local//image.png',
                                   './image.png', 'C:/image.png', 'https://example.invalid/image.png',
                                   'file:///tmp/image.png', 'local\\other.png', 'image.png?x', 'image.svg'])
def test_unsafe_or_external_names_never_resolve_even_with_a_matching_member(file):
    raw = ggb_bytes(BASE + picture(file=file), extra={file: png()})
    doc, rows, report = read(raw)
    assert rows['I']['reason'] == 'image'
    assert len(doc['elements']) == 2 and not rows['I']['native_ids']
    assert any(w['code'] == 'image_invalid' and w['ggb_name'] == 'I' for w in report['warnings'])


@pytest.mark.parametrize('image,data,code', [
    (picture(), None, 'image_invalid'), (picture(), b'not png', 'image_invalid'),
    (picture(), png()[:-1], 'image_invalid'), (picture(), png(interlace=1), 'image_unsupported'),
    (picture(), png(4097, 1), 'image_budget_exceeded'),
    (picture(), png(before=chunk(b'tEXt', b'X'*(768*1024))), 'image_budget_exceeded'),
    (picture(anchors=A), png(), 'image_unsupported'), (picture(anchors=A+A), png(), 'image_unsupported'),
    (picture(anchors=LITERAL+B.replace('B', 'missing')), png(), 'image_unsupported'),
    (picture(anchors=A+B+'<startPoint number="2" exp="A"/>'), png(), 'image_unsupported'),
    (picture(anchors=LITERAL.replace('z="2"', 'z="0"')+B), png(), 'image_unsupported'),
    (picture(extra='<file name="other.png"/>'), png(), 'image_invalid'),
    (picture(extra='<inBackground val="true"/>'), png(), 'image_unsupported'),
    (picture(extra='<absoluteScreenLocation x="2" y="1"/>'), png(), 'image_unsupported'),
    (picture(extra='<centered val="true"/>'), png(), 'image_unsupported'),
    (picture(alpha=.5), png(), 'image_unsupported'),
], ids=lambda v: 'case' if not isinstance(v, str) or v.startswith('<') else v)
def test_refusals_drop_only_the_image_and_do_not_leave_helpers(image, data, code):
    doc, rows, report = read(ggb_bytes(BASE+image, extra={} if data is None else {FILE: data}))
    assert len(doc['elements']) == len(doc['operations']) == 2
    assert all(rows[k]['category'] == 'editable' for k in 'AB')
    assert rows['I']['reason'] == 'image' and rows['I']['category'] == 'unsupported'
    assert any(w['code'] == code and w['ggb_name'] == 'I' for w in report['warnings'])
    assert any(d['kind'] == 'image' and d['names'] == ['I'] for d in report['dropped'])


def test_duplicate_member_and_corrupt_entry_are_refused_locally():
    data = png()
    raw = io.BytesIO(ggb_bytes(BASE+picture(), extra={FILE: data}))
    with pytest.warns(UserWarning, match='Duplicate name'), zipfile.ZipFile(raw, 'a') as zf:
        zf.writestr(FILE, data)
    assert read(raw.getvalue())[1]['I']['reason'] == 'image'
    raw = io.BytesIO(ggb_bytes(BASE+picture()))
    with zipfile.ZipFile(raw, 'a', zipfile.ZIP_STORED) as zf:
        zf.writestr(FILE, data)
    assert read(raw.getvalue())[1]['I']['category'] == 'editable'
    bad = raw.getvalue().replace(data, data[:-1]+b'?')
    assert read(bad)[1]['I']['reason'] == 'image'


def test_repeated_member_consumes_the_combined_budget_in_source_order():
    rng = random.Random(23)
    data = png(400, 300, rows=b''.join(b'\0'+rng.randbytes(1600) for _ in range(300)))
    raw = ggb_bytes(BASE+picture()+picture('J')+picture('K', file='ok.png'), extra={FILE: data, 'ok.png': png()})
    doc, rows, report = read(raw)
    assert [rows[k]['category'] for k in 'IJK'] == ['editable', 'unsupported', 'editable']
    assert sum('png' in app for app in doc['appearance'].values()) == 2
    assert any(w['code'] == 'image_budget_exceeded' and w['ggb_name'] == 'J' for w in report['warnings'])
    assert [d for d in report['dropped'] if d['kind'] == 'image'] == [{'kind': 'image', 'count': 1, 'names': ['J']}]


def test_option_is_strictly_boolean_and_exposed_by_the_cli(tmp_path):
    from animageo.native.cli import main
    raw = ggb_bytes(BASE + picture(), extra={FILE: png()})
    with pytest.raises(ValueError, match='embed_images'):
        native.from_ggb(raw, id_namespace=NS, embed_images='1')
    source, output = tmp_path / 'test.ggb', tmp_path / 'doc.json'
    source.write_bytes(raw)
    assert main(['from-ggb', str(source), '--embed-images', '--namespace', str(NS), '-o', str(output)]) == 0
    assert any(app.get('png') == encoded() for app in native.load(output).data['appearance'].values())


@pytest.mark.parametrize('limit', ['bytes', 'pixels'])
def test_rejected_scanlines_consume_a_separate_decode_budget(limit, monkeypatch):
    import zlib

    from animageo.native import png as codec

    good = png()
    # Checksums, sizes and compression are valid. A filter of five
    # fails only after decompression, and must still cost one attempt.
    bad_rows = b'\x05' + b'\x00'*17
    damaged = png(rows=bad_rows)
    if limit == 'pixels':
        monkeypatch.setattr(codec, 'TOTAL_PIXELS', 12)
    else:
        monkeypatch.setattr(codec, 'MAX_BYTES', len(good) + 2*len(damaged))
    visits = []
    verify = codec._scanlines

    def count(data, width, height):
        visits.append(bytes(data))
        return verify(data, width, height)

    monkeypatch.setattr(codec, '_scanlines', count)
    files = {'good.png': good, 'new.png': good, 'one.png': damaged, 'two.png': damaged, 'three.png': damaged}
    order = [('I', 'good'), ('J', 'one'), ('K', 'one'), ('M', 'two'), ('N', 'three'),
             ('P', 'new'), ('Q', 'good')]
    doc, rows, report = read(ggb_bytes(BASE + ''.join(picture(name, file=base+'.png') for name, base in order),
                                      extra=files))
    warnings = {w['ggb_name']: w['code'] for w in report['warnings'] if w['code'].startswith('image_')}
    assert warnings == {'J': 'image_invalid', 'K': 'image_invalid', 'M': 'image_invalid',
                        'N': 'image_budget_exceeded', 'P': 'image_budget_exceeded'}
    assert all(rows[e]['category'] == 'editable' for e in ('I', 'Q', 'A', 'B'))
    assert len([entry for entry in doc['appearance'].values() if 'png' in entry]) == 2
    # The cached successful member is reusable after exhausting the
    # work budget. Only its extra stored copy spends the document budget.
    assert visits.count(zlib.compress(bad_rows)) == 2
