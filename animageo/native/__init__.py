"""``animageo.native`` — the construction document and the reference kernel.

A manim-free module: it reads ``animageo-construction/v1`` documents, checks
them against the semantic operation registry (``ops/v1``) and evaluates
values, states and reasons by element ID. The browser kernel of the web app
repeats the same contract; parity fixtures (``parity/v1``) keep the two in
step. See ``docs/native/kernel.md`` and ``docs/native/ops/``.

    from animageo import native

    doc = native.load("scene.json")          # NativeDocument (LoadError on a broken structure)
    native.validate(doc)                     # [Issue]: schema, references, slot types, cycles
    ev = native.evaluate(doc)                # Evaluated; ev.to_dict() is animageo-evaluated/v1
    native.check(doc).results                # {"<operationId>:<checkId>": "passed" | …}
    native.project(doc, "P", (x, y))         # path parameter of the nearest point of P's path
    native.drag(doc, inputs, "D", (x, y))     # {inputs, status}: drag a point (appearance.D.drag.via)
    native.dumps(doc), native.content_hash(doc)
    native.closure(doc, ["A"])               # dependents in topological order
    doc2, effects = native.delete(doc, ["A"])  # pure edits: delete, redefine, rename
    native.render(doc, fmt="svg", out="a.svg")  # needs manim: RenderResult(path, fmt, report)
    native.layout_labels(doc)                # {id: {anchor, box, offsetWorld, …}} without manim
    native.parse_commands(text)              # «Команды» → ParseResult(document, effects, lines, issues)
    native.print_commands(doc).text          # document → «Команды» (docs/native/commands.md)
    native.steps(doc), native.describe(doc)  # steps and their text (docs/native/steps.md)
    native.has("locus")                      # features by stage (native.FEATURES)
    native.has("space")                      # experimental: animageo.native.space (docs/native/space.md)
    native.sample_timeline(doc, timeline, t) # {t, inputs, visible} by ID (docs/native/timeline.md)
    native.timeline_effects(doc, timeline, t)  # {id: {phase, effect, progress, present}} of the video at t
    native.evaluate(doc, t=1.5, timeline=tl) # the document at time t, ev.visible
    native.steps_timeline(doc)               # StepsTimeline(keyframes, steps, duration)
    native.from_ggb("a.ggb", id_namespace=ns)   # (document | None, import_report.v1) (docs/native/import.md)
    native.from_construction(constr, id_namespace=ns)  # classic Construction → (document | None, report)

No module of this package imports manim, ``animageo.animageo`` or
``animageo.geo`` at import time; the bridge (``kernel/bridge.py``),
:func:`render`, :func:`text_block_glyph_paths` and :func:`layout_labels` load the classic code inside their
functions (:func:`layout_labels` never manim with ``backend="metrics"``).
"""
from __future__ import annotations

from .canonical import canonical_json
from .document import (
    DOCUMENT_FORMAT,
    Issue,
    LoadError,
    NativeDocument,
    content_hash,
    dump,
    dumps,
    load,
    min_registry_version,
    validate,
)
from .kernel.checks import CheckReport, run_checks
from .kernel.relations import check_document as _check_document
from .document import as_document, bound_producer
from .edit import (
    EditError,
    EditResult,
    closure,
    delete,
    dependencies,
    free_inputs,
    redefine,
    rename,
)
from .kernel import paths as _paths
from .kernel.evaluate import EVALUATED_FORMAT, Evaluated, path_frame as _path_frame, producer_values
from .kernel.evaluate import evaluate as _evaluate
from .registry import REGISTRY_VERSION, Registry, registry, signature_hash
from .labels import layout_labels
from .text_block import (
    TextBlockError, UnsupportedGlyphError, layout_text_block, normalize_text_block, text_block_plain_text,
    text_block_glyph_codes, validate_text_block, validate_text_formula,
)
from .commands import parse_commands, print_commands
from .rendering import RenderResult, render, source_view, text_block_glyph_paths
from .steps import Step, StepError, assign_seq, steps, steps_merge, steps_split
from .describe import describe
from .conditions import measure_statement, relation, statement_checks, statement_problems
from .sampling import check_general
from .conditions.apply import (ConditionResult, Refusal, apply_condition, condition_candidates, release_condition,
                               shape_conditions)
from .conditions.marks import AutoMarks, add_auto_marks, auto_marks, auto_sources
from .timeline import StepsTimeline, sample_timeline, steps_timeline, timeline_effects, timeline_to_bridge
from .convert import ConvertError, ImportRefused, from_construction, from_ggb
from .paint import resolve_paint, style_keys
from .drag import drag

