"""Reports of the translator: the common one of ``from_construction`` and
``import_report.v1`` of ``from_ggb`` (plan L5 §3.4 p. 6, §3.5).

Categories (W6 §0.1): ``editable`` — an operation of the registry whose value
matches (``value_check = passed``) or a free input taken from the source as
is; ``differs`` — translated, but the value does not match or is not checked
(decision 12: ``not_checked`` of a dependent is ``differs``; a free input
whose value fails the check — a point at infinity, a slider the kernel does
not hold — is ``differs`` too, 1.10.0a2); ``picture`` — not
translated, with a value the web can place statically (a point, a segment, a
polygon, a text), unless it depends on an unsupported object; ``unsupported``
— not translated, with a reason; ``closure`` — depends (through a chain) on an
object unavailable to native geometry (reason ``depends_on_unsupported``).
``interactive`` and ``ink`` are report-only categories. An ink path may be
kept as a picture of the saved stroke without a live producer.
"""
from __future__ import annotations

from collections import Counter
from math import isfinite

__all__ = ['REPORT_FORMAT', 'REPORT_VERSION', 'CATEGORIES', 'REASONS', 'DROPPED_KINDS', 'categorize', 'settle',
           'report_problems', 'construction_report']

REPORT_FORMAT = 'animageo.import_report'
REPORT_VERSION = 1
_BASE_CATEGORIES = ('editable', 'picture', 'unsupported', 'closure', 'differs')
CATEGORIES = (*_BASE_CATEGORIES, 'interactive', 'ink')
REASONS = ('no_registry_op', 'random_point', 'formula_unsupported', 'dynamic_topology', 'style_only', 'script',
           '3d', 'cas', 'spreadsheet', 'image', 'latex_macros', 'fixed_text', 'web_capability_missing',
           'depends_on_unsupported', 'value_mismatch', 'unsupported_signature', 'list', 'macro', 'ui_object',
           'parse_error', 'slot_ambiguous', 'value_unchecked', 'ink_budget_exceeded', 'ink_style_invalid')
DROPPED_KINDS = ('script', 'animation', 'conditional_visibility', 'dynamic_color', 'layers', '3d', 'spreadsheet',
                 'cas', 'image', 'ink')


def _nonfinite(value):
    if isinstance(value, float):
        return not isfinite(value)
    if isinstance(value, dict):
        return any(map(_nonfinite, value.values()))
    if isinstance(value, (list, tuple)):
        return any(map(_nonfinite, value))
    return False


def _sanitize_report_element(item, warnings):
    """Omit non-finite optional values, keeping each legacy style field independent."""
    def drop_at(data, key, path):
        if _nonfinite(data[key]):
            del data[key]
            warnings.append({'code': 'nonfinite_report_value_dropped', 'ggb_name': item['ggb_name'], 'detail': path})

    for key in list(item):
        if key == 'ggb_style':
            style = item[key]
            for field in list(style):
                drop_at(style, field, f'ggb_style.{field}')
            if not style:
                del item[key]
        else:
            drop_at(item, key, key)


def omitted_ggb_parts(info):
    """Named source parts absent from a carried object's native appearance."""
    name = info['label']
    kind = info['type']
    decoration = info.get('decoration', 0)
    if (kind == 'segment' and decoration in range(1, 7)
            or kind == 'angle' and decoration in range(1, 8)):
        yield {'code': 'decoration_dropped', 'ggb_name': name,
               'detail': 'The source mark is not applied to the object in the candidate document.'}
    if kind == 'angle' and info.get('arc_size') is not None:
        yield {'code': 'arc_size_dropped', 'ggb_name': name,
               'detail': 'The source arc size is not applied; native computes the angle marker size from the style.'}


def categorize(entries: list) -> list:
    """Set ``category`` and ``reason`` of report ``entries`` in source order.

    Each entry has ``name``, ``depends_on`` (names of entries), ``status``
    (``translated`` | ``untranslated``), ``reason`` (own reason when
    untranslated), ``free``, ``value_check``, ``placeable`` (the web can place
    its value) and ``picture_reason`` (``latex_macros`` / ``fixed_text`` of a
    text). The entries are taken dependencies first (a damaged file may name
    a dependency after its dependent; a cycle keeps the source order); the
    list keeps its order.
    """
    by_name = {}
    tainted = set()             # names with an unsupported ancestor (through any chain, pictures included)
    for e in _dependency_order(entries):
        if 'ink' in e:
            e.update(category='ink', status='untranslated', reason=None, detail=None, native_ids=[],
                     value_check='not_checked')
            by_name[e['name']] = e
            continue
        deps = [by_name[d] for d in e['depends_on'] if d in by_name]
        unsupported_above = any(d['category'] in ('unsupported', 'ink') or d['name'] in tainted for d in deps)
        if unsupported_above:
            tainted.add(e['name'])
        if e['status'] == 'translated':
            if any(d['category'] in ('unsupported', 'closure', 'picture', 'ink') for d in deps):
                # its input is not in the document: it cannot be translated after all
                e['status'] = 'untranslated'
                e['reason'] = 'depends_on_unsupported'
            elif e['value_check'] == 'passed' or e.get('free') and e['value_check'] != 'failed':
                e['category'], e['reason'] = 'editable', None
            else:
                e['category'] = 'differs'
                if e['value_check'] == 'failed':
                    e['reason'] = e.get('reason') if e.get('reason') == 'slot_ambiguous' else 'value_mismatch'
                else:
                    e['reason'] = 'value_unchecked'
        if e['status'] != 'translated':
            if unsupported_above:
                e['category'], e['reason'] = 'closure', 'depends_on_unsupported'
            elif e.get('placeable'):
                # a dependent of a picture keeps depends_on_unsupported: its input is not in the document
                e['category'] = 'picture'
                e['reason'] = e.get('picture_reason') or e['reason'] or 'no_registry_op'
            else:
                e['category'] = 'unsupported'
                e['reason'] = e['reason'] or 'no_registry_op'
            e['native_ids'] = []
            if e['category'] in ('unsupported', 'closure', 'picture'):
                e['value_check'] = 'not_checked'
        by_name[e['name']] = e
    return entries


