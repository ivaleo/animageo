"""1.11.0rc1 (L6 item 9): ``evaluate`` of 300 operations ≤ 50 ms (kernel spec
§16 L6), on two documents:

- the chain of the L0 contract (midpoints, lines, intersections);
- a mix of every operation of the registry: the parity scenes (and the
  fixtures of graphs, conics and GeoGebra imports) merged
  under prefixed IDs, chosen greedily to cover all ops, then filled to 300.
  A locus samples its mover (≈ 8–18 ms each, its own budget in
  ``test_native_l3a1_ops.py``), so the mix holds one locus.

CPU-time p95 of 20 runs, printed with ``pytest -s``. The registry mix
needs more than 300 operations to cover every operation type. Scale the
budget with the workload, not with the CI environment.
"""
import json
from pathlib import Path

import pytest

from animageo import native
from tests.budgets import cpu_p95
from tests.native.conftest import DocBuilder, ref
from tests.native.test_native_ggb_locus_grid import locus_doc
from tests.native.test_native_perf import chain_document

PARITY = Path(__file__).resolve().parents[2] / 'animageo' / 'native' / 'parity' / 'v1'
SCENES = PARITY / 'scenes'
CURVES = PARITY / 'curves'                            # registry 1.6: graphs and conics
BUDGET_S = 0.050
TARGET_OPS = 300


def _prefixed(value, prefix):
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if key in ('elementId', 'operationId', 'id') and isinstance(item, str):
                out[key] = prefix + item
            elif key in ('elementIds', 'operationIds') and isinstance(item, list):
                out[key] = [prefix + x for x in item]
            elif key == 'origin' and isinstance(item, dict) and isinstance(item.get('source'), str):
                out[key] = {**item, 'source': prefix + item['source']}     # the owner of a hidden helper
            else:
                out[key] = _prefixed(item, prefix)
        return out
    if isinstance(value, list):
        return [_prefixed(item, prefix) for item in value]
    return value


def _scenes():
    paths = (p for folder in (SCENES, CURVES, PARITY / 'text_blocks', PARITY / 'ggb')
             for p in sorted(folder.glob('*.json')))
    for path in paths:
        doc = json.loads(path.read_text(encoding='utf-8'))['document']
        if native.validate(doc):
            continue                                  # scenes of broken documents
        if not any(op['op'] == 'locus.of_point' for op in doc['operations'].values()):
            yield doc


def mix_document(target=TARGET_OPS):
    """Every op of the registry (one locus), ``target`` operations or more."""
    # A single sampled path serves both the explicit parameter and the
    # imported glider. Further scenes add no sampled movers.
    b = DocBuilder()
    b.doc = locus_doc()
    b.number('u', .25).op('op_R', 'point.on_locus', {'locus': ref('L'), 'parameter': ref('u')},
                          [('point', 'R', 'point')])
    doc = dict(b.doc, documentId='mix', operationRegistryVersion=native.__registry_version__, appearance={})
    covered = {o['op'] for o in doc['operations'].values()}
    used = 0

    def add(scene):
        nonlocal doc, used
        prefix = f's{used}_'
        trial = json.loads(json.dumps(doc))
        for section in ('operations', 'elements', 'inputs'):
            for key, value in scene.get(section, {}).items():
                item = _prefixed(value, prefix)
                if section == 'operations':
                    item.pop('seq', None)  # presentation order is local to each imported construction
                trial[section][prefix + key] = item
        for key, appearance in scene.get('appearance', {}).items():
            if 'png' in appearance:             # required by image.by_corners
                trial['appearance'][prefix + key] = {'png': appearance['png']}
        if native.validate(trial):
            return False
        doc, used = trial, used + 1
        return True

    def missing(scene):
        return {op['op'] for op in scene['operations'].values()} - covered

    remaining = list(_scenes())
    while remaining:                                 # cover: most new ops first
        best = max(remaining, key=lambda s: (len(missing(s)), -len(s['operations'])))
        gain = missing(best)
        if not gain:
            break
        remaining.remove(best)
        if add(best):
            covered |= gain
    for scene in remaining:
        if len(doc['operations']) >= target:
            break
        add(scene)
    return doc


@pytest.fixture(scope='module')
def mix():
    return native.load(mix_document())


def test_the_mix_covers_the_registry(mix):
    ops = {op['op'] for op in mix.operations.values()}
    assert ops == set(native.registry().ops)
    assert len(mix.operations) >= TARGET_OPS
    assert sum(op['op'] == 'locus.of_point' for op in mix.operations.values()) == 1


@pytest.mark.slow
def test_evaluate_300_operations_within_50_ms(mix, capsys):
    chain = native.load(chain_document())
    rows = []
    for name, doc in (('chain', chain), ('registry mix', mix)):
        ev = native.evaluate(doc)
        defined = sum(rec['state'] == 'defined' for rec in ev.elements.values())
        p95 = cpu_p95(lambda: native.evaluate(doc))
        n_ops = len(doc.operations)
        budget = BUDGET_S * max(1.0, n_ops / TARGET_OPS) if name == 'registry mix' else BUDGET_S
        rows.append((name, n_ops, defined, len(ev.elements), p95, budget))
    with capsys.disabled():
        for name, n_ops, defined, n_el, p95, budget in rows:
            print(f'\nnative.evaluate ({name}): {n_ops} ops, {defined}/{n_el} defined, '
                  f'CPU p95 {p95 * 1000:.1f} ms (budget {budget * 1000:.0f} ms)')
    for name, _n, _d, _e, p95, budget in rows:
        assert p95 <= budget, f'{name}: CPU p95 {p95 * 1000:.1f} ms > {budget * 1000:.0f} ms'