# Features of this library by stage of plan L3 (``has``): the web asks for a
# feature instead of comparing versions.
FEATURES = ('triangle', 'locus', 'steps', 'describe', 'render.eps', 'render.tikz', 'roles',
            'check.general', 'conditions', 'apply_condition', 'auto_marks', 'describe.values',
            'commands.conditions', 'commands.steps', 'timeline', 'steps_timeline', 'render.t', 'render.video',
            'render.frame', 'from_ggb', 'from_construction', 'import_report.v1', 'appearance.hatch',
            'render.tikz_frame', 'delete.cleanup', 'from_ggb.empty_document', 'convert.formula',
            'import_report.text_template', 'import_report.text_literals', 'convert.command_synonyms',
            'convert.ggb_expressions', 'style_keys', 'resolve_paint', 'label.halo', 'label.parts',
            'timeline.effects', 'render.t.effects', 'view_axes_grid', 'functions', 'conics', 'drag', 'regions',
            'typed_expressions', 'line_equation', 'function_analysis', 'fill_order', 'tangency', 'conic_elements', 'text.block',
            'text.block.v2', 'from_ggb.live_controls', 'timeline.angle', 'from_ggb.embed_images')

# Experimental features (``has`` answers them): outside ``FEATURES`` and the
# public API snapshot, they may change or go without deprecation.
EXPERIMENTAL_FEATURES = ('space',)


def has(feature: str) -> bool:
    """Whether this library has ``feature`` (one of :data:`FEATURES`; stage 1 of L3:
    ``triangle``, ``locus``, ``steps``, ``describe``, ``render.eps``,
    ``render.tikz``, ``roles``; stage 2: ``check.general``, ``conditions``,
    ``apply_condition``, ``auto_marks``, ``describe.values``; stage 3:
    ``commands.conditions`` — «Команды» with ``Условие``, ``Проверить``,
    check commands and ``Отношение``, ``commands.steps`` — comments as steps
    and the print order by steps; stage 4: ``timeline`` — keyframes by ID,
    ``sample_timeline``, ``evaluate(t, timeline)``, ``timeline_to_bridge``;
    ``steps_timeline``; ``render.t`` — ``render(t=…, timeline=…)``;
    ``render.video`` — ``mp4``, ``gif``, ``webm``, ``mov``; 1.9.0a5: ``render.frame`` —
    ``render(fmt="png", video=…)``, the frame through the camera of the video;
    kernel stage L5, 1.10.0a1: ``from_ggb``, ``from_construction``,
    ``import_report.v1`` — the import of ``.ggb`` and of the classic graph;
    1.10.0a2: ``appearance.hatch`` — ``fill_pattern`` and ``hatch_*`` in
    ``appearance.overrides``; ``render.tikz_frame`` — the clip and the
    bounding box of TikZ/TeX are the export canvas of SVG; ``delete.cleanup``
    — :func:`delete` drops the operations it removes from ``steps`` and the
    elements from ``bindings.legacyNames``; ``from_ggb.empty_document`` —
    ``from_ggb(empty_document=True)`` returns a document without operations
    instead of ``None``; ``convert.formula`` — the arithmetic of numbers of a
    ``.ggb`` or a DSL scene is ``number.expression``, ``dsl_map`` version 2;
    ``import_report.text_template`` — ``ggb_value`` of a text has the anchor
    of every text, the template of ``text.free`` with its references and the
    text as shown; 1.10.0a3: ``import_report.text_literals`` — the names
    inside the string literals of a text are no references, a fixed text has
    no ``depends_on``; ``convert.command_synonyms`` — ``AngleBisector`` of a
    ``.ggb`` is ``AngularBisector``; ``convert.ggb_expressions`` — a number of
    a ``.ggb`` by an expression GeoGebra writes and the classic parser does
    not take (``sqrt(a)``, ``sin(a)``, ``2a``, ``a²``, ``abs(r - 7)``) is
    ``number.expression``; 1.11.0rc3: ``style_keys`` — :func:`style_keys`, the
    warning ``style_key_ineffective`` of ``appearance_plan`` and the tick sizes
    of an equality mark on its targets; ``resolve_paint`` — :func:`resolve_paint`,
    the fixtures ``animageo-paint-parity/v1`` and the style contract
    ``native/style``; 1.11.0: ``label.halo`` — the keys ``label_halo_px``,
    ``label_halo_color``, ``label_halo_opacity`` drawn by the renderer and
    ``label.halo`` of :func:`resolve_paint`; ``label.parts`` — ``label.parts``
    of :func:`resolve_paint` and the TeX rule of the underscore of a name;
    ``timeline.effects`` — :func:`timeline_effects`, ``effect`` and the
    presence of :func:`resolve_paint` at ``t``; ``render.t.effects`` —
    ``render(t=…)`` is the frame of the video at ``t``: effects, events and
    labels placed at keyframes as the video draws them, the report gains
    ``effects``; 1.11.0rc6, registry 1.6: ``view_axes_grid`` —
    ``viewDefaults.axes`` and ``viewDefaults.grid`` drawn by the renderer
    and the style keys ``axes_*``, ``grid_*`` (``docs/native/view.md``);
    ``functions`` — graphs ``y = f(x)``: the type ``function``,
    ``function.expr``, ``function.root``, ``function.extremum``,
    ``intersect.function_function``, ``intersect.function_line``,
    ``point.on_function``; ``conics`` — the type ``conic``, ``conic.*`` and
    ``intersect.line_conic``); 1.12.0: ``drag`` — :func:`drag`, the hint
    ``appearance.<id>.drag.via`` checked by :func:`validate` and the fixtures
    ``parity/v1/drag`` (``docs/native/kernel.md`` §8.1); 1.15.0, registry 1.10:
    ``typed_expressions`` — typed expression slots (``result``), the family
    ``operand``, ``point.expression`` and ``vector.expression``
    (``docs/native/expr.md`` §6); ``line_equation`` — ``line.equation``
    (``docs/native/ops/line.equation.md``); ``text.block`` (registry 1.14):
    literal text blocks; ``text.block.v2`` (registry 1.16): styled runs and
    bounded inline and display math. Experimental, one of
    :data:`EXPERIMENTAL_FEATURES`: ``space`` — :mod:`animageo.native.space`,
    the space registry 1.0 (``docs/native/space.md``)."""
    return feature in FEATURES or feature in EXPERIMENTAL_FEATURES

