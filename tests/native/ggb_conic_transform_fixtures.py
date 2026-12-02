"""Build synthetic GGB similarity archives and their saved-value parity scenes."""
from __future__ import annotations

import argparse
import io
import json
import math
import zipfile
from pathlib import Path

from animageo import native
from animageo.native import parity
from animageo.native._fixture_compare import same_fixture
from tests.native.ggb_synth import command, element, expression, ggb_bytes, point
from tests.native.test_native_ggb_conic_transforms import similarity_body
from tests.native.test_native_ggb_conics import matrix
from tests.native.test_native_l5_ggb import NS

ROOT = Path(__file__).resolve().parents[2]
SOURCE_DIR = ROOT / 'tests/native/import/conic_transforms'
NAMES = ('ggb_conic_translate', 'ggb_conic_similarity', 'ggb_conic_transform_refusals')


def _equation(label, text, coefficients):
    return expression(label, text, 'conic') + matrix(label, coefficients)


def source(name):
    if name == 'ggb_conic_translate':
        body = _equation('q', '(3*(x-1)+4*(y+2))^2+4*(-4*(x-1)+3*(y+2))^2=400',
                         (73, 52, 25, -36, -145, 140))
        body += (point('A', 2., 1.) + point('B', 5., -3.)
                 + command('Vector', ['A', 'B'], ['v']) + element('vector', 'v', extra='<coords x="3" y="-4" z="0"/>')
                 + command('Translate', ['q', 'v'], ['T'])
                 + matrix('T', (-73, -52, -4368, 36, 508, -456)).replace('object="true"', 'object="false"')
                 + command('Center', ['T'], ['C']) + point('C', 4., -6.)
                 + command('Point', ['q'], ['Aq']) + point('Aq', 3.4, 1.2)
                 + command('Point', ['T'], ['Pt']) + point('Pt', 2.4, -4.8)
                 + point('L', 1., -10.) + point('R', 7., -2.)
                 + command('Line', ['L', 'R'], ['d'])
                 + element('line', 'd', extra='<coords x="-4" y="3" z="34"/>')
                 + command('Intersect', ['T', 'd'], ['I', 'J']) + point('I', 1.6, -9.2) + point('J', 6.4, -2.8))
        return body, [('zero', {'B': ('point', [2, 1])}), ('drag', {'B': ('point', [-4, 6])}), ('restored', {})]
    if name == 'ggb_conic_similarity':
        body = similarity_body()
        body += _equation('H', '4*(x-1)^2-9*(y+2)^2=36', (4, -9, -68, 0, -4, -18))
        body += command('Rotate', ['H', repr(math.pi / 2), 'C'], ['HR']) + matrix('HR', (-9, 4, -261, 0, 45, 0))
        body += _equation('Pa', 'x^2=4*y', (1, 0, 0, 0, 0, -2))
        body += command('Dilate', ['Pa', 'k', 'C'], ['DP']) + matrix('DP', (1, 0, 12, 0, -6, 4))
        body += _equation('Q', 'x^2+y^2=4', (1, 1, -4, 0, 0, 0))
        body += command('Rotate', ['Q', 'theta', 'C'], ['QR']) + matrix('QR', (1, 1, 6, 0, -3, 1))
        body += command('Circle', ['U', '2'], ['cr']) + matrix('cr', (1, 1, -4, 0, 0, 0))
        body += command('Vector', ['U', 'V'], ['w']) + element('vector', 'w', extra='<coords x="1" y="1" z="0"/>')
        body += command('Translate', ['cr', 'w'], ['TC']) + matrix('TC', (1, 1, -2, 0, -1, -1))
        return body, [('rotate_and_enlarge', {'theta': ('angle', math.pi), 'k': ('number', 2)}),
                      ('collapse', {'V': ('point', [0, 0]), 'k': ('number', 0)}), ('restored', {})]
    if name == 'ggb_conic_transform_refusals':
        body = (point('O', 0., 0.) + point('V', 1., 1.)
                + command('Vector', ['O', 'V'], ['v']) + element('vector', 'v', extra='<coords x="1" y="1" z="0"/>')
                + expression('f', 'x^2', 'function') + element('function', 'f')
                + expression('g', 'x^3+y^3=1', 'implicitpoly') + element('implicitpoly', 'g')
                + command('Rotate', ['f', '1', 'O'], ['R']) + element('curveCartesian', 'R')
                + command('Mirror', ['f', 'xAxis'], ['M']) + element('curveCartesian', 'M')
                + command('Translate', ['g', 'v'], ['T']) + element('implicitpoly', 'T'))
        return body, []
    raise KeyError(name)


def build(name):
    body, changes = source(name)
    raw = ggb_bytes(body)
    doc, report = native.from_ggb(raw, id_namespace=NS)
    assert doc is not None and native.validate(doc) == []
    ids = {e['ggb_name']: e['native_ids'][0] for e in report['elements'] if e['native_ids']}
    doc['documentId'] = name
    scene = {'format': 'animageo-parity/v1', 'id': name, 'document': doc,
             'cases': [{'name': 'saved'}] + [
                 {'name': title, 'inputs': {ids[n]: {'kind': kind, 'value': value}
                                           for n, (kind, value) in change.items()}}
                 for title, change in changes]}
    fixture = parity.generate_scene(scene)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        xml = archive.read('geogebra.xml').decode('utf-8')
    fixture['import'] = {'xml': xml, 'elements': [
        {k: e[k] for k in ('ggb_name', 'ggb_type', 'category', 'reason', 'detail', 'value_check', 'native_ids') if k in e}
        for e in report['elements']]}
    return raw, scene, fixture


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    mismatches = []
    for name in NAMES:
        raw, scene, fixture = build(name)
        for directory, value in ((SOURCE_DIR, raw), (ROOT / 'tests/native/import/scenes', scene),
                                  (ROOT / 'animageo/native/parity/v1/ggb', fixture)):
            path = directory / (name + ('.ggb' if isinstance(value, bytes) else '.json'))
            if args.check:
                if isinstance(value, bytes):
                    from tests.native.ggb_function_analysis_fixtures import same_archive
                    same = path.exists() and same_archive(path.read_bytes(), value)
                else:
                    same = path.exists() and same_fixture(json.loads(path.read_text()), value)
                if not same:
                    mismatches.append(path)
            else:
                directory.mkdir(parents=True, exist_ok=True)
                path.write_bytes(value if isinstance(value, bytes)
                                 else (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode())
    for path in mismatches:
        print(path.relative_to(ROOT))
    print(f'{len(NAMES)} source files and parity fixtures; {len(mismatches)} mismatches')
    return bool(mismatches)


if __name__ == '__main__':
    raise SystemExit(main())