def _dependency_order(entries: list) -> list:
    """``entries`` with every entry after the entries it depends on (stable;
    the entries of a cycle follow in source order)."""
    names = {e['name'] for e in entries}
    pending = {e['name']: {d for d in e['depends_on'] if d in names and d != e['name']} for e in entries}
    done: set = set()
    out = []
    rest = list(entries)
    while rest:
        ready = [e for e in rest if pending[e['name']] <= done]
        if not ready:                    # a cycle: its first entry goes on
            ready = rest[:1]
        for e in ready:
            done.add(e['name'])
            out.append(e)
        taken = {id(e) for e in ready}
        rest = [e for e in rest if id(e) not in taken]
    return out


def settle(entries: list, refs_of=None) -> list:
    """After :func:`categorize`: make the categories obey the rules of
    :func:`report_problems` whatever the graph (cycles, a dependency the
    report does not name). ``refs_of(native_id)`` — the native IDs the
    element's operation refers to (``None`` — no document check): an
    editable or differing entry whose operation refers to an element not
    carried over is not carried over either. A sound file is unchanged."""
    for _ in range(2 * len(entries) + 5):
        changed = False
        elements = [{'ggb_name': e['name'], 'category': e['category'], 'depends_on': e['depends_on']}
                    for e in entries]
        expected = _closure_names(elements)
        for e in entries:
            if e['name'] in expected and e['category'] not in ('closure', 'picture'):
                _drop(e, 'closure')
                changed = True
            elif e['category'] == 'closure' and e['name'] not in expected:
                _drop(e, 'unsupported')
                changed = True
        if refs_of is not None:
            keep = {nid for e in entries if e['category'] in ('editable', 'differs') for nid in e['native_ids']}
            for e in entries:
                if e['category'] in ('editable', 'differs') and any(
                        r not in keep for nid in e['native_ids'] for r in refs_of(nid)):
                    keep.difference_update(e['native_ids'])
                    _drop(e, 'picture' if e.get('placeable') else 'unsupported')
                    changed = True
        if not changed:
            return entries
    raise RuntimeError('import report: the categories do not settle')


def _drop(e: dict, category: str) -> None:
    e['status'] = 'untranslated'
    e['category'] = category
    e['reason'] = 'depends_on_unsupported'
    e['native_ids'] = []
    e['value_check'] = 'not_checked'


def _closure_names(elements: list) -> set:
    roots = {e['ggb_name'] for e in elements if e['category'] in ('unsupported', 'ink')}
    dependents: dict = {}
    for e in elements:
        for dep in e['depends_on']:
            dependents.setdefault(dep, []).append(e['ggb_name'])
    seen: set = set()
    stack = list(roots)
    while stack:
        name = stack.pop()
        for child in dependents.get(name, ()):
            if child not in seen and child not in roots:
                seen.add(child)
                stack.append(child)
    return seen