__registry_version__ = REGISTRY_VERSION

__all__ = [
    'DOCUMENT_FORMAT',
    'EVALUATED_FORMAT',
    'CheckReport',
    'ConvertError',
    'EditError',
    'EditResult',
    'Evaluated',
    'FEATURES',
    'ImportRefused',
    'Issue',
    'LoadError',
    'NativeDocument',
    'Registry',
    'RenderResult',
    'TextBlockError',
    'UnsupportedGlyphError',
    '__registry_version__',
    'canonical_json',
    'check',
    'closure',
    'content_hash',
    'delete',
    'dependencies',
    'drag',
    'dump',
    'dumps',
    'evaluate',
    'free_inputs',
    'bounded_inputs',
    'from_construction',
    'from_ggb',
    'layout_labels',
    'layout_text_block',
    'normalize_text_block',
    'text_block_plain_text',
    'text_block_glyph_codes',
    'text_block_glyph_paths',
    'validate_text_block',
    'validate_text_formula',
    'load',
    'min_registry_version',
    'parse_commands',
    'print_commands',
    'project',
    'project_input',
    'redefine',
    'registry',
    'rename',
    'render',
    'resolve_paint',
    'run_checks',
    'signature_hash',
    'source_view',
    'Step',
    'StepError',
    'assign_seq',
    'describe',
    'has',
    'check_general',
    'ConditionResult',
    'Refusal',
    'apply_condition',
    'condition_candidates',
    'release_condition',
    'shape_conditions',
    'AutoMarks',
    'add_auto_marks',
    'auto_marks',
    'auto_sources',
    'measure_statement',
    'relation',
    'statement_checks',
    'statement_problems',
    'steps',
    'steps_merge',
    'StepsTimeline',
    'sample_timeline',
    'steps_timeline',
    'timeline_effects',
    'timeline_to_bridge',
    'steps_split',
    'style_keys',
    'validate',
]


def evaluate(doc, *, inputs=None, t=None, timeline=None) -> Evaluated:
    """Values, states and reasons of every element of ``doc``.

    ``doc`` is a :class:`NativeDocument` or anything :func:`load` reads;
    ``inputs`` (``{elementId: {"kind": "point", "value": [x, y]}}`` or
    ``{"kind": "pathParameter", "value": t}``) overrides the document's input
    values of free elements.

    1.9.0a4: with ``timeline`` (keyframes by element ID) and ``t`` — the
    document at time ``t``: ``evaluate(doc, inputs=sample["inputs"])`` of
    :func:`sample_timeline` (``inputs`` on top), plus ``ev.t`` and
    ``ev.visible`` (``{id: bool}``, carried forward). ``t`` without
    ``timeline`` (or the reverse) is a ``ValueError``.
    """
    if t is None and timeline is None:
        return _evaluate(doc, inputs=inputs)
    if t is None or timeline is None:
        raise ValueError('evaluate: t and timeline go together')
    doc = as_document(doc)
    from .timeline import _sample
    sample = _sample(doc, timeline, t)
    merged = dict(sample['inputs'])
    merged.update(inputs or {})
    ev = _evaluate(doc, inputs=merged, _visible=sample['visible'])
    ev.t = sample['t']
    ev.visible = sample['visible']
    return ev


