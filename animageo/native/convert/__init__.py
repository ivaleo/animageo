"""Graph → operations: the classic ``Construction`` and ``.ggb`` files as
documents of ``animageo.native`` (kernel stage L5, plan L5 §3).

    doc, rep = native.from_construction(constr, mode="partial", id_namespace=ns)
    doc, rep = native.from_ggb("file.ggb", id_namespace=ns)       # rep — import_report.v1

One translator by the table ``dsl_map.json`` (:mod:`.mapping`) serves both
inputs. IDs are ``uuid5(id_namespace, key)`` (:mod:`.keys`). The modules of
this package import neither manim nor the classic code at import time;
``ggb_parser`` and ``lib_commands`` are loaded inside the functions.
"""
from __future__ import annotations

import contextlib
import copy
import logging

from ..document import min_registry_version
from .construction import ConvertError, Context, translate
from .ggb import ImportRefused, LIMITS
from .keys import namespace_of
from .mapping import MAP_FORMAT, dsl_map, map_problems
from .report import (CATEGORIES, REPORT_FORMAT, REPORT_VERSION, categorize, construction_report,
                     report_problems, settle, _sanitize_report_element)
from .style import GgbAppearancePatch, build_ggb_style_input, compile_ggb_appearance_style, resolve_ggb_appearance

__all__ = ['ConvertError', 'ImportRefused', 'LIMITS', 'MAP_FORMAT', 'REPORT_FORMAT', 'dsl_map', 'from_construction',
           'from_ggb', 'map_problems', 'report_problems', 'GgbAppearancePatch', 'build_ggb_style_input',
           'compile_ggb_appearance_style', 'resolve_ggb_appearance']


@contextlib.contextmanager
def _quiet():
    log = logging.getLogger('animageo')
    level = log.level
    log.setLevel(logging.ERROR)
    try:
        yield
    finally:
        log.setLevel(level)


def from_construction(constr, *, mode: str = 'strict', id_namespace, key_of=None, origin_of=None):
    """A classic ``Construction`` (a DSL scene) as a document and a report.

    ``key_of(name)`` gives the key of a classic name (default ``dsl:<name>``,
    phantoms ``anon:…``); ``origin_of(name)`` an ``origin`` object of its
    element. ``mode="strict"`` raises :class:`ConvertError` when anything does
    not translate; ``"partial"`` returns the document of what does, the rest
    with reasons and the closure. Returns ``(document | None, report)``,
    report ``{elements, untranslated, warnings}``.
    """
    if mode not in ('strict', 'partial'):
        raise ValueError('mode must be strict or partial')
    ns = namespace_of(id_namespace)
    display, keys = {}, {}
    if key_of is not None:
        for obj in list(constr.elements) + list(constr.vars):
            key = key_of(obj.name)
            if key:
                keys[obj.name] = str(key)
                display[obj.name] = str(key).split(':', 1)[-1]
    ctx = Context(namespace=ns, prefix='dsl', mode=mode, display=display, keys=keys, origin_of=origin_of)
    from .ggb_tangency import read_classic_curves
    from .ggb_conic_elements import COMMANDS
    read_classic_curves(constr, ctx, consumers={'Tangent'} | set(COMMANDS))
    with _quiet():
        tr = translate(constr, ctx)
    rep = construction_report(tr)
    keep = {nid for e in rep['elements'] if e['category'] in ('editable', 'differs') for nid in e['native_ids']}
    from .ggb_tangency import keep_owned_helpers
    keep_owned_helpers(tr.document, keep)
    _prune(tr.document, keep)
    if mode == 'strict' and rep['untranslated']:
        raise ConvertError(rep['untranslated'])
    doc = tr.document if tr.document['operations'] else None
    if doc is not None:
        doc['operationRegistryVersion'] = min_registry_version(doc)      # kernel.md §2
    return doc, rep


def _prune(doc: dict, keep: set) -> None:
    """Remove the elements not in ``keep`` (and operations left without outputs)."""
    for eid in [e for e in doc['elements'] if e not in keep]:
        el = doc['elements'].pop(eid)
        doc['inputs'].pop(eid, None)
        doc['appearance'].pop(eid, None)
        doc.get('bindings', {}).get('legacyNames', {}).pop(eid, None)
        op = doc['operations'].get(el['producer']['operationId'])
        if op is not None:
            op['outputs'] = [o for o in op['outputs'] if o['elementId'] != eid]
            if not op['outputs']:
                del doc['operations'][op['id']]
    if doc.get('bindings') == {'legacyNames': {}}:
        doc['bindings'] = {}


# ── .ggb ─────────────────────────────────────────────────────────────────