def report_problems(report: dict, document: dict | None = None) -> list:
    """Consistency of an ``import_report.v1`` (the rules of the web's
    ``import_report.py``, plus the categories of the library): every object
    once, the summary, known dependencies, the closure is exactly the
    dependents of unavailable native objects, zero falsely editable, a native element
    of one object only, every ``native_ids`` of editable/differs in the document."""
    out = []
    if report.get('format') != REPORT_FORMAT or report.get('version') != REPORT_VERSION:
        out.append('format/version')
    elements = report.get('elements', [])
    names = [e['ggb_name'] for e in elements]
    doubled = sorted(n for n, k in Counter(names).items() if k > 1)
    if doubled:
        out.append(f'objects in several entries: {doubled[:5]}')
    if len(elements) != report['source']['objects']:
        out.append(f'{len(elements)} entries, {report["source"]["objects"]} objects')
    counted = Counter(e['category'] for e in elements)
    for cat in CATEGORIES:
        fallback = None if cat in _BASE_CATEGORIES else 0
        if report['summary'].get(cat, fallback) != counted.get(cat, 0):
            out.append(f'summary {cat}')
    known = set(names)
    for e in elements:
        if e['category'] not in CATEGORIES:
            out.append(f'{e["ggb_name"]}: category {e["category"]}')
        if e.get('reason') is not None and e['reason'] not in REASONS:
            out.append(f'{e["ggb_name"]}: reason {e["reason"]}')
        if any(d not in known for d in e['depends_on']):
            out.append(f'{e["ggb_name"]}: unknown dependency')
        if e['ggb_name'] in e['depends_on']:
            out.append(f'{e["ggb_name"]}: depends on itself')
        if e['category'] in ('unsupported', 'closure') and (not e.get('reason') or e['native_ids']):
            out.append(f'{e["ggb_name"]}: {e["category"]} needs a reason and no native_ids')
        if e['category'] in ('editable', 'differs') and not e['native_ids']:
            out.append(f'{e["ggb_name"]}: {e["category"]} without native_ids')
        if e['category'] == 'editable' and e['value_check'] != 'passed':
            out.append(f'{e["ggb_name"]}: editable without value_check passed')
        if e['category'] == 'differs' and e['value_check'] == 'passed':
            out.append(f'{e["ggb_name"]}: differs with value_check passed')
        if e['category'] in ('interactive', 'ink') and (e['native_ids'] or e['value_check'] != 'not_checked'):
            out.append(f'{e["ggb_name"]}: report-only object cannot have native geometry')
        if (e['category'] == 'ink') != ('ink' in e):
            out.append(f'{e["ggb_name"]}: ink category/payload mismatch')
    from .ggb_buttons import button_problems
    out.extend(button_problems(elements, document))
    from .ggb_report import boolean_dependents_of, interactivity_of
    if 'boolean_dependents' in report and report['boolean_dependents'] != boolean_dependents_of(elements):
        out.append('boolean_dependents does not match the visibility references')
    if 'interactivity' in report and report['interactivity'] != interactivity_of(
            elements, {d['kind'] for d in report['dropped']}, document):
        out.append('interactivity does not match the report')
    types = dict(zip(names, (e.get('ggb_type') for e in elements)))
    for e in elements:
        refs = e.get('visibility_condition', {}).get('refs', ())
        if any(types.get(ref['ggb_name']) != ref['ggb_type'] for ref in refs):
            out.append(f'{e["ggb_name"]}: unknown or mistyped visibility reference')
    expected = _closure_names(elements)
    for e in elements:
        if e['category'] == 'closure' and e['ggb_name'] not in expected:
            out.append(f'{e["ggb_name"]}: closure without an unavailable native ancestor')
        if e['ggb_name'] in expected and e['category'] not in ('closure', 'picture'):
            out.append(f'{e["ggb_name"]}: depends on unavailable native geometry, category {e["category"]}')
    owners: dict = {}
    for e in elements:
        for nid in e['native_ids']:
            if nid in owners:
                out.append(f'native element {nid} of two objects')
            owners[nid] = e['ggb_name']
    if document is not None:
        missing = [nid for e in elements if e['category'] in ('editable', 'differs') for nid in e['native_ids']
                   if nid not in document.get('elements', {})]
        if missing:
            out.append(f'native_ids not in the document: {missing[:3]}')
    elif any(e['category'] in ('editable', 'differs') for e in elements):
        out.append('no document, but editable objects')
    return out


def construction_report(translation, *, include_constants=False) -> dict:
    """The common report of :func:`from_construction`: ``{elements,
    untranslated, warnings}`` (plan §3.4 p. 6) by classic name."""
    entries = []
    for name in translation.names:
        rec = translation.records[name]
        deps = []
        for inp in rec.inputs:
            r = translation.records.get(inp)
            if r is not None and r.status != 'constant' and inp not in deps:
                deps.append(inp)
        entries.append({'name': name, 'depends_on': deps, 'status': 'translated' if rec.status == 'translated'
                        else 'untranslated', 'reason': rec.reason, 'free': rec.free, 'value_check': rec.value_check,
                        'placeable': False, 'native_ids': list(rec.native_ids)})
    categorize(entries)
    elements = []
    for e in entries:
        rec = translation.records[e['name']]
        item = {'name': rec.name, 'key': rec.key, 'display': rec.display, 'command': rec.command,
                'signature': rec.signature, 'category': e['category'], 'native_ids': e['native_ids'],
                'depends_on': e['depends_on'], 'value_check': e['value_check']}
        if e.get('reason'):
            item['reason'] = e['reason']
        if rec.detail:
            item['detail'] = rec.detail
        if rec.expected is not None and e['category'] in ('editable', 'differs'):
            item['expected'] = rec.expected
        if rec.native_value is not None and e['category'] in ('editable', 'differs'):
            item['native_value'] = rec.native_value
        if rec.delta is not None and e['category'] == 'differs':
            item['delta'] = rec.delta
        elements.append(item)
    untranslated = [{'name': i['name'], 'command': i['command'], 'signature': i['signature'],
                     'reason': i.get('reason'), **({'detail': i['detail']} if i.get('detail') else {})}
                    for i in elements if i['category'] in ('unsupported', 'closure', 'picture')]
    return {'elements': elements, 'untranslated': untranslated, 'warnings': list(translation.warnings)}