def bounded_inputs(doc, *, inputs=None) -> dict:
    """Additional input changes to retain after a confirmed slider edit.

    Evaluate the proposed inputs and return just those bounded number or
    angle inputs whose values the current limits changed. A temporarily
    undefined limit leaves that end open. Merge the entries into the same edit
    to retain the clamped values when the range expands. Evaluation and
    timeline sampling themselves never write back to the document.
    """
    from .kernel.evaluate import check_inputs
    doc = as_document(doc)
    targets = [out['elementId'] for op in doc.operations.values()
               if op['op'] in ('number.bounded', 'number.bounded_angle') for out in op['outputs']]
    if not targets:
        check_inputs(doc, inputs)
        return {}
    states = _evaluate(doc, inputs=inputs).elements
    values = dict(doc.inputs)
    values.update(inputs or {})
    changed = {}
    for eid in targets:
        state = states.get(eid, {})
        if state.get('state') != 'defined' or eid not in values:
            continue
        value = state['value']['value']
        if value != values[eid]['value']:
            changed[eid] = {'kind': values[eid]['kind'], 'value': value}
    return changed


def check(doc, checks=None, *, inputs=None, relations=None, trials=0, seed=None) -> CheckReport:
    """Mandatory checks of every operation whose outputs are defined, and
    relations between elements.

    ``checks`` limits the op checks to ``"<operationId>:<checkId>"`` keys or
    bare check IDs. ``relations`` — ``[{"id", "predicate", "args":
    [elementId…]}]`` with the predicates ``incident``, ``parallel``,
    ``perpendicular``, ``equal_length``, ``equal_angle``, ``collinear``,
    ``concyclic``, ``concurrent``, ``tangent``; their keys are
    ``"relation:<id>"``. Each result is ``passed``, ``failed``,
    ``inconclusive`` or (a relation only) ``unsupported``; ``details`` says
    why. ``trials = N > 0`` runs ``general_position``: every check must also
    hold with the free inputs perturbed ``N`` times, the trials seeded by
    ``sha256(documentId or str(seed), check id)`` (``docs/native/checks.md``).
    """
    return _check_document(doc, checks, inputs=inputs, relations=relations, trials=trials, seed=seed)


def project(doc, element_id: str, xy, *, inputs=None) -> float | None:
    """The path parameter of the point of a path nearest to ``xy``.

    ``element_id`` is a path element (segment, ray, line, circle, polygon,
    arc, sector; registry 1.9: a conic, a graph) or a ``point.on_path``
    or an imported glider (then its path). The parameter is in the
    consuming operation's frame (``docs/native/ops/point.on_path.md``), so ``{"kind":
    "pathParameter", "value": project(…)}`` puts the point there — on a
    hyperbola with the branch of :func:`project_input`. ``None`` when the
    path is not defined or a graph has no point near; ``ValueError`` when the
    element is not a path.
    """
    found = project_input(doc, element_id, xy, inputs=inputs)
    return None if found is None else found['value']


def project_input(doc, element_id: str, xy, *, inputs=None) -> dict | None:
    """The input of a point on a path nearest to ``xy``. This includes a
    GeoGebra line, conic or locus glider in its own frame (registry 1.17).
    The result is ``{"kind": "pathParameter", "value": t}`` with
    ``project``'s ``t``; on a conic also ``"pathKind"`` (its kind now) and on
    a hyperbola ``"branch"`` (``±1``, the nearest branch). A graph is
    searched over the window of ``viewDefaults.bounds`` (kernel.md §16).
    ``None`` and ``ValueError`` as :func:`project`.
    """
    return _project_with_frame(doc, element_id, xy, inputs=inputs)[0]


def _project_with_frame(doc, element_id, xy, *, inputs=None):
    """Expose the same evaluated frame to the importer without a second evaluation."""
    doc = as_document(doc)
    if element_id not in doc.elements:
        raise ValueError(f'unknown element {element_id!r}')
    path_id = element_id
    producer = bound_producer(doc, element_id)
    operation = doc.operations[producer] if producer is not None else None
    if operation and operation['op'] in ('point.on_path', 'point.on_ggb_line', 'point.on_ggb_conic', 'point.on_ggb_locus'):
        arg = doc.operations[producer]['args'].get('path') or {}
        path_id = arg.get('elementId') if arg.get('kind') == 'ref' else None
        if path_id not in doc.elements:
            return None, None
    type_ = doc.elements[path_id]['type']
    if type_ not in registry().paths:
        raise ValueError(f'element {path_id!r} is a {type_}, not a path')
    x, y = (float(v) for v in xy)
    ev = _evaluate(doc, inputs=inputs)
    states = ev.elements
    if states[path_id]['state'] != 'defined':
        return None, None
    frame = _path_frame(path_id, doc.elements, doc.operations, states, ev.tolerances.scale, operation=operation)
    if frame is None:
        return None, None
    return _paths.nearest_input(frame, x, y, ev.tolerances.decide_length, doc.bounds), frame