def _classic_parse(root, macro_root, scanned):
    """``(Construction, parse_errors)``: the classic parser on the scanned tree.
    An element the parser cannot get past is cut out of the tree (found by
    bisection over the children, at most 8 times) and reported ``parse_error``."""
    from ...geo.construction import Construction
    from ...parsers import ggb_parser
    from .ggb import command_arguments
    constr_xelem = root.find('construction')
    if macro_root is not None:
        try:
            from ...parsers.ggb_macro import expand_macros_in_construction, parse_macros
            macros = parse_macros(macro_root)
            if macros:
                expand_macros_in_construction(constr_xelem, macros)
        except Exception:          # noqa: BLE001 — macros are reported, not fatal
            pass
    # Do not let the classic parser compact malformed argument ordinals
    # into another valid signature. The scanner still reports those outputs.
    children = [node for node in constr_xelem
                if node.tag != 'command' or command_arguments(node.find('input')) is not None]
    # An invalid optional label mode would make classic drop the whole
    # element. It has already been diagnosed in the source scan.
    modes = {i['label']: i.get('label_mode') for i in scanned['elements']
             if i.get('label_mode_invalid') or 'label_mode' in i}
    for node in children:
        if node.tag == 'element' and node.get('label') in modes:
            value = modes[node.get('label')]
            for mode in node.findall('labelMode'):
                if value is None:
                    node.remove(mode)
                else:
                    mode.set('val', str(value))
    removed: list = []

    def attempt(nodes):
        constr = Construction()
        constr.strict_unsupported = False
        constr.log_unsupported = False
        constr.ggb_decimals = int(scanned.get('decimals') or 2)
        constr.ggb_view_x_range = ggb_parser._view_x_range(scanned.get('view'))
        tree = copy.copy(constr_xelem)
        tree[:] = nodes
        ggb_parser.parse_constr(constr, tree)
        return constr

    nodes = list(children)
    for _ in range(9):
        try:
            return attempt(nodes), removed
        except Exception:          # noqa: BLE001 — find the child the parser cannot pass
            if len(removed) >= 8:
                break
            lo, hi = 0, len(nodes)          # prefix(lo) passes, prefix(hi) fails
            while hi - lo > 1:
                mid = (lo + hi) // 2
                try:
                    attempt(nodes[:mid])
                    lo = mid
                except Exception:  # noqa: BLE001
                    hi = mid
            bad = nodes[hi - 1]
            cut = [bad]
            if bad.tag in ('command', 'expression'):
                out = bad.find('output')
                labels = set(out.attrib.values()) if out is not None else {bad.attrib.get('label')}
                labels.discard(None)
                labels.discard('')
                cut += [n for n in nodes[hi:] if n.tag == 'element' and n.attrib.get('label') in labels]
            for n in cut:
                label = _node_label(n)
                if label not in removed:
                    removed.append(label)
            nodes = [n for n in nodes if all(n is not c for c in cut)]
    constr = Construction()
    return constr, removed + ['*']


def _node_label(node) -> str:
    """The label of a construction node for the report: its own, the first
    output of a command, or its tag (a node without either)."""
    if node.attrib.get('label'):
        return node.attrib['label']
    out = node.find('output')
    for value in (out.attrib.values() if out is not None else ()):
        if value:
            return value
    return f'<{node.tag}>'


def _read_formulas(infos, norm, ctx, built_by_command, parse_number, ExprError) -> None:
    """The expressions of numbers the import reads itself (1.10.0a3, decision 3
    of the tech lead: the classic parser is not changed): a ``numeric`` defined
    by an expression the classic did not parse (``sqrt(a)``, ``2a``, ``a²``) or
    parsed into commands it may not translate (``abs`` of a computed value)
    goes to ``ctx.formulas`` — the translator builds it where the classic does
    not. An expression without references the classic did not parse (``2π``) is
    a constant: the free number (an ``angle`` — the free angle) of its saved
    value, as the classic makes of ``sqrt(2)`` and ``30°``. An expression read
    but outside the formulas of the kernel (``floor(a)``, a segment in it) gets
    that reason instead of ``parse_error``; so does an ``angle`` computed from
    objects (``2α``): ``number.expression`` gives a number, not an angle."""
    from .construction import NOTE_DETAILS
    kinds = {i['label']: i['type'] for i in infos}
    for info in infos:
        t = info['type']
        if t not in ('numeric', 'angle') or info.get('command') != 'Expression' or not info.get('inputs'):
            continue
        n = norm[info['label']]
        forced = ctx.forced.get(n)
        if forced is not None and forced[0] != 'parse_error':
            continue
        if t == 'angle' and forced is None:
            continue
        try:
            ast, refs = parse_number(info['inputs'][0], kinds)
        except ExprError as exc:
            if exc.missing and (forced or n not in built_by_command):
                ctx.missing_refs[n] = exc.missing
            if forced is not None and exc.reason == 'formula_unsupported':
                ctx.forced[n] = (exc.reason, exc.detail)
            continue
        if t == 'angle' and refs:
            ctx.forced[n] = ('formula_unsupported', NOTE_DETAILS[
                'arithmetic of points, vectors, angles or segments (number.expression takes numbers only)'])
            continue
        if forced is not None:
            del ctx.forced[n]
        if refs:
            ctx.formulas[n] = (ast, [norm[r] for r in refs])


