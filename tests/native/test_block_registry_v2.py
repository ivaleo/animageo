"""Compatibility gates for the versioned text.block argument."""
import copy
import json
from pathlib import Path

import pytest

from animageo import native
from animageo.native.document import raise_registry_version
from tests.native.test_native_text_block import block_doc

VERSION_PATH = '/operations/op_t/args/content/value/version'


def v2_block(registry='1.16'):
    content = {'version': 'text-block/v2', 'paragraphs': [
        {'runs': [
            {'kind': 'text', 'text': 'Площадь − ', 'bold': True, 'italic': True, 'size': 1.2},
            {'kind': 'inline_math', 'latex': r'\frac{1}{2}'},
            {'kind': 'break'},
            {'kind': 'display_math', 'latex': r'\sqrt9', 'size': 2},
        ]},
        {'runs': []},
    ]}
    doc = block_doc()
    doc['operationRegistryVersion'] = registry
    doc['operations']['op_t']['args']['content']['value'] = content
    return doc, content


def test_block_v2_registry_is_raised_without_changing_v1():
    v1 = block_doc()
    before = copy.deepcopy(v1)
    assert native.min_registry_version(v1) == '1.14'
    raise_registry_version(v1)
    assert v1 == before

    v2, _ = v2_block('1.15')
    assert native.min_registry_version(v2) == '1.16'
    raise_registry_version(v2)
    assert v2['operationRegistryVersion'] == '1.16'
    v2['operationRegistryVersion'] = '1.20'
    raise_registry_version(v2)
    assert v2['operationRegistryVersion'] == '1.20'


@pytest.mark.parametrize('version', ['1.13', '1.14', '1.15'])
def test_v2_refusal_reports_content_path(version, tmp_path):
    doc, _ = v2_block(version)
    issues = native.validate(doc)
    assert [(i.code, i.path, i.severity, i.operationId) for i in issues] == [
        ('needs_newer_registry', VERSION_PATH, 'error', 'op_t'),
    ]
    state = native.evaluate(doc).elements['t']
    assert (state['state'], state['reason']) == ('error', 'newer_registry')
    path = tmp_path / 'refused.svg'
    with pytest.raises(ValueError, match='1.16'):
        native.render(doc, out=path)
    assert not path.exists()


def test_v2_round_trip_and_value():
    doc, content = v2_block()
    loaded = native.load(native.dumps(doc))
    assert native.validate(loaded) == []
    assert native.dump(loaded) == doc
    state = native.evaluate(loaded).elements['t']
    assert state['state'] == 'defined'
    assert state['value']['content'] == content
    assert state['value']['text'] == r'Площадь − \frac{1}{2}' + '\n' + r'\sqrt9' + '\n\n'


def test_unknown_content_version_refused_even_by_nonstrict_load():
    doc, content = v2_block()
    content['version'] = 'text-block/v3'
    loaded = native.load(doc, strict=False)
    assert [(i.code, i.path) for i in loaded.schema_issues] == [
        ('needs_newer_registry', VERSION_PATH),
    ]
    with pytest.raises(native.LoadError) as strict:
        native.load(doc)
    assert strict.value.issues == list(loaded.schema_issues)
    assert native.validate(loaded) == strict.value.issues
    with pytest.raises(native.LoadError):
        native.evaluate(loaded)


def test_nested_formula_issue_path():
    doc, content = v2_block()
    content['paragraphs'][0]['runs'][1]['latex'] = r'x^{}'
    issues = native.validate(doc)
    assert [(i.code, i.path, i.operationId) for i in issues] == [
        ('invalid_formula', '/operations/op_t/args/content/value/paragraphs/0/runs/1/latex', 'op_t'),
    ]


@pytest.fixture(scope='module')
def construction_schema():
    jsonschema = pytest.importorskip('jsonschema')
    schema = Path('animageo/native/schema/construction.v1.schema.json')
    return jsonschema.Draft202012Validator(json.loads(schema.read_text()))


def test_construction_schema_accepts_both_content_versions(construction_schema):
    assert construction_schema.is_valid(block_doc('Старый блок'))
    assert construction_schema.is_valid(v2_block()[0])


@pytest.mark.parametrize('run', [
    {'kind': 'text', 'text': '', 'bold': True},
    {'kind': 'text', 'text': 'abc', 'italic': 1},
    {'kind': 'text', 'text': 'abc', 'html': '<b>abc</b>'},
    {'kind': 'break', 'size': 2},
    {'kind': 'inline_math', 'latex': 'x', 'italic': False},
    {'kind': 'display_math', 'latex': 'x', 'size': 4.01},
    {'kind': 'inline_math', 'latex': 'x' * 1001},
    {'kind': 'display_math', 'latex': 'x\0y'},
])
def test_construction_schema_rejects_invalid_v2_run(construction_schema, run):
    doc, content = v2_block()
    assert construction_schema.is_valid(doc)
    content['paragraphs'][0]['runs'][0] = run
    assert not construction_schema.is_valid(doc)


def test_redefine_keeps_block_id_and_versions_each_snapshot():
    before = block_doc('Площадь')
    snapshot = native.load(before)
    replacement, _ = v2_block()
    new_op = {'op': 'text.block', 'args': replacement['operations']['op_t']['args']}

    first = native.redefine(snapshot, 'op_t', new_op).document
    second = native.redefine(first, 'op_t', new_op).document
    assert native.dump(first) == native.dump(second) == replacement
    assert native.dump(snapshot) == before

    # The edit primitive preserves the raised registry. A saved snapshot
    # preserves the original version and element IDs.
    old_op = {'op': 'text.block', 'args': before['operations']['op_t']['args']}
    restored_content = native.redefine(second, 'op_t', old_op).document
    assert native.dump(restored_content) == dict(before, operationRegistryVersion='1.16')
    assert native.dump(native.load(native.dumps(snapshot))) == before


def test_redefine_rejects_bad_formula_without_mutating_document():
    doc = native.load(block_doc('Площадь'))
    before = native.dumps(doc)
    replacement, content = v2_block()
    content['paragraphs'][0]['runs'][1]['latex'] = r'\frac{1}{}'
    new_op = {'op': 'text.block', 'args': replacement['operations']['op_t']['args']}
    with pytest.raises(native.EditError) as refused:
        native.redefine(doc, 'op_t', new_op)
    assert 'invalid_formula' in {i.code for i in refused.value.issues}
    assert native.dumps(doc) == before
