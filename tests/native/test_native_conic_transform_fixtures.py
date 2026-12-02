"""Check the similarity fixtures against analytic geometry and source replay."""
import json
import math

import pytest

from animageo import native
from animageo.native import parity
from animageo.native._fixture_compare import same_fixture
from tests.native.conftest import NATIVE_DIR
from tests.native.ggb_conic_transform_fixtures import NAMES, ROOT, SOURCE_DIR, build
from tests.native.ggb_function_analysis_fixtures import same_archive


@pytest.mark.parametrize('name', NAMES)
def test_ggb_archives_scenes_and_oracles_reproduce(name):
    raw, scene, oracle = build(name)
    assert same_archive((SOURCE_DIR / (name + '.ggb')).read_bytes(), raw)
    assert scene == json.loads((ROOT / 'tests/native/import/scenes' / (name + '.json')).read_text())
    saved = json.loads((NATIVE_DIR / 'parity/v1/ggb' / (name + '.json')).read_text())
    assert same_fixture(saved, oracle)
    assert parity.verify_fixture(saved) == []
    elements = {e['ggb_name']: e for e in oracle['import']['elements']}
    doc = scene['document']

    def el(label):
        return doc['elements'][elements[label]['native_ids'][0]]

    if name == 'ggb_conic_translate':
        image = elements['T']
        assert image['value_check'] == 'passed'
        assert doc['appearance'][image['native_ids'][0]]['visible'] is False
        for label in ('C', 'Pt', 'I', 'J'):
            assert elements[label]['value_check'] == 'passed'
    elif name == 'ggb_conic_similarity':
        for label in ('HR', 'DP', 'QR'):
            assert el(label)['type'] == 'conic' and elements[label]['value_check'] == 'passed'
        assert el('TC')['type'] == 'circle' and elements['TC']['value_check'] == 'passed'
    else:
        assert all(elements[n]['category'] in ('unsupported', 'closure') for n in ('R', 'M', 'T'))
        assert not any(o['op'].startswith('transform.') for o in doc['operations'].values())


def test_native_fixture_analytic_values_and_versions():
    def fixture(name):
        return json.loads((NATIVE_DIR / 'parity/v1/curves' / (name + '.json')).read_text())

    trans = fixture('conic_translate_frame')
    assert native.min_registry_version(trans['document']) == '1.15'
    initial = trans['cases'][0]['expect']
    assert initial['center']['value'] == {'x': 4, 'y': -6}
    assert initial['image']['value'] == {'kind': 'ellipse', 'c': [4, -6], 'axis': [0.6, 0.8], 'a': 4, 'b': 2}
    assert initial['meet1']['value']['x'] == pytest.approx(4 - 20 / math.sqrt(73), abs=1e-9)
    assert trans['cases'][1]['expect']['image']['value']['c'] == [1, -2]

    cases = {c['name']: c['expect'] for c in fixture('conic_similarity_recovery')['cases']}
    assert cases['zero_length']['mirror_small']['reason'] == 'zero_length'
    assert cases['upstream']['mirror']['reason'] == 'upstream'
    assert cases['zero_factor']['image']['reason'] == 'invalid_parameter'
    assert cases['overflow']['image']['reason'] == 'non_finite'
    assert cases['far']['far']['value']['a'] == 0.125
    assert cases['saved'] == cases['restored']
    assert native.min_registry_version(fixture('registry_gate')['document']) == '1.4'
