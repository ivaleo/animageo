"""Rebuild the mixed text-block/v2 corpus for both construction kernels."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from animageo.native.parity import generate_scene

OUT = Path(__file__).resolve().parents[2] / 'animageo/native/parity/v1/text_blocks'
FORMULAS = (
    r'\frac{1}{2}+\sqrt{9}', r'\angle ABC=90^{\circ}', r'S=\frac{ah}{2}', r'a_{1}^{2}+b_{2}^{2}=c^{2}',
    r'\frac{1+\sqrt{x}}{1-\frac{1}{y}}', r'x\in[0;1]', r'\alpha+\beta=\pi', r'\triangle ABC',
    r'\sqrt[3]{a^{2}+b^{2}}', r'\left(\frac{a}{b}\right)^{2}', r'AB\parallel CD', r'AM\perp BC',
    r'\sin^{2}x+\cos^{2}x=1', r'\vec{a}\cdot\vec{b}', r'\left|x-1\right|\leq 3', r'\overline{AB}=4',
    r'A_{1}B_{1}=2\sqrt{3}', r'\sum_{k=1}^{n}k=\frac{n(n+1)}{2}', r'x_{1,2}=\frac{-b\pm\sqrt{D}}{2a}',
    r'\angle C=45^{\circ}+\alpha', r'\frac12+\sqrt9',
)


def scene(i, formula):
    name = f'text_block_v2_{i:02d}'
    paragraphs = [{'runs': [
        {'kind': 'text', 'text': 'Условие', 'bold': True, 'size': 1.15},
        {'kind': 'break'},
        {'kind': 'text', 'text': 'Дано '},
        {'kind': 'inline_math', 'latex': formula, 'size': 1.1},
        {'kind': 'text', 'text': ' на рисунке.', 'italic': True},
    ]}]
    if i % 3 == 0:
        paragraphs.append({'runs': []})
    paragraphs.append({'runs': [
        {'kind': 'text', 'text': 'Проверка', 'bold': True, 'italic': True},
        {'kind': 'display_math', 'latex': formula, 'size': 1.25},
        {'kind': 'text', 'text': 'Знак минуса − рядом с текстом.', 'size': 0.85},
    ]})
    args = {
        'anchor': {'kind': 'ref', 'elementId': 'A'},
        'content': {'kind': 'text-block', 'value': {'version': 'text-block/v2', 'paragraphs': paragraphs}},
        'widthEm': {'kind': 'number', 'value': 8 if i in (18, 19) else 16 + i % 5},
        'size': {'kind': 'number', 'value': [0.9, 1, 1.1][i % 3]},
        'align': {'kind': 'string', 'value': ['left', 'center', 'right'][i % 3]},
    }
    document = {
        'format': 'animageo-construction/v1', 'documentId': name, 'operationRegistryVersion': '1.16',
        'operations': {}, 'elements': {}, 'inputs': {'A': {'kind': 'point', 'value': [-7.5, 5]}},
        'viewDefaults': {'bounds': [-9, -6, 9, 6]},
        'appearance': {'A': {'visible': False}, 't': {'overrides': {'font_size_px': 18 + i % 4 * 2}}},
    }
    for eid, op, inputs, kind in [('A', 'point.free', {}, 'point'), ('t', 'text.block', args, 'text')]:
        op_id = 'op_' + eid
        document['operations'][op_id] = {
            'id': op_id, 'op': op, 'args': inputs, 'outputs': [{'slot': kind, 'elementId': eid}]}
        document['elements'][eid] = {
            'id': eid, 'type': kind, 'displayName': eid, 'producer': {'operationId': op_id, 'slot': kind}}
    return {'format': 'animageo-parity/v1', 'id': name, 'document': document,
            'cases': [{'name': 'initial'}, {'name': 'move', 'inputs': {'A': {'kind': 'point', 'value': [-5, 3]}}}]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    options = parser.parse_args()
    for i, formula in enumerate(FORMULAS, start=1):
        fixture = generate_scene(scene(i, formula))
        path = OUT / (fixture['id'] + '.json')
        rendered = json.dumps(fixture, ensure_ascii=False, indent=2) + '\n'
        if options.check:
            if not path.is_file() or path.read_text(encoding='utf-8') != rendered:
                raise SystemExit(f'{path} differs')
        else:
            path.write_text(rendered, encoding='utf-8')
    print(f'{len(FORMULAS)} structured text fixtures')


if __name__ == '__main__':
    main()