def _text_of(expr: str) -> str:
    s = expr.strip()
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"' and s.count('"') == 2:
        return s[1:-1]
    return s


def from_ggb(path_or_bytes, *, id_namespace, mode: str = 'partial', limits=None, name: str | None = None,
             empty_document: bool = False, style_input: bool = False,
             label_placement: str = 'world', view_defaults: bool = False, live_controls: bool = False,
             embed_images: bool = False):
    """A ``.ggb`` (path or bytes) as ``(document | None, import_report.v1)``.

    Limits refuse the file before parsing (:class:`ImportRefused`); each
    ``<element>`` of the XML is one entry of the report; ``mode="strict"``
    raises :class:`ConvertError` unless every object is editable. The
    document is ``None`` when nothing translates, unless ``empty_document``
    (1.10.0a2, ``has("from_ggb.empty_document")``): then it is a valid
    document without operations, for the pictures of the report.

    ``style_input=True`` includes versioned raw style records in report
    elements where source metadata is available. The document is unchanged.

    ``label_placement='ggb'`` keeps the source label placement in the document.
    The default ``'world'`` retains the legacy world offsets.

    ``view_defaults=True`` also carries the representable classic axes and grid
    and the source background. View and omitted-part diagnostics are opt-in.

    With ``live_controls=True`` preserve supported visibility rules, checkboxes
    and numeric button actions. The default keeps a saved frame.

    With ``embed_images=True`` embed verified two-corner PNGs in appearance.
    """
    from .. import content_hash
    from ... import __version__
    from ..registry import REGISTRY_VERSION
    from .ggb import (COMMANDS_3D, DEFAULT_JS, PLACEABLE, TYPES_3D, TYPES_FORMULA, TYPES_UI, canonical_commands,
                      ggb_value, output_ordinals, parse_xml, read_ggb, scan, text_extras, view_bounds)
    from .ggb_expr import ExprError, _NAME, names_in, parse_number
    from ..document import iter_refs
    from .keys import make_id
    from .style import appearance, ggb_style, layer_overrides, property_warnings
    if mode not in ('strict', 'partial'):
        raise ValueError('mode must be strict or partial')
    if not isinstance(embed_images, bool):
        raise ValueError('embed_images must be a boolean')
    if not isinstance(live_controls, bool):
        raise ValueError('live_controls must be a boolean')
    if label_placement not in ('world', 'ggb'):
        raise ValueError("label_placement must be 'world' or 'ggb'")
    ns = namespace_of(id_namespace)
    lim = dict(LIMITS)
    lim.update(limits or {})
    f = read_ggb(path_or_bytes, name=name, limits=lim, retain_archive=embed_images)
    root = parse_xml(f.xml, depth=lim['depth'])
    canonical_commands(root)
    sc = scan(root, live_controls=live_controls)
    infos = sc['elements']
    if len(infos) > lim['objects']:
        raise ImportRefused('import_too_many_objects', f'объектов {len(infos)} > {lim["objects"]}')
    long_label = next((i['label'] for i in infos if len(i['label']) > lim['label_chars']), None)
    if long_label is not None:
        raise ImportRefused('ggb_invalid', f'имя объекта длиннее {lim["label_chars"]} символов: '
                                           f'{long_label[:40]}…')
    macro_root = parse_xml(f.macro_xml, depth=lim['depth']) if f.macro_xml else None
    if macro_root is not None:
        canonical_commands(macro_root)
    macro_names = set()
    if macro_root is not None:
        macro_names = {m.attrib.get('cmdName') for m in macro_root.iter('macro') if m.attrib.get('cmdName')}
    from .ggb_tangency import read_tangency, snapshot_commands
    tangency_commands = snapshot_commands(root)
    from .ggb_conic_elements import read_elements, snapshot_commands as snapshot_conic_elements
    conic_commands = snapshot_conic_elements(root)
    from .ggb_source_commands import read_commands, read_polygon_sides, snapshot_commands as snapshot_source_commands
    source_commands = snapshot_source_commands(root)
    with _quiet():
        constr, parse_errors = _classic_parse(root, macro_root, sc)
    from ...geo.construction import normalize_name
    from ...parsers.ggb_parser import split_text_parts
    labels = {i['label'] for i in infos}
    norm = {}
    for info in infos:
        label = info['label']
        norm[label] = constr.name_mapping.get(label) or normalize_name(label)
    display = {n: lab for lab, n in norm.items()}
    by_label = {i['label']: i for i in infos}
    # Use the first classic element of each name, as Construction.element
    # does. Arrow direction needs the classic element even in the direct report.
    classic_elements = {}
    for elem in constr.elements:
        classic_elements.setdefault(elem.name, elem)
    style_records = None
    if style_input:
        from .style import _wire_ggb_style_input
        # Capture the XML style before resolving conditional visibility.
        style_records = {
            label: _wire_ggb_style_input(info, name=norm[label],
                                         elem=classic_elements.get(norm[label]),
                                         font_size_px=sc['font_size_px'])
            for label, info in by_label.items()
        }

    def point_of(label):
        i = by_label.get(label)
        v = ggb_value(i) if i is not None and i['type'] == 'point' else None
        return v['value'] if v else None

    def classic_of(label):
        el = constr.element(norm[label]) if label in norm else None
        return getattr(el, 'data', None)

    from .ggb_visibility import condition_report, resolve_visibility
    from .ggb_slider import read_bounds
    unresolved_visibility = resolve_visibility(infos, by_label, point_of)
    properties = [w for info in infos for w in property_warnings(info, sc['view'], label_placement=label_placement)]
    invalid_sliders = {w['ggb_name'] for w in properties if w['code'] == 'slider_range_dropped'}

    diag_outputs = {}
    for d in getattr(constr, 'command_diagnostics', []):
        for o in d.get('outputs', []):
            diag_outputs.setdefault(o, d)
    built_by_command = {str(getattr(o, 'name', o)) for cmd in constr.commands for o in cmd.outputs}
    ctx = Context(namespace=ns, prefix='ggb', mode=mode, display=display, bounds=view_bounds(sc['view']),
                  inline_formulas=True)
    ctx.xml_types = {i['label']: i['type'] for i in infos}
    command_outputs = set()
    for node in root.findall('./construction/command'):
        inp, out = node.find('input'), node.find('output')
        if out is not None:
            for attr, ordinal in output_ordinals(out).items():
                label = out.attrib[attr]
                if label in norm:
                    ctx.output_positions[norm[label]] = ordinal
                elif view_defaults:
                    command_outputs.add(label)
    for label in sc['outputs']:
        if label not in labels:
            # defined by a command but without its <element>: not an object of the report, so its
            # dependents cannot refer to it in the document
            ctx.forced[constr.name_mapping.get(label) or normalize_name(label)] = (
                'parse_error', f'у выхода команды {label[:40]} нет <element>')
            if label in command_outputs:
                properties.append({'code': 'command_output_dropped', 'ggb_name': label[:200],
                                   'detail': 'The named command output has no source <element> and is not carried.'})
    for info in infos:
        n = norm[info['label']]
        ctx.order[n] = info['order']
        t = info['type']
        command = info.get('command')
        if command in dsl_map().by_ggb and command != 'Function' and not info.get('invalid_inputs'):
            for text in info.get('inputs', ()):
                token = text.strip()
                if (_NAME.fullmatch(token) and token not in labels and token not in ('true', 'false', 'pi', 'π',
                       'ℯ', 'xAxis', 'yAxis') and token not in sc['outputs']):
                    ctx.missing_refs[n] = token
                    break
        matrix = info.get('matrix')
        if t == 'conic' and matrix is not None and None not in matrix:
            ctx.saved_conic_matrices[n] = matrix
        if t not in ('conicpart', 'segment', 'ray'):
            v = ggb_value(info, point_of)
            if v is not None and t != 'text':
                ctx.expected[n] = v
        elif t in ('segment', 'ray'):
            ctx.expected[n] = ggb_value(info)
            if t == 'segment' and command == 'Segment' and all(
                    (info.get('coords') or {}).get(k) == 0 for k in ('x', 'y', 'z')):
                saved = ggb_value(info, point_of)
                if saved['kind'] == 'segment':
                    # Check endpoints when the segment exists. With an
                    # undefined dependency, retain the saved carrier state.
                    ctx.zero_segment_ends[n] = saved
        if t == 'point' and info.get('coords') is not None:
            v = ggb_value(info)
            if v and v['value'] is not None:
                ctx.free_points[n] = v['value']
        if t in ('numeric', 'angle') and info.get('value') is not None:
            slider = info.get('slider', {})
            if info['label'] in invalid_sliders:
                refs = read_bounds(info, by_label, norm)
                if refs:
                    ctx.slider_refs[n] = refs
                    info['slider_refs'] = list(dict.fromkeys(display[r] for r in refs.values()))
                else:
                    slider = {}
            ctx.free_numbers[n] = {'value': info['value'], 'angle': t == 'angle',
                                   'independent': command is None, **slider}
        reason = None
        if info.get('script') and t in TYPES_UI:
            reason = ('script', 'объект со скриптом GeoGebra (скрипт не переносится)')
        elif t.lower() in TYPES_3D or info.get('is3d') or command in COMMANDS_3D:
            reason = ('3d', None)
        elif t == 'list':
            reason = ('list', None)
        elif (live_controls and t == 'boolean' and 'boolean_value' in info and command is None
              and info['label'] not in sc['outputs']):
            ctx.free_numbers[n] = {'value': float(info['boolean_value']), 'checkbox': True,
                                   'min': 0., 'max': 1., 'step': 1.}
        elif t in TYPES_UI:
            reason = ('ui_object', None)
        elif t == 'image':
            reason = ('image', None)
        elif command and command.startswith('Random'):
            reason = ('random_point', None)
        elif info.get('invalid_inputs'):
            reason = ('unsupported_signature', 'непоследовательные позиции аргументов команды')
        elif n in diag_outputs and diag_outputs[n].get('reason') == 'expression_parse_error':
            # the classic kept the saved value: a free copy would be falsely editable
            reason = ('parse_error', diag_outputs[n].get('detail'))
        elif n in diag_outputs and diag_outputs[n].get('reason') == 'parametric_dependency_frozen':
            reason = ('unsupported_signature', 'сохранённое положение не воспроизводится — объект заморожен')
        elif command and command != 'Expression' and n not in built_by_command:
            # the classic kept the saved value of a command it cannot run: a free copy is falsely editable
            known = command in dsl_map().by_ggb
            reason = ('unsupported_signature' if known else 'no_registry_op',
                      f'команда {command} с такими аргументами не переносится' if known
                      else f'команда {command} не переносится')
        if reason:
            ctx.forced[n] = reason
        app = appearance(info, t, view=sc['view'], label_placement=label_placement,
                         font_size_px=sc['font_size_px'])
        if app:
            ctx.appearance[n] = app
    read_polygon_sides(infos, norm, ctx, point_of)
    read_commands(source_commands, infos, norm, ctx, point_of)
    _read_formulas(infos, norm, ctx, built_by_command, parse_number, ExprError)
    from .ggb_conic import read_equations
    read_equations(infos, norm, ctx)
    from .ggb_function import read_functions
    read_functions(infos, norm, ctx)
    from .ggb_locus import finish_locus_checks, read_locus_definitions, read_locus_points
    read_locus_definitions(infos, norm, ctx, point_of)
    read_locus_points(infos, norm, ctx)
    from .ggb_product import read_products
    read_products(infos, norm, ctx)
    from .ggb_inline import read_angle_arguments
    read_angle_arguments(infos, norm, ctx, built_by_command)
    from .ggb_typed import read_expressions
    read_expressions(infos, norm, ctx, constr)
    from .ggb_function_analysis import read_analysis
    read_analysis(root, infos, norm, ctx)
    read_tangency(tangency_commands, infos, norm, ctx)
    from ...geo.lib_commands import strFullCommand
    read_elements(conic_commands, infos, norm, ctx, constr, lambda cmd: strFullCommand(
        cmd.name, [constr.dataByStr(i) if isinstance(i, str) else i for i in cmd.inputs]))
    from ...geo.lib_elements import Circle
    from ...geo.lib_vars import Measure
    from .ggb_conic_transforms import read_transforms

    def classic_kind(name):
        data = constr.dataByStr(name)
        return 'circle' if isinstance(data, Circle) else 'measure' if isinstance(data, Measure) else None

    read_transforms(infos, norm, ctx, classic_kind)
    with _quiet():
        tr = translate(constr, ctx)
    from .ggb_conic import check_line_orientations
    check_line_orientations(tr.document, tr.records, infos, norm)
    midpoint_loci = finish_locus_checks(tr, ctx, infos, norm)
    from .ggb_locus_proofs import prove_loci
    locus_proofs = prove_loci(tr, ctx, infos, norm, constr, midpoint_loci, view=sc['view'])
    # one entry per <element>

    def root_reason(rec, seen=()):
        """The reason of a closure caused by an object outside the report (a
        phantom: an expression argument); ``None`` — the cause is a reported
        object, the closure is visible in the report."""
        for inp in rec.inputs:
            r = tr.records.get(inp)
            if r is None or inp in seen or r.status in ('translated', 'constant'):
                continue
            if r.display and r.display in labels:
                continue
            if r.status == 'untranslated':
                return r.reason
            found = root_reason(r, seen + (inp,))
            if found:
                return found
        return None

    from .ggb_ink import InkBudget, read_ink
    from .ggb_report import boolean_dependents_of, classify_controls, interactivity_of
    entries = []
    ink_budget = InkBudget()
    for index, info in enumerate(infos):
        label, t = info['label'], info['type']
        n = norm[label]
        rec = tr.records.get(n)
        deps = names_in(info.get('inputs', []), labels)
        if n in ctx.functions:
            deps = ctx.functions[n].dependencies
        if 'slider_refs' in info:
            deps = info['slider_refs']
        # Keep self-edges for cycle detection above. The report only
        # links *other* objects, including named limits and functions.
        deps = [d for d in deps if d != label]
        if t == 'text' and info.get('command') == 'Expression':
            info['text'] = _text_of(info['inputs'][0]) if info.get('inputs') else ''
            deps = [d for d in deps if d not in ('text',)]
        value = ggb_value(info, point_of)
        if n in ctx.functions:
            value = ctx.expected.get(n)
        if t == 'text' and value is not None:
            value.update(text_extras(info, by_label, point_of, sc['view'], sc.get('decimals'), classic_of,
                                     split_text_parts))
            if info.get('positioned_text') and 'shown' in value:
                value['text'] = value['shown']
        placeable = t in PLACEABLE and value is not None and (value.get('value') is not None or t == 'text') \
            and (t != 'segment' or value['kind'] == 'segment')
        if t == 'text' and info.get('positioned_text'):
            anchor = value.get('anchor')
            placeable = 'shown' in value or (isinstance(anchor, list) and len(anchor) == 2
                                            and all(v is not None and math.isfinite(v) for v in anchor))
        e = {'name': label, 'info': info, 'depends_on': deps, 'free': False, 'value_check': 'not_checked',
             'placeable': placeable, 'native_ids': [], 'ggb_value': value}
        if t == 'text':
            e['picture_reason'] = 'latex_macros' if info.get('latex') else 'fixed_text'
        if rec is None:
            e['status'] = 'untranslated'
            if n in ctx.forced:
                e['reason'] = ctx.forced[n][0]
            elif label in parse_errors or '*' in parse_errors or n in diag_outputs and \
                    diag_outputs[n].get('reason') == 'expression_parse_error':
                e['reason'] = 'parse_error'
            elif t.lower() in TYPES_FORMULA:
                e['reason'] = 'formula_unsupported'
            elif info.get('command') == 'Expression':
                e['reason'] = 'parse_error'          # an expression the classic parser did not take
            elif info.get('command') in macro_names:
                e['reason'] = 'macro'
            else:
                e['reason'] = 'no_registry_op'
            e['detail'] = ctx.forced.get(n, (None, None))[1]
        else:
            e['rec'] = rec
            e['status'] = 'translated' if rec.status == 'translated' else 'untranslated'
            e['reason'] = rec.reason
            if rec.status == 'closure':
                e['reason'] = root_reason(rec) or 'depends_on_unsupported'
                exprs = [x for x in info.get('inputs', []) if x not in labels]
                if e['reason'] != 'depends_on_unsupported' and exprs and not rec.detail:
                    rec.detail = f'аргумент задан выражением: {exprs[0]}'
            if e['status'] == 'untranslated' and info.get('command') in macro_names:
                e['reason'] = 'macro'
            e['detail'] = rec.detail
            e['free'] = rec.free and info.get('command') in (None, 'Expression')
            e['value_check'] = rec.value_check
            e['native_ids'] = list(rec.native_ids)
        if 'condition' in info:
            e['visibility_condition'] = condition_report(info, by_label, label in unresolved_visibility)
        properties.extend(read_ink(e, sc, ns, index, ink_budget))
        entries.append(e)
    doc = tr.document
    if view_defaults:
        from .ggb_view import project_view
        view, view_warnings = project_view(root, sc['view'], doc['viewDefaults']['bounds'])
        doc['viewDefaults'].update(view)
        properties.extend(view_warnings)
    from .ggb_text import promote_texts
    promote_texts(doc, entries, ns, label_placement=label_placement, view=sc['view'])

    def direct_refs(nid):
        el = doc['elements'].get(nid)
        op = doc['operations'].get(el['producer']['operationId']) if el else None
        return [r for arg in (op or {}).get('args', {}).values() if isinstance(arg, dict) for r in iter_refs(arg)]
    from .ggb_inline import inline_arguments
    helpers = inline_arguments(doc, entries, tr.records, direct_refs)
    if locus_proofs is not None:
        helpers.update(locus_proofs.helpers)
    if embed_images:
        from .ggb_image import promote_images
        properties.extend(promote_images(doc, entries, ns, root, f.archive, helpers))

    def refs_of(nid):
        # Report closure is expressed in source objects, through hidden helpers.
        private = helpers.get(nid, set())
        deps = set(direct_refs(nid))
        for helper in private:
            deps.update(direct_refs(helper))
        return sorted(deps - private)

    owned = {nid for e in entries for nid in e['native_ids']}
    for e in entries:
        if e['status'] == 'translated' and e['info'].get('command') not in macro_names and any(
                r not in owned for nid in e['native_ids'] for r in refs_of(nid)):
            # an argument is a command or a formula of no object (a phantom): the document would need
            # an element no entry carries — not carried, as an expression argument
            exprs = [x for x in e['info'].get('inputs', []) if x not in labels]
            e['status'], e['reason'] = 'untranslated', 'formula_unsupported'
            e['detail'] = ('в выражении есть команда, которой нет в формулах'
                           if e['info'].get('command') == 'Expression' or not exprs
                           else f'аргумент задан выражением: {exprs[0]}')
    categorize(entries)
    settle(entries, refs_of)
    classify_controls(entries)
    from .ggb_labels import apply_labels
    label_warnings = apply_labels(doc, entries, classic_of, sc.get('decimals'), point_of=point_of,
                                  split_text=split_text_parts, label_placement=label_placement)
    properties.extend(label_warnings)
    if view_defaults:
        from .report import omitted_ggb_parts
        properties.extend(w for e in entries if e['category'] in ('editable', 'differs')
                          for w in omitted_ggb_parts(e['info']))
    keep = {nid for e in entries if e['category'] in ('editable', 'differs') for nid in e['native_ids']}
    # an editable/differs element produced together with a dropped one keeps only its own element
    _prune(doc, keep | {helper for nid in keep for helper in helpers.get(nid, ())})
    from .ggb_inline import own_helpers
    own_helpers(doc, entries, helpers)
    if live_controls:
        from .ggb_buttons import bind_buttons
        from .ggb_visibility import bind_conditions
        bind_conditions(doc, entries, sc['dropped'])
        properties.extend(bind_buttons(doc, entries, sc))
    from .ggb_paint_order import apply_ggb_paint_order
    apply_ggb_paint_order(doc, entries)
    if any(info.get('layer') for info in infos):
        for e in entries:
            if e['category'] in ('editable', 'differs'):
                for nid in e['native_ids']:
                    el = doc['elements'].get(nid)
                    if el and el['type'] not in ('number', 'expr', 'template', 'mark'):
                        doc['appearance'].setdefault(nid, {}).setdefault('overrides', {}).update(
                            layer_overrides(e['info'], el['type']))
            elif e['category'] not in ('ink', 'interactive') and e['info'].get('layer'):
                sc['dropped'].setdefault('layers', []).append(e['name'])
    # steps from breakpoints of the construction protocol
    steps = []
    group = []
    seq_of = {}
    for e in entries:
        if e['category'] in ('editable', 'differs'):
            el = doc['elements'].get(e['native_ids'][0])
            if el is not None:
                op_id = el['producer']['operationId']
                if op_id not in seq_of:
                    seq_of[op_id] = len(seq_of) + 1
                    group.append(op_id)
        if e['info'].get('breakpoint') and group:
            steps.append(group)
            group = []
    if steps and group:
        steps.append(group)
    for op_id, seq in seq_of.items():
        doc['operations'][op_id]['seq'] = seq
    if steps:
        doc['steps'] = [{'id': make_id(ns, f'step:{k}'), 'kind': 'group', 'operationIds': ops}
                        for k, ops in enumerate(steps, 1)]
    protocol_steps_dropped = False
    if doc['operations'] or empty_document:
        from ..document import load, validate
        doc['operationRegistryVersion'] = min_registry_version(doc)      # kernel.md §2
        issues = [i for i in validate(load(doc, strict=False)) if getattr(i, 'severity', 'error') == 'error']
        if any(i.code == 'step_cycle' for i in issues):
            # Damaged XML can interleave an acyclic construction across
            # breakpoints so that the protocol groups form a cycle. Keep
            # its geometry and let native.steps order individual operations.
            doc.pop('steps', None)
            protocol_steps_dropped = True
            issues = [i for i in validate(load(doc, strict=False)) if getattr(i, 'severity', 'error') == 'error']
        if issues:
            raise RuntimeError('from_ggb built an invalid document: '
                               + '; '.join(f'{i.code} {i.path}' for i in issues[:3]))
        document = doc
    else:
        document = None
    # Graph construction is finished. In particular, text anchors and
    # pruning must already have contributed to the final scene scale.
    # Only report data may change after this evaluation.
    if document is not None and locus_proofs is not None:
        locus_proofs.finish(document, entries)
    elements = []
    wire_warnings = []
    for e in entries:
        info, rec = e['info'], e.get('rec')
        item = {'ggb_name': e['name'], 'ggb_type': info['type'][:40] or 'unknown',
                'category': e['category'], 'native_ids': e['native_ids'], 'depends_on': e['depends_on'],
                'value_check': e['value_check']}
        command = info.get('command')
        if command and command != 'Expression':
            item['command'] = command[:80]
        if rec is not None and rec.signature:
            item['signature'] = rec.signature[:80]
        if e.get('reason'):
            item['reason'] = e['reason']
        if e.get('detail'):
            item['detail'] = str(e['detail'])[:300]
        if e['category'] == 'unsupported':
            coords = info.get('coords') or {}
            warning = None
            if (info['type'] == 'point' and not command and not info.get('is3d')
                    and (not coords or (e['ggb_value'] or {}).get('value') is None)):
                warning = 'undefined_source_point'
                item['detail'] = 'В исходном файле нет ни определения точки, ни конечных координат.'
            elif (info['type'] == 'line' and command == 'Expression' and e.get('reason') == 'formula_unsupported'
                  and coords.get('x') == coords.get('y') == 0 and coords.get('z') not in (None, 0)):
                warning = 'equation_zero_normal'
                item['detail'] = 'Сохранённое уравнение имеет нулевую нормаль и не задаёт прямую.'
            if warning:
                properties.append({'code': warning, 'ggb_name': e['name'], 'detail': item['detail']})
        if e['ggb_value'] is not None:
            item['ggb_value'] = e['ggb_value']
        elif 'boolean_value' in info:
            item['ggb_value'] = {'kind': 'boolean', 'value': info['boolean_value']}
        for key in ('visibility_condition', 'ink', 'control'):
            if key in e:
                item[key] = e[key]
        if rec is not None and e['category'] in ('editable', 'differs'):
            if rec.native_value is not None:
                item['native_value'] = rec.native_value
            if rec.delta is not None and e['category'] == 'differs':
                item['delta'] = rec.delta
        if 'label' in e:
            item['label'] = e['label']
        elem = classic_elements.get(norm[e['name']])
        raw = getattr(elem, 'ggb_raw', {}) or {}
        st = ggb_style(info, decoration_flipped=raw.get('decoration_flipped', False))
        if st:
            item['ggb_style'] = st
        if style_records is not None and (raw_style := style_records.get(e['name'])) is not None:
            item['ggb_style_input'] = raw_style
        if info.get('show_object') is False:
            item['hidden'] = True
        if info.get('layer'):
            item['layer'] = info['layer']
        if style_input:
            _sanitize_report_element(item, wire_warnings)
        elements.append(item)
    dropped = dict(sc['dropped'])
    if embed_images and 'image' in dropped:
        skipped = [e['name'] for e in entries if e['info']['type'] == 'image'
                   and e['category'] not in ('editable', 'differs')]
        if skipped:
            dropped['image'] = skipped
        else:
            del dropped['image']
    if f.javascript and not DEFAULT_JS.match(f.javascript):
        dropped.setdefault('script', []).append(None)
    drop_list = []
    for kind in sorted(dropped):
        items = dropped[kind]
        entry = {'kind': kind, 'count': len(items)}
        names = [x for x in items if x]
        if names:
            entry['names'] = names[:50]
        drop_list.append(entry)
    linked_sliders = {e['name'] for e in entries if 'slider_refs' in e['info']
                      and any(doc['operations'][doc['elements'][eid]['producer']['operationId']]['op']
                              in ('number.bounded', 'number.bounded_angle') for eid in e['native_ids'])}
    warnings = [w for w in properties if w['code'] != 'slider_range_dropped' or w['ggb_name'] not in linked_sliders]
    warnings.extend(wire_warnings)
    if protocol_steps_dropped:
        warnings.append({'code': 'protocol_steps_dropped',
                         'detail': 'Construction protocol groups contradict the dependency order.'})
    for w in tr.warnings:
        warnings.append({'code': w['code'], **({'ggb_name': display.get(w['name'], w['name'])}
                                                 if w.get('name') else {}),
                         **({'detail': w['detail'][:500]} if w.get('detail') else {})})
    for label in sc.get('duplicates', []):
        if {'code': 'duplicate_definition', 'ggb_name': label} not in warnings:
            warnings.append({'code': 'duplicate_definition', 'ggb_name': label})
    if parse_errors:
        warnings.append({'code': 'parse_error', 'detail': ', '.join(str(x) for x in parse_errors)[:500]})
    if macro_names:
        warnings.append({'code': 'macros_expanded', 'detail': ', '.join(sorted(macro_names))[:500]})
    for kind in ('conditional_visibility', 'dynamic_color', 'animation', 'layers'):
        for label in dropped.get(kind, []):
            if label:
                diagnostic = {'code': f'{kind}_dropped', 'ggb_name': label}
                if kind == 'conditional_visibility' and label in unresolved_visibility:
                    diagnostic['detail'] = unresolved_visibility[label]
                elif kind == 'animation':
                    diagnostic['detail'] = ('В GeoGebra при открытии включено движение этого объекта. '
                                            'Импорт сохраняет положение без автозапуска и создания ключевых кадров.')
                warnings.append(diagnostic)
    summary = {c: sum(1 for e in elements if e['category'] == c) for c in CATEGORIES}
    for category in ('interactive', 'ink'):
        if not summary[category]:
            del summary[category]
    report = {
        'format': REPORT_FORMAT,
        'version': REPORT_VERSION,
        'library': __version__,
        'registry': REGISTRY_VERSION,
        'mapVersion': dsl_map().version,
        'source': {'name': f.name[:255], 'size': f.size, 'sha256': f.sha256,
                   'ggb_version': (sc.get('version') or '')[:40] or None, 'app': (sc.get('app') or '')[:40] or None,
                   'objects': len(elements)},
        'summary': summary,
        'elements': elements,
        'dropped': drop_list,
        'warnings': warnings,
        'document_hash': content_hash(document) if document is not None else None,
    }
    if interactivity := interactivity_of(elements, dropped, document):
        report['interactivity'] = interactivity
    if boolean_dependents := boolean_dependents_of(elements):
        report['boolean_dependents'] = boolean_dependents
    if mode == 'strict':
        bad = [{'name': e['ggb_name'], 'command': e.get('command'), 'signature': e.get('signature'),
                'reason': e.get('reason')} for e in elements if e['category'] != 'editable']
        if bad:
            raise ConvertError(bad)
    return document, report
