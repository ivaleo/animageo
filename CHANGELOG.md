# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.37.0] - 2026-12-28

### Added

- Angle sliders retain bounds and steps written in degrees in GeoGebra
  files. The document stores radians and keeps the original slider input
  even when it lies outside the range.

- Fixed GeoGebra points and figures retain their editor locks.
  Their anchors keep their own locks and saved motion.

- Import diagnostics identify objects set to play when GeoGebra opens
  a file. Saved animation settings on paused objects remain separate.

- Pen-stroke reports distinguish empty paths, hidden annotations and
  missing coordinates. A file containing only hidden ink no longer
  qualifies as a complete visible picture in the import audit.

- Registry 1.17 adds a [distance-product curve](docs/native/ops/locus.distance_product_ggb.md)
  with four moving anchors and a [point](docs/native/ops/point.on_ggb_product.md)
  that retains its phase on the oval or the unbounded branch.
  Import of the factored GeoGebra equation checks the saved position.
  Drawings and video extend the curve to the final frame while fitting
  the scene from the original window.
  The `implicit_curve_parameter_changed` warning flags the difference
  between the stable phase and GeoGebra's view-dependent path.

- Import reports distinguish undefined points without a source definition
  and rejected line equations with a zero normal.

- GeoGebra intersections of two graphs or a graph and a straight path
  retain explicit root ranks and uniquely matched saved points.

- [`function.dilate_ggb`](docs/native/ops/function.dilate_ggb.md) keeps a
  graph, its dilation factor and its centre linked, including for negative
  factors and restricted domains.

- [`image.by_corners`](docs/native/ops/image.by_corners.md) anchors an
  embedded PNG to two moving points. Registry 1.17 keeps its geometry
  separate from the checked pixel data in the document. Enable PNG
  import with `native.from_ggb(..., embed_images=True)` or `--embed-images`.
  SVG, PNG, PDF, EPS and timeline videos include the image. An export
  to TikZ or standalone TeX raises a format error for these documents.

- Timeline keys for `number.angle` and `number.bounded_angle` are signed
  radians. Sampling, static frames and video preserve complete turns.
  Detect support with `native.has("timeline.angle")`.

- GeoGebra import can retain conditional visibility, checkboxes and a
  restricted set of numeric button actions with
  `native.from_ggb(..., live_controls=True)` or `--live-controls`. Rules use
  typed element references and apply after geometry in timeline frames,
  drawings and exports. The default keeps the saved visibility.
- Registry 1.17 adds GeoGebra-specific operations for derived line gliders,
  oriented points on ellipses and hyperbolas, points on the sampled
  chords of verified circular traces,
  normalized points on arcs, circles and segments, collapsed regular
  polygons, three-point circles that shrink to a point, numbered ray
  and arc intersections and sliders with live
  bounds. A missing angle opens the corresponding end of the range.
  Use `native.bounded_inputs` to commit additional clamped input values
  with a user edit.
- [`function.from_graph`](docs/native/ops/function.from_graph.md) keeps
  imported graph calls linked when the base formula or its domain changes.
  Calls use the existing expression limits after substitution.

### Fixed

- Label placement skips disjoint or touching boxes when scoring overlaps.

- Empty GeoGebra click and update handlers on planar figures no longer
  count as lost scripts. Button actions still require a single supported
  handler.

- A missing or nonfinite point coordinate in a GeoGebra file no longer
  interrupts the import of unrelated objects. A saved position that
  overflows during conversion cannot replace a computed point.

- Long unary plus sequences in numeric expressions and oversize
  superscripts no longer escape the formula reader. Sparse command
  outputs honor their capacity limits even with very long ordinal
  strings. An invalid label mode no longer removes its geometry.

- GeoGebra commands, formulas and hidden helper objects now resolve forward
  references in dependency order. Cycles and missing inputs are reported.
  A named polygon side can stay defined when another vertex disappears.
  A point on an imported derived line keeps the original affine frame
  through dragging, animation and removal of a geometric condition.
- Imported intersection names follow a structurally shared point of the
  two paths when the saved coordinates identify both branches uniquely.
  The report flags ambiguous names at contact and at part boundaries.
- Imported points on ellipses and hyperbolas keep a local reference
  direction when the curve's axis reverses. The report flags five-point
  conics where changing the curve kind can interrupt the motion.
- The GeoGebra report separates frozen captions from geometric value
  checks. It identifies duplicate saved common tangents at double contact
  and retains the absent branch for later motion.

## [1.36.1] - 2026-12-21

### Fixed

- Inline math in `text.free` keeps degree signs visible in rendered images
  and TikZ/TeX exports, including values from live `measure.angle` references.

## [1.36.0] - 2026-12-21

### Added

- [Structured text blocks](docs/native/ops/text.block.md) support styled
  paragraphs, relative font sizes and editable inline and display math.
  Check `native.has("text.block.v2")` and registry 1.16 before saving.
  Existing literal blocks and live `text.free` references keep their format.
- Native formula validation reports the failing run and source offset.
  Selection boxes, glyph paths, metrics and overflow warnings share the
  same layout used by SVG, PNG, PDF, EPS, TikZ and video frames.

## [1.35.0] - 2026-12-03

### Fixed

- Native automatic label placement breaks ties by display name and resolved
  label facts, not element IDs. Document label tasks, dynamic placement and
  keyframe snapshots use the same ordering. Document tasks use a versioned
  sort key with fixed fields and canonical colors. Unnamed native value
  labels no longer expose internal bridge names in paint snapshots.
  Classic placement is unchanged.

## [1.34.1] - 2026-12-03

### Fixed

- JSXGraph exports preserve native paint ranks in construction fill order.
  The existing paint snapshot orders render nodes after their dependencies
  have been created.

## [1.34.0] - 2026-12-03

### Changed

- Native GeoGebra import records the GeoGebra drawing order (layer, object
  type priority, construction step, output slot) in the optional
  `elements[id].paintOrder` field, an integer from 0 to 2^53 − 1. Within a
  paint layer, elements with a rank are drawn by rank, elements without one
  follow them in construction order, so the result no longer depends on
  operation IDs. Documents without the field draw exactly as before.
  Library edits give new elements the next ranks and keep the relative
  order of copied elements. TikZ and SVG exports follow the same order.
- Earlier library releases reject documents containing `paintOrder` during
  schema validation. This includes GeoGebra imports written by this release.
  The construction format and operation registry versions are unchanged.

### Fixed

- Native GeoGebra import reports the cause of undefined zero-radius circles
  and their descendants even when the coincident points lie on loci verified
  by different proofs.

## [1.33.0] - 2026-12-03

### Fixed

- Native GeoGebra import can verify a line traced by an affine triangle
  centroid and a closed circle traced by a rotating equilateral triangle
  center. Both keep the locus ID and source appearance, and every
  dependant is checked again against the final document. Gliders outside
  the proved chord envelope stay diagnosed; an undefined zero-radius
  circle names its cause along the whole dependent chain and is never
  replaced by a substitute circle.

## [1.32.1] - 2026-12-03

### Fixed

- Native text-block rendering no longer fails when a busy machine delays
  building the fixed glyph atlas: the per-tool limit is now 120 s instead
  of 5 s.

## [1.32.0] - 2026-12-02

### Fixed

- Native GeoGebra import can verify a branch-free midpoint trace driven
  by a point on a segment or circle. For a verified circular trace, a saved
  glider between its projected chord and the corresponding arc can pass
  without changing its parameter, drag or the sampled geometry.
- Native GeoGebra import keeps constant-parameter points on segments,
  segments with area-scaled endpoints, and explicit minor angles between
  segments live. Indexed arc–ray intersections remain saved pictures when
  coordinates are available.
- Native GeoGebra text import tolerates roundoff in live anchors and
  completes a literal trailing numeric radical without expanding macros.

## [1.31.0] - 2026-12-02

### Fixed

- Native GeoGebra import keeps nested point-based `Vector` expressions and
  point coordinates in function graphs live. Supported calls to other graphs
  import as partial snapshots with live inputs but no link to the callee.
- Classic GeoGebra import reads `label:=` on implicit equations and keeps their
  contours live across construction rebuilds when referenced points move.
- GeoGebra import matches all four common tangent branches together and
  reports a saved duplicate at contact when its native branch is absent.
  The second indexed circle intersection uses the solver's local tangency
  criteria. A rebuilt segment with a zero carrier is checked against its
  saved endpoints and length.

## [1.30.0] - 2026-12-02

### Fixed

- Classic-backed native GeoGebra transfer preserves saved angle sizes,
  ranges, arcs, ticks, arrow direction and segment chevrons. Direct import
  reports include saved arc sizes and flipped arrow ends without changing
  exact dash patterns. An explicit `decoration=0` emits `tick_count: 0`
  for segments and `1` for angles. Unknown codes emit no count. Literal
  `remap` targets for markers are diagnosed instead of pinned.
- Report active classic export dashes that native polygon and sector
  outlines cannot draw. Preserve the derived butt cap on an open sector
  arc even though its native stroke stays solid. Updated
  `style_import/matrix.json` and `style_import/fills.json`. Classic exporters
  are unchanged.
- Native paint reports the rendered dash phase of clipped rays for relative
  and exact patterns. Added `style_import/marks.json` covering the clipped
  ray phase, vector heads and separately colored manual marks.

## [1.29.0] - 2026-12-02

### Added

- Opt-in native GeoGebra view import (`view_defaults=True` or
  `--view-defaults`) carries the classic axes, major grid and source
  background where representable. The report separates view approximations
  from named omissions in the construction and its appearance.
- Native documents with a saved source background
  (`viewDefaults.sourceBackground`) use the same effective color for the
  sheet, hollow points and background fill references. An explicit style
  color takes precedence over the saved color. Documents without a saved
  color retain their previous paint and export behavior.

## [1.28.0] - 2026-12-02

### Fixed

- Native GeoGebra import keeps classic label visibility, scalar values on
  circles, name fallbacks, and caption text. Caption-and-value joins,
  dynamic text references, and GeoGebra caption inserts retain their
  saved text when they cannot stay live. The import report identifies
  frozen or unsupported captions. Updated `ggb/ggb_labels.json`,
  `ggb/ggb_function_saved_point_value.json`, their source scenes, and
  `style_import/matrix.json`. Added `labels/ggb_import.json`. Classic
  exporters are unchanged.
- Native GeoGebra caption import preserves mixed TeX, handles literal
  percent pairs and vector components, and distinguishes undefined saved
  values from missing data. Caption snapshots use file precision through
  15 decimals without changing editable GeoText precision. Updated
  `labels/ggb_import.json`.
- GeoGebra caption import rejects unclosed TeX and incomplete saved
  coordinates, preserves existing TeX escapes, and keeps both literal
  percent signs in `%%` pairs. Updated `labels/ggb_import.json`.

## [1.27.0] - 2026-12-02

### Fixed

- Classic-style GeoGebra transfer omits the opacity paired with an omitted
  literal color-table target even when another rule overrides its color.
  Raw and independently authored opacity still transfer, including zero.
  The transfer also carries named fill patterns and layer overrides, including
  label layers. A visibility remap miss leaves the saved or evaluated flag
  unchanged. Updated `style_import/matrix.json` and added `style_import/fills.json`.
- In all native documents using `rendering.fill_order: "construction"`,
  a closed conic's separate fill follows its effective body layer unless
  an explicit `z_index_fill` is set. Saved GeoGebra layers take precedence
  and the appearance patch no longer pins an automatic layer. Area order
  and other split-fill types are unchanged. Covered by `paint/paint_fill_order.json`
  and `style_import/fills.json`.
- Polygon side outputs now use layer 10 in all native documents styled with
  `rendering.polygon_boundary_layer: "top"`, including bundled presets
  that set it. Like classic rendering, this setting overrides individual side
  layers without raising the polygon body or unrelated segments. Covered by
  `style_import/fills.json` and the new cases in `paint/paint_fill_order.json`.
  The rendering key is listed in `style/keys.v1.json`.

## [1.26.0] - 2026-12-02

### Added

- Opt in to GeoGebra label placement at native import with
  `label_placement="ggb"` or `--label-placement ggb`. Native rendering,
  paint and label layout replay the original placement as geometry and
  export scale change. Manual world offsets still take precedence, and
  the default import remains unchanged.

### Fixed

- Native paint and label layout place arc and sector labels at the same
  point as the SVG renderer (on the arc's middle direction) instead of the
  circle centre.

## [1.25.0] - 2026-12-02

### Added

- Add a versioned GeoGebra style input and a native appearance resolver.
  It shares classic import rules without loading Manim and keeps winning
  table and policy preset references when needed and valid in the target
  stack. Literal color targets and policy constants stay unpinned.
- Add the optional `style_input` keyword to `native.from_ggb` and the
  `--style-input` flag to `from-ggb`. Both are off by default. When enabled,
  the report includes `elements[].ggb_style_input` and warns when it omits
  a non-finite legacy value.

## [1.24.0] - 2026-12-02

### Added

- Native GGB import keeps literal triangle centers 1–4, equal nonzero
  trilinears, positioned literal text, mixed line/segment bisectors, and
  supported segment angles editable through existing operations.
- GGB import reports include typed show-condition references, saved Boolean
  results and a reverse index for visibility targets.
- GGB pen strokes are carried as styled world-coordinate paths in import
  reports without adding operations to the construction.
- Native registry 1.15 extends the existing similarity operations to conics
  without changing their signatures. GeoGebra conic translations, rotations,
  reflections, and dilations import as editable constructions with saved-matrix
  value checks.
- `animageo.native.labels` separates label task collection from solving with
  `build_label_task`, `build_document_label_task` and `solve_label_task`.
  The `animageo-label-task/v1` JSON format and per-pass parity fixtures
  in `animageo/native/parity/v1/labels/` support browser and JS consumers.

### Changed

- Native GGB import uses saved values to resolve supported show conditions
  and reports conditions that could not be resolved. Conditions do not stay live.
- GGB object scripts are dropped without dropping supported geometry or its
  dependents. Button widgets are not put in the construction and no scripts
  are run.
- Import audits count report-only controls and ink separately from lost
  objects and report `picture_full` alongside unchanged strict `full`.

### Fixed

- Bound pen decoding across each GGB file and report strokes that exceed
  the budget or contain invalid style values as losses.
- Omit empty import-report extensions so simple reports remain compatible
  with the previous schema.
- Keep decoded text and saved positions for static `Text` fallbacks when
  their live anchors cannot be imported.
- Check saved GeoGebra conic matrices in local coordinates so a distant
  translation cannot hide an incorrect size. Leave numerically ambiguous
  comparisons unchecked.
- Read GeoGebra command inputs by index regardless of XML attribute order
  and reject non-contiguous indices.
- Label task builders and the solver reject non-finite data with field
  diagnostics. Unbounded angle arm limits use JSON `null`.

## [1.23.0] - 2026-12-02

### Added

- Plane exports accept `content.world_per_style_px` in the inclusive range
  `[1e-9, 1e9]` to size decorations in world units during bounds measurement,
  label placement, and rendering.

## [1.22.1] - 2026-11-23

### Changed

- The sheet of a plane in a space flat scene is widened by 0.12 of the size
  of its points and sections on each side (`section.SHEET_MARGIN`, the
  default of `plane_sheet`) instead of 0.25: a cutting plane no longer shows
  as a large parallelogram far beyond the solid. Flat scenes of planes change
  in every look (the trace is cut by the sheet); the space flat-scene and paint
  parity fixtures are regenerated.

## [1.22.0] - 2026-11-23

### Added

- Text blocks set the school symbols `° ∠ △ ⊥ ∥ π √ ² ³ ≤ ≥ ≠ ≈ × − · ′ ″ …
  ∈ ∞ ∘`, including the ellipsis that phones type for three dots. They take
  the glyphs and metrics of the other fonts of the label template and are
  placed as the TeX they stand for. Such glyphs have layout codes from 256;
  the text-block metrics version changes.
- `native.UnsupportedGlyphError`, a `ValueError` with code
  `unsupported_glyph`, names a character without a glyph and the code-point
  offset of its grapheme in the plain text.
- `space.min_registry_version(doc)` gives the oldest space registry a
  document fits. A document that declares an older version than its
  operations need gets the warning `needs_newer_registry`.
- `space.prepare_render` accepts `inputs=`, the inputs of the flat scene
  (not together with `evaluated=`).
- The space mark sidecar may carry `diagnostics`; render reports expose them
  as `spaceMarkDiagnostics`.

### Changed

- A fourth and later class of equal segments in space gets the diagnostic
  `mark_classes_exhausted` and no ticks, as on the plane.
- An `overlap_order` diagnostic carries `approximate: true` when a pair of
  solids needs more separating-axis work than the per-pair budget; such a
  pair is treated as overlapping.
- The space fixture that probes a newer registry declares version `99.0`.

### Fixed

- The overlap test of convex solids no longer grows with the product of their
  edge counts: parallel edges count once, a point inside both bodies proves
  an overlap, and the work per pair is bounded.
- The space mark sidecar check bounds tick and right-angle coordinates by the
  sheet frame and bounds tick directions and right-angle reach; projected
  marks never emit non-finite strokes.
- A space scene of straight lines whose points are hidden no longer fails as
  empty; it is framed by the points the lines are built from.
- A right angle in space keeps its mark in scenes far from the origin.

## [1.21.0] - 2026-11-22

### Added

- Experimental space registry 1.1 adds straight lines, parallel and
  perpendicular constructions, and point projections onto lines and planes.
  Existing space operations can still produce registry 1.0 documents.
- Spatial rendering resolves styles, point labels and construction marks.
  New parity fixtures cover line projection and the spatial paint scene.
- New space functions: `space.resolve_paint`, `space.prepare_render`,
  `space.render_plane` and `space.layout_plane_labels`; `SpaceBuilder.line`,
  `parallel`, `perpendicular_line`, `perpendicular_plane`, `projection_line`
  and `projection_plane`.
- Space documents take `viewDefaults.autoMarks` (`equalities`,
  `rightAngles`), `suppressedMarks`, and the appearance overrides
  `right_angle_marker` and `right_angle_size_px`.

### Changed

- Intersecting solids lose their fills: such a pair reports `overlap_order`,
  and the solids keep their edge and section strokes.

### Fixed

- Straight-line projections remain stable under large translations.

## [1.20.0] - 2026-11-21

### Added

- Native registry 1.14 adds `text.block` for literal text with deterministic
  wrapping, alignment and font metrics shared by exports and video.
- Each block supports up to 20,000 Unicode code points and 200 paragraphs.
  Rendering checks scene limits on blocks, code points, glyphs, outline points
  and raster size before drawing.

## [1.19.0] - 2026-11-14

### Added

- Native registry 1.13 adds circle-to-conic conversion, finite directrices
  and asymptotes, point polars and conjugate diameters. The five new operations
  use the `conic_elements` module group, canonical native-frame order, fixed
  output slots, length-based checks and analytic parity fixtures. Existing
  conic-part and tangency signatures and fixtures remain unchanged.
  `has("conic_elements")` announces the complete module and import support.
- GGB import map 10 reads conic elements independently of classic dispatch,
  including public axis and diameter aliases. Saved points and lines bind
  injectively to fixed output slots, preserving sparse labels, undefined
  objects and two coincident circle foci. Circle parts use hidden owned
  adapters; Center selects `point.center` for actual circle inputs.
  Existing DSL conic factories share these lowerings. Unsupported scalar,
  pole and function-asymptote signatures keep explicit refusals.

### Fixed

- Saved GGB line coefficients whose norm overflows binary64 are rescaled
  before comparison instead of being treated as degenerate.

## [1.18.0] - 2026-11-14

### Added

- Native registry 1.12: graph tangents at a live abscissa, contact points,
  composed normals and scalar line slopes. Graph corners, jumps and infinite
  derivatives are undefined. Strict conic tangents, distinct tangents through
  a point and tangents parallel to an oriented line support finite contacts,
  paired fixed slots and deterministic geometric order. `has("tangency")`
  announces all five operations, their reasons, policies and parity fixtures.
- GGB import map 9 and existing Python DSL factories now translate graph
  tangents, conic tangents through a point or parallel to a line, and line
  slopes. XML definitions survive classic failures. Point/function tangents
  use a live x-coordinate helper, and grouped conic outputs match normalized
  saved line coefficients. Sparse labels keep their original ordinals;
  coincident named conic tangents explicitly refuse the whole group.
  Earlier point/circle tangents and circle/circle import behavior are unchanged.

## [1.17.0] - 2026-11-14

### Added

- `has("fill_order")`, independent `z_index_fill` for polygons and angles,
  and additive paint `fillOrder`/`partOrder` lists. Native documents default
  to area ordering; classic scenes retain construction ordering and their
  previous export bytes. An explicit `rendering.fill_order` selects either
  mode. Only explicit fill layers disable area sorting; outline and label
  layers remain independent, including imported and previously stored z.
- Shared winding-aware area and structural ordering for Cairo/manim output,
  with stateless update/seek ordering, fitted angle-marker areas, fixed-layer
  slots and distinct full/zero native arc domains. Solid polygons retain
  nonzero winding and patterns even-odd. Geometry measures and operation
  registry records are unchanged.
- TikZ emits independent fill, stroke and label runs using the shared paint
  plan, including explicit fills above labels and clipped paths with holes.
  JSXGraph exports an additive `paintOrder` snapshot in `animageo-board/v1`,
  HTML and JS. The runtime applies it once after creating the board; local
  drag keeps that order and a new export recomputes it. Solid winding and
  hatch/crosshatch/dots are preserved on the export frame. Classic exports
  without an explicit mode or independent fill override retain their bytes.

### Changed

- Native documents now order fills by area by default: a larger automatic
  fill is painted below a smaller one regardless of construction order, and
  paint output carries the order in `fillOrder`/`partOrder` with automatic
  fills on the common fill layer. Set `rendering.fill_order: "construction"`
  to keep the previous order. Classic scenes are unchanged unless they opt
  in. TikZ and JSXGraph do not draw label halos; in area mode the halo part is
  reported as skipped in the export coverage while the label itself is kept.

### Fixed

- Label placement with `respect_current_position` and no authored label
  offsets now gives exactly the layout of the flag being off; the flag alone
  used to run the final clearance pass and shift some labels by a few pixels.

## [1.16.0] - 2026-11-13

### Added

- Registry 1.11 function analysis: distinct global polynomial roots, polynomial
  extrema, a root from an initial abscissa, one or several roots on an interval,
  interval extrema and scalar function values. The complete module is available
  through `has("function_analysis")`, with seven operation records and step
  phrases. Existing registry 1.0–1.10 signatures and behavior remain unchanged.
- Numerical searches split finite continuous pieces around detected holes,
  poles and jumps. Near-root selection uses damped Newton followed by bounded
  right-first bracket expansion; a single interval root prefers continuous
  bisection, otherwise the smallest result of the full interval search.
  Tangencies occupy one slot, fixed repeated outputs report the full
  `detail.found` count, and extrema also report `detail.kind`. Every path shares
  the deterministic evaluation budget and preserves upstream recovery.
- Independent normalized graph checks, analytical shared curves fixtures and
  point/number SVG output coverage. Numeric controls and function AST/refs retain
  full precision in fixtures. Loading metadata `moduleGroup` also covers the
  six existing region, expression and locus operations without changing their
  signature hashes. Browser porting remains separate from the native operation
  feature.
- GeoGebra function analysis import (mapVersion 8): XML readers translate
  polynomial, near and interval roots, polynomial and interval extrema,
  function intersections with coordinate axes and scalar function calls.
  Multi-output commands preserve source ordinals, distinct native ranks,
  undefined outputs and live references. Inline functions and numeric
  expressions use owned helpers. Saved-coordinate differences remain explicit
  `differs` results, and unsupported signatures are refused. Reproducible
  source archives and shared `ggb_function_*` parity fixtures cover saved
  values and changed inputs, including known differences from GeoGebra.

## [1.15.0] - 2026-11-13

### Added

- Operation registry 1.10: the family `operand` (`number`, `point`, `vector`,
  `function`) and the optional key `result` (`"num"` or `"vec"`) of an `expr`
  input, which declares a typed expression slot. `result` enters the
  signature hash only when present, so the records of 1.0–1.9 and their
  hashes stay unchanged; documents declaring registry 1.9 or older read and
  evaluate as before. The registry check refuses a `result` on a slot that is
  not `expr`, a value other than `num`/`vec` and a `result` next to `vars`.
- Typed expressions (`has("typed_expressions")`; `docs/native/expr.md` §6):
  in a slot with `result` a formula computes numbers and pairs — points
  and vectors as pairs `(x, y)` (a vector by its components), `(a, b)`,
  `f(t)` of a function, `x(V)`, `y(V)`, `abs(V)` (the length), the sum and
  difference of pairs, a pair times or divided by a number and the dot
  product of two pairs. A type mistake (`A + 1`, `sin(A)`, `u / v`, a
  formula of the wrong type) is the issue `formula` at its node, as any
  refused tree; evaluation reports only `out_of_domain`, `non_finite` and
  `upstream`, checks each component and turns `−0` into `0`.
  `expr.problems` takes the element types of the refs and the result,
  `expr.evaluate_typed` computes a typed tree and `expr.to_text` prints
  `(a, b)` and `f(1)`.
- `point.expression` and `vector.expression` (registry 1.10, beta): a point
  and a vector from the origin by a typed formula over numbers, points,
  vectors and functions (`A + u`, `t·A + (1 − t)·B`, `(c_x, 4)`,
  `(2, f(2))`). They draw, take labels and move through
  `appearance.<id>.drag.via` like any dependent point; describe prints the
  formula; «Команды» print the operation with `unprintable_operation` and
  an edit keeps it.
- GeoGebra import reads point and vector expressions directly from XML:
  `A + v`, `A + B`, `2A − B`, numeric coordinate pairs, point/vector
  components and function values. Formula vectors start at the origin;
  `Vector[(a, 0)]` in command arguments uses an owned, hidden helper.
  Saved point coordinates and vector components check the result;
  unsupported formulas report their source text. Existing vector
  lowerings and constant points retain their minimum registry.
  The import mapping version is 7 (version 6 shipped in 1.14.0).
- `line.equation` (registry 1.10, `has("line_equation")`): lines from scalar
  equations with live numeric parameters, GeoGebra orientation,
  `not_linear` and `degenerate_line` diagnostics, ordinary line rendering
  and intersections, and import of free GeoGebra line formulas with saved
  coefficient and orientation checks.
- A point on a sampled locus (registry 1.10): `path` now accepts `locus`
  in `point.on_path` and `point.closest`, with a normalized sample-index
  parameter, projection, drag and an inverse through the classic bridge.
  Null samples and large jumps remain breaks; empty and stationary paths
  report `empty_locus` and `degenerate_locus`. GeoGebra `Point(locus)`
  imports as a glider; `Point(locus, t)` uses the new dependent
  `point.on_locus`, retaining a numeric parameter reference. Saved points
  are checked against `<coords>`; dependent segments remain editable.
  Parity fixtures cover locus points, gaps, degeneracy, dragging and import.
- Parity fixtures of typed expressions: `parity/v1/expr/typed.json`
  (`animageo-expr-cases/v1`, 93 cases with the expected value, the text of
  the formula and the pointers of type errors; `python -m animageo.native
  fixtures expr [--check]`, read by `fixtures verify`) and the scenes
  `typed_point_expression`, `typed_vector_expression`, `typed_expr_chain`.

## [1.14.1] - 2026-11-13

### Fixed

- Automatic label placement with `respect_current_position` no longer takes
  the offset a point is born with (`[0.5, 0]`, to the right of the point) for
  a position someone chose. An offset keeps its side only when an author set
  it: in `elem.style`, in the style's `overlay` or `defaults`, or imported
  from GeoGebra. Every other label is laid out fresh — outside the figure, on
  the bisector of the widest gap between its lines — as a repeated placement
  pass already did. One pass of `native.layout_labels` (a document frame with
  pinned bounds, say) used to leave such labels to the right of their point,
  often inside an angle of the figure.
- The command line takes a number only where the operation registry lets a
  literal stand: in a slot of type `number`, and in a family listed in
  `numberLiteralSince` once the document declares that registry. `ГМТ(Y, 1)`
  used to write the number into the point slot of `locus.of_point`, which
  validation then refused; now the command reports that the argument does not
  fit the slot.

## [1.14.0] - 2026-11-13

### Added

- Operation registry 1.9: the family `path` takes `conic` and `function`, and
  the new type `region`. The records of 1.0–1.8 stay unchanged; documents
  declaring registry 1.8 or older read and evaluate as before.
- `point.on_path` takes a conic and a graph (registry 1.9, `path` families
  `conic` and `function`). On an ellipse the parameter is the
  eccentric anomaly from its major axis and wraps over 2π; on a hyperbola it
  is `t` of `(±a·cosh t, b·sinh t)`, the branch given by the new input key
  `branch` (±1, default 1); on a parabola `t` of `(p·t²/2, p·t)` from the
  vertex; on a graph the abscissa, clamped to the domain (no point in a gap or
  at a pole: `out_of_domain`). The input key `pathKind` records the kind of
  conic the parameter was written for: a conic that changes kind leaves the
  point `undefined` with the new reason `path_kind_changed` until it is moved.
- `point.closest` takes a conic and a graph (registry 1.9): the nearest point,
  on a hyperbola of the nearest branch; ties go to the smaller parameter and
  are recorded as decisions (`closest_axis`, `closest_branch`). A graph is
  searched over its domain inside four times the document bounds (a grid of
  512 cells, then a golden-section search: about 1e-8 on flat minima).
- `native.project_input(doc, element_id, xy, *, inputs=None)`: the whole input
  of the projection onto a path, with `pathKind` and on a hyperbola `branch`;
  `native.project` still returns the parameter.
- `native.drag` moves a point on a conic or a graph: a hyperbola point takes
  the nearest branch; through a `drag.via` hint the parameter of an ellipse
  wraps and a hyperbola point keeps its branch. `point.on_function` keeps the
  rule of 1.12.0. `sample_timeline` gives a point on an ellipse the period
  2π and keeps `branch` and `pathKind`; condition recipes and the `move`
  command request write the whole projected input. New fixtures in
  `fixtures curves` and `fixtures drag`.
- GGB import (DSL map version 6): `Point(<conic>)` becomes `point.on_path` with
  the projected saved point (its `pathKind` and hyperbola branch);
  `ClosestPoint(<conic>, P)` and `ClosestPoint(<function>, P)` become
  `point.closest`; `Point(f)` on a function with a domain or an `If` becomes
  `point.on_function` (before: `unsupported_signature`). All are checked by
  the saved values. `Point(<conic>, t)` stays unsupported. In the example
  files two pictures become editable (a regular hexagon inscribed through
  `Point(<conic>)` and the lens scene), with every dependent object.
- Classic: `ClosestPoint` of a conic and of a function graph
  (`closest_point_Kp`, `closest_point_Fp`; 478 dispatch signatures). A
  degenerate conic, or a graph with no value in the window of the default
  bounds and the abscissa of `P`, gives no point.
- Regions (registry 1.9; `has("regions")`; `docs/native/kernel.md` §16.2):
  - the type `region`: closed rings of line, arc and sampled graph pieces,
    outer rings counterclockwise and holes clockwise, with their exact area;
    the family `bounded` takes it, new families `limit` (a number or a point;
    a number literal fits in a document of registry 1.9 or newer —
    `_types.json → numberLiteralSince`, `Registry.takes_number_literal(slot_type,
    version)`; any other family slot takes a reference only, as before),
    `graph_bound` and `contour`, new reasons
    `empty_region`, `flipped`, `boundary_crossing` and `discontinuous`;
    `measure.area` and `measure.perimeter` of a region;
  - `function.area_between` (beta): the region between a graph and a second
    graph, a non-vertical line or the x-axis, from `a` to `b` (numbers,
    number literals or points) or, without limits, the lobe `lobe` between
    the roots of their difference in the search window. A ring per lobe; a
    pole or a jump of a graph is `discontinuous`, a limit past the domain
    `out_of_domain` (`docs/native/ops/function.area_between.md`);
  - `region.by_boundary` (beta): the region bounded by a chain of pieces —
    piece `i` on the line, segment, ray, circle or arc `curves[i]` from the
    point `from[i]` to `to[i]`, a whole circle from a point to itself — and
    by the contours of `inside` and `outside` (polygons, circles, sectors,
    circle segments). The rings are assembled by element IDs, so the region
    does not flow into a neighbouring face when the figure moves. A vertex
    off its carrier is `not_on_curve`, a piece past the part of its carrier
    `outside_part`, a ring of zero area `empty_region`, pieces that cross or
    touch away from a common vertex or a hole that leaves its ring
    `boundary_crossing`, a ring of the chain turned over `flipped`; graphs
    and conics as carriers are `unsupported_signature` for now, more than
    256 pieces is `error/limit_exceeded`
    (`docs/native/ops/region.by_boundary.md`). `validate` reports a chain
    that does not close as `region_chain`; `kernel.Input` carries the
    element ID of a reference argument (`id`);
  - paint and output: the default paint is the fill of a polygon of the
    same style (`presets.color.accent`; `fill_opacity`, `fill_pattern` and
    the `hatch_*` keys of `defaults.polygon` of the style in use, copied into
    `defaults.region` by `StyleConfig` unless the style sets its own; no
    stroke), so a style with another `defaults.polygon` fills a region as it
    fills a polygon; `style_keys()` and `resolve_paint` know the type
    `region` (a dashed stroke fitted to each ring, `stroke.dash.rings`). The
    renderer fills the rings with their holes in SVG, PNG, PDF, EPS and
    video, TikZ by `even odd rule`, the hatch runs over the rings, JSXGraph
    draws a static filled curve;
  - labels: the stroke of a region is a label obstacle, its fill is not (as
    with a polygon). The label solver of the web client
    (`animageo.native.labels.r4`) reads a new key `regions` of the display
    list (pieces `segment`, `arc`, `chain`; a paint width of 0 drops the
    region), the classic placement the pieces of a `Region` whose stroke
    width and opacity are above 0;
  - fixtures: `curves/region_*` with every status of both operations,
    `paint_regions.json` (an annulus among them) and
    `tests/native/fixtures/labels_r4/regions.json` (a stroked region, the
    same region without a stroke, an annulus).
- `python -m animageo.native import-audit <paths…> [--weights FILE]
  [--json OUT] [--web-registry X]` (`animageo.native.convert.audit`): imports
  every `.ggb` of the given files and directories and prints one line of
  weighted totals — files, full files, objects, editable, lost (unsupported +
  closure), picture, differs and its `value_unchecked` part. `--weights` is
  `{sha256: count}`; `--json` writes the totals and a row per file;
  `--web-registry X` adds the line of a consumer of registry `X`, where the
  operations of a newer registry are pictures and what depends on them is
  closure.
- GGB import: a function saved with its label in front, `i: y = (-abs(x)) + 4`,
  is read as `y = (-abs(x)) + 4` (`function.expr`); before it was
  `parse_error` with its dependents in closure. A label of another object
  there is `formula_unsupported`.
- GGB import: the angle of `Rotate(P, <expression>, O)` given by angle
  arithmetic — `-theta`, `4 * (α_{2} - 90°)`, `180° - γ` — is read from its
  text and becomes a hidden `number.expression` helper of the rotation; an
  angle of a figure in it is measured by a hidden `measure.angle` helper
  (registry 1.4). The rotation is checked against its saved image. Before it
  was a picture (`formula_unsupported`) with its dependents in closure; an
  expression outside the formulas still is, with the expression in `detail`.
- GGB parity fixture `ggb_rotate_angle_formula` (`parity/v1/ggb`): a rotation
  by `-theta` of an angle slider, a rotation by `4 * (α_{2} - 90°)` of an
  angle of a figure and a function `i: y = (-abs(x)) + a`, saved and after
  moving the slider, the figure and the number.

### Changed

- GGB import: every hidden helper of the import (an anonymous argument, an
  axis, the angle of a rotation) has `role: "aux"` and
  `origin: {kind: "auto", source: <operation of the object it was made for>}`,
  as the helpers of marks of the web; the document of a file with helpers
  changes accordingly (fixtures `ggb_inline_arguments`, `ggb_regular_outputs`,
  `ggb_axis_projection`).
- `native.edit.delete`: an element with `origin {kind: "auto", source}`
  whose source operation the deletion removed goes too, unless an operation
  that stays reads it — then it moves to that operation (`source` changes;
  `effects.modified.elements`). Automatic marks and elements a condition
  names are left as they are. This is the rule of the helpers of marks of
  the web 1.0.55 (its cases `mark-helpers-delete` and `mark-helpers-shared`
  are in `tests/native/fixtures/owned_helpers_delete.json`); before, such
  helpers stayed behind as hidden orphans.

### Fixed

- Classic functions: the `=` of `<=`, `>=`, `==` and `!=` is no longer taken
  for the definition sign, so a formula without `y =` or `f(x) =` in front,
  `If(-5 <= x <= -1, sqrt(-x))` (and `If(-5 ≤ x ≤ -1, …)`, whose `≤` is
  read as `<=`), is a graph instead of an `expression_parse_error`. An arrow
  (`->`, `→`, `⇒`) is not part of a chain of comparisons.

## [1.13.0] - 2026-11-13

### Added

- Operation registry 1.8. `native.min_registry_version(doc)` gives the oldest
  registry a document fits (a suppressed mark of kind `parallel` needs 1.8),
  and `validate` reports `needs_newer_registry` when a document uses an operation, or a type
  in a family slot, of a newer registry than it declares. Documents declaring
  registry 1.7 or older read and evaluate as before.
- `intersect.conic_conic` (registry 1.8): up to four common points of two
  conics, circles or arcs, in the order along the first input; a tangency
  fills two slots with `multiplicity: 2`; two circles give the slots of
  `intersect.circle_circle`.
- `intersect.function_conic` (registry 1.8): the common points of a graph
  and a conic, circle or arc by ascending `x` in the search window.
- `intersect.nearest` and `intersect.other_than` take a conic or a graph in
  `first` and `second` (registry 1.8, family `curve`): the solutions and
  their order are those of `intersect.line_conic`, `intersect.conic_conic`,
  `intersect.function_line`, `intersect.function_function` or
  `intersect.function_conic`. Their records stay those of registry 1.4 and
  1.1; only a document that uses the new pairs declares 1.8.
- `mark.parallel` (registry 1.8, `beta`): chevrons on two or more lines of
  the new family `straight` (`line`, `segment`, `ray`, `vector`; a side of a
  polygon is its segment), `count` 1–3, value `{kind: "parallel", count}`,
  mark kind `parallel`. The check `parallel` compares the directions
  (`inconclusive` for a segment or a vector of no length). Command
  `ОтметкаПараллельных(AB, CD[, count])` — a pair of points there is the
  segment between them. `load` checks the overrides `stroke`,
  `parallel_count` (0–3) and `parallel_direction` of the mark
  (`$defs/parallelMarkOverrides`). Parity scene `marks_parallel`.
  A visible, defined parallel mark puts `parallel_count` and
  `parallel_direction` on its targets — `backward` where a target runs
  against the first one, so all the chevrons point the same way; the mark's
  `parallel_direction: backward` turns them all, `parallel_size_px` and
  `parallel_shift_px` go along, a target's own keys win; a target that
  turns in an animation turns its chevrons in the frame. Its `stroke` is a
  second decoration channel (`appearance_plan` → `parallelDecoration`
  `{owner, stroke}`; `resolve_paint` and the render report →
  `parallelDecoration` `{owner, color, count, sizePx, shiftPx, direction}`),
  so one segment carries the ticks of an equality mark and the chevrons of a
  parallel mark at once, each in its colour, in the renderer, TikZ and
  JSXGraph. New `paint_marks` cases `mark_parallel_*` and
  `mark_double_channel*`; `style_keys()` lists `mark.parallel`.
- **Automatic parallel mark.** A construct condition `parallel` gets a
  `mark.parallel` on the segments of its two pairs (an existing segment, or
  `segment_of`, else a hidden helper), like the marks of equal segments; it
  goes with the condition and `suppressedMarks` kind `parallel` withholds
  it. Its `count` is the class of the direction: one count per direction
  (modulo a half turn), so the two pairs of a parallelogram take 1 and 2.
  The recipe and shape fixtures and the `recipe_parallel`,
  `shape_parallelogram` and `shape_square` scenes now carry these marks;
  `marks/marks.json` has three new cases.
- GGB import: `Intersect` of two conics, of a conic and a circle and of a
  conic and an arc, with or without the output number, becomes
  `intersect.conic_conic` with its slots bound by the saved values (DSL map
  version 5); before it was a picture (`no_registry_op`). Intersections with
  functions and `Intersect(a, b, <Point>)` are not translated yet.
- `rendering.angle_marker_fit` (off by default): the marker of an angle is at
  most `side_fraction` (0.6) of what each of its sides has — a visible line or
  ray along the side leaves it unbounded, a visible segment or polygon side
  on the vertex along the side bounds it by how far it reaches from the
  vertex (also past the defining point), otherwise the distance to the
  defining point. Lengths compare in output pixels with the
  marker size in style pixels. Every arc moves in by the same amount, the
  spacing between arcs is kept, and a marker whose inner arc or square side
  falls below `hide_below_px` (3) is hidden whole. The value label is placed
  from the fitted size, also when the marker is hidden. The desired sizes stay
  in the style; `animageo.angle_marker.max_desired_px` gives the largest
  desired size that still fits. Applied by the renderer, label placement,
  native paint (`angle.fit`), TikZ and JSXGraph (a static radius).
- Kinds of marks (style keys, off by default; without them every export is
  unchanged):
  - angles: `arc_style` (`solid`/`dashed`/`wave`), `arc_tick_count` (ticks
    across the arcs), `arrow_head` (a head on the outer arc) and
    `fill_pattern` / `hatch_*` on the sector or the square. A decorated
    marker of a right angle is drawn as arcs unless `right_angle_marker` is
    `true`. The value label moves past the decoration. Floors of
    legibility: two waves and more are at least `2A + 2` px apart (4 px with
    the built-in amplitude, not less than `arc_shift_px`) and their inner arc
    holds three periods of at least 4 px — the arcs grow outward to
    `r_in ≥ 12 / Δ` px; a dashed marker with ticks, a head or several arcs
    fitted to fewer than three dashes on an arc shortens its period to
    `max(3, L/2.5)` px and, still short, grows until every arc holds three
    (`L ≥ 7.5` px, past the heads). The growth stops at twice the original
    radius (`r_in ≤ 2·r_base`): beyond it the floor yields — a wave shortens
    its period down to 3 px, then drops periods (at least two), a dashed arc
    drops dashes (at least two); `angle_marker_fit` wins over the growth.
    A single plain dashed arc and an explicit dash are drawn as given;
  - points: `point_fill: "hollow"` — a hole of the point's shape at half its
    size, in the sheet colour, or cut through the drawing below on a
    transparent sheet (`exportSVG` / `exportPDF` with the new keyword
    `transparent=True`, TikZ `background=False`). A hollow point is drawn at
    least so large that its hole holds a disc of 3 output px (a triangle of
    `size_px` 8 at the style scale: 12, a square or a diamond: 8.49, a
    circle: 6); a solid point keeps its size;
  - segments: `arrow_head` (`end`/`start`/`both`) with the sizes of a vector;
  - segments, vectors, lines and rays: `parallel_count` chevrons
    (`parallel_size_px`, `parallel_shift_px`, `parallel_direction`).

  The geometry lives in `animageo/mark_shapes.py` and is shared by the
  renderer, label placement (ticks, heads and chevrons are obstacles), the
  native paint report (`wave`, `arcDashes`, `arcTicks`, `arrow`,
  `overhangPx`, `arcGrowPx`, `arcGrowMaxPx`, `hole`, `givenSizePx`, `parallel`; new fixture
  `paint_marks` with the `floor_*` cases of the floors above), TikZ
  (explicit paths) and JSXGraph (native segment heads, hollow points and a
  dashed single arc; live chevrons on segments; static curves for the other
  decorations).

### Changed

- `from_ggb`, `from_construction`, `parse_commands` and the edits declare the
  oldest operation registry the document fits (`native.min_registry_version`;
  an edit only raises it) instead of a fixed one — `from_ggb` and
  `parse_commands` stamped `1.0` and now stamp up to `1.7` or `1.8`, which
  changes their output for a document that uses a newer operation. Documents
  declaring 1.7 or older read and evaluate as before.
- GGB import: the GeoGebra decorations that had no style of their own become
  the new kinds of marks — a segment's one, two or three arrows
  (`<decoration type>` 4–6) are `parallel_count` 1–3 chevrons, no longer 4–6
  ticks; an angle's one, two or three ticks (3–5) are `arc_tick_count` 1–3
  across one arc and its arrow anticlockwise or clockwise (6, 7) is
  `arrow_head` `end` or `start` on one arc (swapped on an arc drawn the other
  way round, so the arrow follows the drawn arc), no longer 4–8 arcs. Classic
  `loadGGB` (`elem.ggb_style`, `ImportPolicy`, `reloadPolicy` through
  `animageo.style.ggb_resolver.ggb_decoration_style`) and the native import
  report (`ggb_style`) alike; decorations 0–3 of a segment and 0–2 of an angle
  are unchanged. In the 149 example files this changes the drawing of 7 (14
  segments with one arrow — one chevron instead of four ticks); no example
  has an angle decoration of 3–7, and the other 142 export the same SVG and
  TikZ byte for byte.
- An explicit `null` `right_angle_marker` on a right-angle mark draws the
  square, as an absent key does.
- `style_key_ineffective` reports the new reason `single_arc` for `arc_shift_px`
  of an angle or an equality mark of angles drawn with one arc (the count is the
  drawn one: the mark's override or operation count, for an angle its own
  `tick_count` or that of the equality mark targeting it): the shift is the distance between several arcs and has
  nothing to move. Drawing is unchanged; `docs/styles.md` states that
  `arc_shift_px` acts only with two or more arcs.

### Fixed

- Classic GGB import: `Function(<formula>, a, b)` with a formula such as
  `If(x<0, u*x, x+u)` no longer fails with `NameError: If`. The formula is read
  as text by the formula parser (including the numbers it refers to, which it
  then follows) and `a`, `b` become the function's `explicit_domain`.
- `overlay.label_placement.viewport_clamp` no longer lays a label on its own
  point at the edge of the frame. The clamp clipped the solver's centre into
  the frame, but that centre is the label's anchor corner, not the middle of
  the drawn box, so the box could stay half outside and cover its point
  (a point on the top edge of the frame). The frame is now a constraint of
  the layout: a label whose drawn box leaves it takes the best candidate of
  the solver (the same directions, nudges and costs) that lies wholly in the
  frame, clears its own point, touches no more lines and other points and
  covers other labels no more than before. Clipping the drawn box into the
  frame is only the fallback, under the same condition. When even the clip
  would lay the label on its point, on more geometry or deeper on other
  labels, a label the solver left partly in the frame stays there; one it
  left wholly outside while its point is in the picture, which would not
  show at all, takes the cheapest place in the frame whatever it touches
  (off its own point when there is one), and without any the plain clip.
  The label of a point outside the picture is not pulled in.
  Other labels count with a reading gap around them, `max(label_gap_px,
  0.25 em)` (em is the font size of the label), so the clamp does not set a
  label flush against another (two one-letter labels read as one word).
  Labels already in the frame keep their places; without `viewport_clamp`
  the layout is unchanged.
- The frame of `viewport_clamp` is the exported picture — the export canvas
  SVG, PDF and EPS draw, of any aspect — instead of the camera frame, which
  keeps the 16:9 aspect of the renderer around it. A label at the left or
  right edge of a 4:3 or portrait picture could end up outside it.
- The GGB import of `Intersect(sector, line)`: the saved points of GeoGebra
  are the points of the arc, and are bound to the `arc.*` slots of
  `intersect.line_sector` in both argument orders, with and without a number
  (covered by regression tests).

## [1.12.1] - 2026-11-13

### Fixed

- Native GGB import: a dynamic caption that refers to a constant text (string
  literals only, such as `"\[\varphi\]"`) no longer marks its object as not
  fully editable (`differs` / `value_unchecked`): the saved text is exact and
  never needs recomputing. Captions that refer to objects stay as before. Since
  1.11.2 arcs and angles named by such captions were reported as differing.

## [1.12.0] - 2026-11-05

### Added

- `native.drag(doc, inputs, element_id, target)` moves a point towards a target
  by changing input values and reports `ok`, `clamped`, `no_convergence` or
  `singular`; a refusal returns the given inputs unchanged. A free point takes
  the target, a point on a path is projected, a point on a graph takes the x
  of the target within the domain, and a dependent point moves
  through the free inputs named by the new display hint
  `appearance.<id>.drag.via` (a Gauss–Newton solve fixed in
  `docs/native/kernel.md` §8.1). `has("drag")`.
- `validate` checks the hint: errors `drag_via_not_free` and
  `drag_via_not_upstream` (plus `dangling_ref` and `type_mismatch`), warning
  `drag_singular`. Documents without the hint validate as before. A hint is
  display data: `redefine` drops a hint it leaves invalid instead of refusing
  the edit (`effects.removed.drag`).
- Parity fixtures `animageo-drag-parity/v1` in `native/parity/v1/drag`
  (`python -m animageo.native fixtures drag [--check]`).
- `auto_marks`, `add_auto_marks`, `apply_condition` and
  `apply_condition_requests` take `segment_of(data, p, q)` — the caller's rule
  choosing the existing segment (or polygon side) on two points for the
  automatic marks of a condition: equal segments, the chord of a bisector and
  the visible segment of a right-angle request (`docs/native/conditions.md`
  §6). `None` keeps the previous result.
- `animageo.native.labels.r4.layout(display_list, view, memory=None, paint=None)` —
  the label solver of the web client ported to pure Python, with its
  fixtures, so the client can check its solver against Python. Structural
  ties (gaps within 1e-9 rad, costs within a relative 1e-12, the half-octant
  `floor(x + 0.5 + 1e-9)`) are decided by a fixed rule described in the
  module. Rendering does not use it yet.

## [1.11.4] - 2026-11-03

### Fixed

- Automatic right-angle marks reuse existing visible minor-angle, forced-square
  or right-mark presentations with the same vertex and endpoint IDs. Reflex-only
  arcs remain distinct. Existing assertions, conditions, origins and explicit
  marker choices are preserved; hidden or undefined presentations and
  coordinate-only matches do not claim ownership.

## [1.11.3] - 2026-11-03

### Fixed

- Native GeoGebra import preserves supported function definitions, nested lazy
  `If` conditions and live numeric references. Formal variables are normalized
  without renaming referenced objects or replacing their values with constants.
- Ordinary functions retain an unbounded domain independently of the saved
  viewport. Inline `Function` definitions retain supported constant bounds;
  unsupported dependent bounds remain explicitly reported.
- Function import reports verify the source expression, ordered reference
  bindings, source numeric values and domain before marking a function editable.
- Free `Point(f)` graph points retain their source x parameter and follow live
  function references, including undefined states and recovery. Dependent point
  forms and unverified restricted-path semantics remain unsupported.
- Oversized superscript powers and deeply nested signs in literal function
  bounds are rejected by the bounded function parser instead of raising
  conversion overflow or recursion errors.
- Implicit multiplication after a factorial also handles Python tokenizers
  that classify `!` as an error token, preserving the existing formula guards.
- Space parity examples use a finite set of authored source coordinates,
  shipped in `native/space/fixture_inputs.py`, so their construction inputs
  do not depend on platform trigonometric or square-root rounding. Saved
  expectations and kernel tolerances remain unchanged.
- Space fills use accurately summed vertex depths so equal-depth fills retain their ID order across supported Python versions.
- CI installs CairoSVG for existing PNG tests and the `cm-super` font package
  for reproducible Cyrillic label metrics.

## [1.11.2] - 2026-10-29

### Fixed

- Native GeoGebra import preserves the pixel lengths of short/long dashes,
  dots and dash-dot strokes, including width and opacity. Explicit dash
  sequences stay unchanged by path fitting in SVG/PDF/EPS, TikZ and video.
- Nonzero GeoGebra layers carry the order of fills, strokes and labels into
  native appearance. Label modes, visibility and offsets are retained where
  supported; unsupported value/caption modes have explicit warnings.
- Dynamic GeoGebra captions retain the current displayed value of their
  referenced text as a static native caption. The import reports the frozen
  label as simplified; unknown text/TeX and control characters have explicit
  reasons when a caption cannot be retained.
- Slider steps are read from the animation settings alongside numeric bounds.
  Invalid or dynamic bounds, slider UI and automatic animation settings
  (playing, speed, type and step) are reported instead of silently discarded.

## [1.11.1] - 2026-10-29

### Fixed

- Native GeoGebra import distinguishes standard TeX from unknown user macros.
  Supported mathematical and plain texts become editable `text.free` templates
  after checking their displayed value and anchor; object inserts stay live,
  hidden texts stay hidden, and unsupported syntax or control characters keep
  an explicit fallback.
- Native import translates focal ellipses and hyperbolas, parabolas, five-point
  conics, numeric conic equations and conic parts through existing registry ops.
  Line/conic intersections retain their chosen branches when inputs move.
- Regular-polygon outputs respect their XML slots, including omitted sides and
  vertices. Constructions on those sides retain hidden vertex dependencies.
  Implicit coordinate axes and nested circle/intersection arguments remain live;
  points on paths are projected after resolving their upstream intersections.
  A bare `pi` argument (`Rotate(B, pi, O)`) is read as its number. The command
  table is `mapVersion` 4.
- Native GeoGebra import retains hidden dependencies of inline `Translate`,
  `Segment`, `Line` and `OrthogonalLine` arguments, including coordinate
  literals, nested commands and negated or scaled vectors. Imported results
  continue to update when their source points or numbers move.
- Intersection outputs are assigned to distinct solution slots together,
  including undefined and omitted outputs. Dependent intersections use the
  resolved upstream branches; mismatched saved values remain reported.

## [1.11.0] - 2026-10-29

Stable release of the native kernel and the classic renderer from
1.11.0rc1–rc14, including the fixes of the stable 1.7.15–1.7.17 line.
The plane operation registry is `1.7`; the experimental space registry
is `1.0`. Detailed candidate entries follow below.

### Added

- Native documents, deterministic evaluation, construction steps, checks,
  commands, GGB import and conversion, timelines and SVG/PNG/PDF/EPS/TikZ
  and video rendering. The public API and operation signatures have
  compatibility snapshots and a deprecation policy.
- Native graphs, conics, axes and grids; common tangents, circle segments,
  cevians, the nine-point circle and Euler line. Experimental space
  constructions include polyhedra and plane sections.
- Shared style and paint contracts (`style_keys`, `resolve_paint`), label
  halos and typography runs, equality-mark colour and drawn tick count,
  and timeline effects available to downstream renderers.

### Fixed

- Greek letters in text-mode captions and free texts (`γ`, `ω_1`,
  `cos α`, a bare `\alpha`) render in classic and native scenes;
  failed TeX bodies are cached for the process (1.7.17). Unicode
  subscript digits (`A₁`, `B₁₂`) render as TeX indices too.
- Native free texts support inline math and preserve Cyrillic glyphs,
  literal escaped dollars and delimiter semantics. Dynamic value labels
  match the static text, glyph spacing and baseline.
- Still frames and video agree on timeline state, effects, labels,
  equality marks, vector tips, line caps and transparent angle fills.
  Hidden solids no longer prevent their sections from rendering.
- GeoGebra dynamic captions and delimiter-free imported LaTeX formulas
  resolve correctly (1.7.15). Saved intersection coordinates and stable
  solution slots preserve the chosen branch; missing declared outputs
  become undefined and update dependents (1.7.16). Indexed sector/line
  intersections retain GeoGebra's arc-only numbering.
- Damaged cyclic GGB protocol groups fall back to dependency-ordered
  construction steps. Numeric fixture checks tolerate libm rounding
  differences while keeping structural comparisons exact.

### Changed

- Package imports are lazy; the classic API remains available without
  importing manim until needed. Deprecated API removal targets 2.0.
- Classic geometry fixes cover degenerate constructions, missing command
  outputs, signature aliases, vector values and polygon equality; see
  the compatibility table under 1.11.0rc1.

### Security

- Label TeX compiles with `-no-shell-escape`. GGB code parsing and native
  kernel checks restrict executable input; kernel checks cover indirect
  execution and imports as well.

## [1.11.0rc14] - 2026-10-27

### Fixed

- Labels with Unicode subscript digits (`A₁`, `B₁₂`, `M₀`) render in SVG,
  PNG and video without LaTeX errors. Consecutive subscript digits form
  one TeX index (`B_{12}`); label parts and layout measure the same index.
  Text captions and the plain-text fallback support these digits too.

## [1.11.0rc13] - 2026-10-27

### Added

- Independent native equality-mark paint: `appearance[markId].overrides.stroke`
  (`#RRGGBB`) colours the ticks/arcs without changing the target's stroke or
  fill. `tick_count` (`0..3`, integer) controls the drawn count; `0` hides the
  decoration, and the operation's semantic `count` and equality checks stay
  unchanged. On a right angle an explicit `tick_count` draws that many arcs
  instead of the square; a colour alone keeps the square. Omitting the keys
  restores the previous appearance. Target count
  and size overrides retain priority; the first visible, defined mark by ID
  owns the colour, including its fallback to target stroke. These channels
  follow the mark's visibility and effects when seeking or rendering a timeline.
- Equality targets in `resolve_paint` and render reports include `decoration`
  with its owning mark ID, actual colour, count and sizes. Existing paint
  fields remain compatible without the new overrides. The exported style
  contract includes both keys for downstream override/schema generation.

### Fixed

- An initially undefined equality mark restores its decoration when it becomes
  defined in a timeline, including when its semantic `count` uses the default.
- GGB import keeps an acyclic construction when damaged protocol breakpoints
  form cyclic step groups. It reports `protocol_steps_dropped` and restores
  dependency-ordered steps instead of raising an internal error.

## [1.11.0rc12] - 2026-10-26

### Added

- Native school constructions: `line.common_tangents` (external/internal,
  branch 0/1), `sector.segment`, `triangle.cevian`, `circle.nine_point`
  and `line.euler`, with construction steps, Russian command names and
  parity fixtures. Triangle operations accept three points or a triangle
  polygon; a cevian accepts its two ends or a polygon, vertex index and
  side parameter. These operations require registry `1.7`; existing
  signature hashes stay.
- `circlesegment` values preserve the counterclockwise arc and close it by
  its chord, with area/perimeter/radius measures, boundary points,
  transformations, hatching and SVG/PNG/PDF/TikZ/video rendering. They
  are excluded from the `curve` intersection family.
- Registry input alternatives and string parameters (`kind: "string"`),
  including quoted strings in construction commands.
- Missing common-tangent branches return `undefined/branch_absent`;
  coincident circles return `undefined/coincident`. At tangency only
  index 0 exists in that pair, with `multiplicity: 2`. A degenerate
  triangle has no nine-point circle or Euler line; coincident circumcenter
  and orthocenter have no Euler line.

### Fixed

- Dashes and equality ticks always have `butt` caps in every export, even
  when the element style requests round or square caps. Solid strokes
  keep their configured caps.

## [1.11.0rc11] - 2026-10-26

### Fixed

- Labels and free texts with Greek letters outside math (`γ`, `ω_1`,
  `cos α`, `угол φ`, a bare `\alpha`) compile: under the T2A template such
  a letter, with its index and primes, is set in math (`$\gamma$`). Math
  segments, Cyrillic text and escaped `\$` stay as written. These labels
  used to be dropped silently, as was their plain-text fallback.
- A TeX body that fails to compile is remembered for the process and not
  compiled again on every render (manim caches successful bodies only).

## [1.11.0rc10] - 2026-10-24

### Fixed

- Native `text.free` renders paired inline `$…$` formulas in SVG, PNG and
  TikZ/TeX exports, including mixed prose and math. Text outside math stays
  escaped; template braces, dynamic inserts and the existing modes of
  classic and imported `Text` are preserved. Literal escaped dollars no
  longer shift the math scopes used to preserve Cyrillic glyphs, including
  math with a backslash followed by LF or CRLF. Escaped, blank, repeated
  and unmatched dollar delimiters stay literal under the documented native
  contract; parity with the web canvas on these edges awaits a client fix.

## [1.11.0rc9] - 2026-10-23

Numeric fixture and easing snapshot checks across libm builds. The operation
registry stays `1.6` (space `1.0`).

### Fixed

- Freshness and replay checks of numeric fixtures tolerate libm differences of
  `1e-12` (absolute or relative) while structure, states and integer counters
  are still compared exactly. Canonicalisation and hashes are unchanged.
- The historical easing snapshot is kept: libm-based functions are compared
  within 8 ULP, algebraic functions and boundary values bit for bit. Animation
  formulas are unchanged. The `sin(4)` value in the synthetic GGB generator is
  pinned so it reproduces the stored XML on both macOS and Linux.
- The public API snapshot includes `ValueLabel.baseline_depth_mu` added in rc7;
  the constructor signature provided by the standard `Enum` is no longer treated
  as the library's own signature.

## [1.11.0rc8] - 2026-10-21

The radius of the arcs of an equal-angles mark, and the section of a hidden
solid. The operation registry stays `1.6` (space `1.0`).

### Added

- `arc_size_px` of `mark.equal_angles` goes to the angles of the mark, like
  its `arc_shift_px`: the radius of their arcs (the innermost one); an
  explicit `arc_size_px` of an angle wins. `native.style_keys()` lists it
  in the `transfers` of the mark, so it is no longer reported as
  `style_key_ineffective` (`mark_transfers_only`); the paint fixture
  `arcs_mark_sizes` covers it (`docs/native/kernel.md` §9.3).

### Fixed

- `space.flat_scene` raised `KeyError` when a solid was hidden
  (`appearance.<id>.visible: false`) and its section shown: the frame, the
  plane document and the render of such a drawing failed. The section of a
  solid that is not drawn is now a plane figure — its fill at rank 0 with
  the sheets of planes, no `solid` key, its sides hidden only by the solids
  that are drawn (`docs/native/space.md` §4); the space fixture
  `section_hidden_solid` covers it.

Fixtures changed in the version label only, besides the two new cases.

## [1.11.0rc7] - 2026-10-19

Fixes of the frame and the video, graphs, conics and space drawings. The
operation registry stays `1.6` (space `1.0`).

### Added

- `video.duration` of `native.render` — the seconds the video of a
  timeline of one keyframe holds it (`(0, 600]`, `1` by default); with two
  keyframes or more the length is the timeline's and a `duration` is a
  `ValueError` (`docs/native/timeline.md` §3).
- `animageo.native.space.sheet_layout(export_layout)` (experimental) — the
  layout a space drawing is drawn under: `content.decoration_scale_source`
  `output` unless the layout names its own, `None` stays `None`
  (`docs/native/space.md`).

### Fixed

- A timeline of one keyframe: `render(t)` and the video refused it
  (`ValueError`, two keyframes were required). Now the frame at any `t` is
  the state of that keyframe (`t` clamped to it, no effects) and the video
  is a still of `video.duration` seconds.
- A value label of the video was narrower than the TeX label of the still
  and its degree sign was top-aligned: the cached digits were laid out with
  approximate gaps. Each glyph now stands where TeX puts it — the label
  with every digit `0` is compiled once per pattern and each digit takes
  its ink offset against `0` — and the depth below the baseline is that of
  the TeX label; the video-camera frame equals the vector still around the
  label (≥ 48 dB in the written frame, before 17.6 dB).
- The tip of a vector under `fade` and `write`: the fade of the stem set
  its opacity on the whole family, so the tip took the empty fill of the
  stroke and both effects left it out for good. Effects now set the
  opacity of each member on its own: under `fade` the tip has the opacity
  of the stem, under `write` it is the leaf after the stem and appears once
  the stem is there (`a ≥ 3/4` for a vector without a label), as manim's
  `Create` of an arrow draws its tip (`docs/keyframes.md`).
- `conic.equation` kept the rounding noise of its coefficients:
  `x²/9 + y²/4 = 1` read `B = 1.4e-14` and gave the ellipse the axis
  `[1, -1.3e-16]`. A coefficient within the noise rule of the kernel of the
  largest one (`1e-13` of it, `generator.noiseRule` of `numeric.json`) is
  `0` (`docs/native/ops/conic.equation.md`). The fixtures do not change.
- Labels and points of a space drawing are in pixels of the sheet: the
  plane document of a flat scene takes the extent of the picture for its
  source view, so the default `frame` decorations followed the frame and a
  large sheet of a section plane made the labels up to twice as small.
  `space.render` draws under `space.sheet_layout`; a caller that draws the
  plane document of `space.to_document` itself passes its layout through
  `sheet_layout` too. The space fixtures gain the scene
  `section_cube_far_plane`.
- A smooth graph `y = f(x)` was drawn in pieces: the clip of
  `function_runs` gave an uncut end as `xa + 1·(xb − xa)`, not always
  `xb`, so the run broke at that seam and a dash started anew on each
  piece. An uncut end is now the sample itself, and the last cell ends
  exactly at the end of the cut, so a graph limited by its domain no longer
  loses its last piece past the end. A smooth graph inside the window is
  one run; the curves fixtures do not change.

## [1.11.0rc6] - 2026-10-19

The operation registry is `1.6` (wave G2): graphs `y = f(x)`, conics, the
axes and grid of the view. A document of `1.5` evaluates and draws as
before; one of `1.6` is `newer_registry` for an older library. The
experimental `animageo.native.space` has a registry of its own, `1.0`.

### Added

- `viewDefaults.axes` and `viewDefaults.grid` — coordinate axes (ticks,
  numbers, names) and a grid (`major`, `major_minor`) under the elements in
  SVG, PDF, EPS, PNG, TikZ and the video; an automatic step from the bounds;
  style keys `axes_*`, `grid_*` of `rendering` (`style_keys()["view"]`);
  without them the output is that of 1.5 (`docs/native/view.md`).
- Graphs: type `function` `{expr, refs, domain}`; `function.expr` (an
  expression of `x` — the AST of `number.expression` with `var`, `if`,
  `cmp`, `and`, `or`, `not`, refs to numbers, optional `min`/`max`),
  `function.root`, `function.extremum` (in `[a, b]`, `count` slots `root.k`,
  `extremum.k` by `x`, a double root in two slots), `intersect.function_function`,
  `intersect.function_line` (in the window of the bounds), `point.on_function`
  (a free point by its `x`). Searches are a deterministic grid with
  bisection and golden section (`docs/native/ops/function.*.md`).
- Conics: type `conic` (ellipse `{kind, c, axis, a, b}`, hyperbola, parabola
  `{kind, vertex, axis, p}`); `conic.ellipse_foci_point`,
  `conic.hyperbola_foci_point`, `conic.parabola_focus_directrix`,
  `conic.five_points`, `conic.equation` (an expression of `x`, `y` read as a
  quadratic, `not_quadratic` otherwise), the parts `conic.center`,
  `conic.foci`, `conic.vertices`, `conic.axes` and `intersect.line_conic`;
  reasons `degenerate_conic`, `not_quadratic`, `not_central`
  (`docs/native/ops/conic.*.md`).
- Graphs and conics are drawn by `native.render` (classic `Function`,
  `Conic` through the bridge; a conic label on the curve), have steps and
  descriptions, `style_keys()` and `resolve_paint` entries (a graph: stroke
  and dash, no label; a conic: stroke, dash, fill below the stroke, label).
- Fixtures: `parity/v1/curves` (14 scenes of graphs, 17 of conics, graph
  samples; `fixtures curves [--check]`) and `paint_curves.json`.
- Features `native.has("view_axes_grid")`, `native.has("functions")`,
  `native.has("conics")` (in `native.FEATURES`; the public API snapshot
  gains these three names in the value of `FEATURES`).
- Not yet: «Команды» for graphs and conics (the printer warns), a locus with
  `point.on_function` as its mover, the `x` of `point.on_function` animated
  in the video.

### Added (experimental)

- `animageo.native.space` — space drawings, 3D-1 minimum (experimental: may
  change without deprecation; the plane, its registry and the public API
  snapshot do not change; `docs/native/space.md`):
  - the space registry `1.0` in `native/ops/v1/space`
    (`SPACE_REGISTRY_VERSION`, a version line of its own: a space document
    carries `operationRegistryVersion` `"1.0"`; `INDEX.json` extends the
    plane registry `1.6`; `registry index --check` checks both,
    «registry 1.6 (space 1.0)»):
    `point3.free`, `point3.on_path`, `point3.on_surface`, `point3.midpoint`,
    `segment3.by_points`, `polygon3.by_points`, `plane.by_points`,
    `polyhedron.cube`, `polyhedron.prism`, `polyhedron.pyramid`,
    `polyhedron.tetrahedron`, `section.plane_polyhedron`; types `point3`,
    `segment3`, `polygon3`, `plane`, `polyhedron`, `section`; reasons
    `outside`, `touch`, `flat`, `not_convex`, `not_planar`,
    `space_unsupported` (and `skew`, `coplanar`, `same_plane` for later
    operations); outputs repeated by a formula (`count`);
  - the space document (`"space": "space"`, `viewDefaults.camera`,
    `viewDefaults.ground`, `point3` and surface parameter inputs):
    `space.load`, `space.validate`, `space.evaluate` (states and reasons by
    element ID, as `native.evaluate`), `space.SpaceBuilder`;
  - the flat scene `animageo-flat-scene/1` (`space.flat_scene(doc,
    camera)`): pieces and fills by element ID with their layers;
  - `native.render` of a space document draws it through the plane renderer
    (`space.render`, `space.to_document`); the style section `space`
    (hidden, face, section, plane looks) with the defaults of the spec;
  - fixtures `animageo-space-parity/v1` in `parity/v1/space`
    (`python -m animageo.native fixtures space [--check]`) and the flicker
    metric `space.flicker`;
  - `native.has("space")` — an experimental feature, in
    `native.EXPERIMENTAL_FEATURES` outside `FEATURES` and the snapshot.

### Changed

- An operation with no defined output (a search that found nothing) has no
  checks.

## [1.11.0rc5] - 2026-10-19

### Fixed

- The ticks and arcs an equality mark (`mark.equal_segments`,
  `mark.equal_angles`) puts on its targets follow the mark in the frame
  `render(t)` and in the video: they are drawn while the mark is in the
  frame, as any element is — from the start of the entrance that shows it
  to the end of the exit that takes it — and inside the window of its
  effect as the effect draws the mark (`fade` — their opacity, `create` —
  their stroke up to the progress); the angle's own arc stays. A mark hidden in the document puts
  its ticks from the frame that shows it. In 1.11.0rc4 the frame and the
  video kept the ticks of the document's visibility at every `t` (the video
  did so in 1.11.0rc3 too); the static drawing is unchanged
  (`docs/native/timeline.md` §3).

## [1.11.0rc4] - 2026-10-19

A still frame at `t` is the frame of the video at `t`, and the two
renderers — the library and a canvas reading `resolve_paint` — set one
label text and one rule for line caps. The operation registry stays `1.5`.
New `native.has` flags: `label.halo`, `label.parts`, `timeline.effects`,
`render.t.effects`. The public API snapshot gains `native.timeline_effects`
and the four flags.

### Added

- `AnimaGeoScene.seek_keyframes(keyframes, t, *, video_labels=False)` — the
  scene put in the state of the frame `play_keyframes` draws at `t`, without
  playing; returns the effects of the frame `{name: (phase, kind,
  progress)}`. `video_labels` sets value labels with the cached digits of
  the video.
- `native.timeline_effects(doc, timeline, t)` — `{id: {phase, effect,
  progress, present}}`: the enter and exit effects the video plays in the
  interval holding `t` (a change of visibility at keyframe `k+1` plays in
  `[t_k + at, t_k + at + duration]`), without manim
  (`docs/native/timeline.md` §3).
- The halo of a label: `label_halo_px` (a stroke of the glyphs drawn under
  them, style px; `0` — none), `label_halo_color` (default the background),
  `label_halo_opacity`, with `rendering.label_halo_*` as the fallback; the
  built-in style draws none. Drawn in SVG, PDF, EPS, PNG and the video
  (`write` and `create` reveal it with its glyph), not in TikZ; the keys are
  in `style_keys()` for every type with a label and for a text.
- `resolve_paint`: `label.halo` `{widthPx, color, opacity}` (also of a
  text) and `label.parts` — the runs of the label text `[{text, italic,
  script}]` (Latin letters and lowercase Greek italic, digits, signs and
  values upright, `script` `sub`/`sup`), for a canvas to set the label as
  the library does.
- `resolve_paint` at `t`: an element in an enter or exit effect is drawn
  as the video draws it (an entrance begun, an exit not done), and its
  entry gains `effect` `{phase, effect, progress}`; the report of
  `render(t)` gains `effects`.
- Paint fixtures: names with indices, halos, a right-angle mark drawn as
  arcs, the enter and exit effects of a timeline with a style track and a
  discrete one (52 scenes). The test of the renderer against
  `resolve_paint` covers the scenes with a timeline (as the frame
  `render(t)` draws) and compares what is drawn: the layers of the fill and
  the label, point size and shape, the hatch, the tick lines and the
  corners of the wave, the radii of the arcs of an angle, the right-angle
  square, the font size.

### Changed

- `native.render(t=…, timeline=…)` is the frame of the video at `t`: the
  document loaded as the video loads it, then the timeline played up to `t`
  without playing (`AnimaGeoScene.seek_keyframes`), the still and the video
  drawing a frame with one function. Elements inside their enter and exit
  effects, emphasis events, labels placed at keyframes and the camera are
  drawn at `t`; an element entering before its keyframe is in the frame.
  The PNG with `video` draws value labels with the cached digits of the
  video and matches the frame the video writes to the pixel (at least
  60 dB); before, the still dropped the effects and the events (27–48 dB
  inside their windows). The frame builds the mobject of each element it
  draws once and none of the others, and places labels only at the
  keyframes it reads.
- Explicit `inputs` are on top of the timeline in the video too (as in the
  still): the timeline no longer moves an element whose value is given.
- A label name is TeX in math mode, as GeoGebra shows it: `_x` indexes one
  character (a Cyrillic one too: `S_бок` is S with the index б), `_{…}` a
  group, `^` likewise; an `_` or `^` with nothing to take, a brace without
  its pair and the signs `% # & $ ~` are the characters themselves, so a
  name of letters, digits and ASCII signs compiles (a backslash starts a
  TeX command), and the still, the video and `resolve_paint` set the same
  text.
- Line caps: `stroke_linecap` (default `rendering.line_cap`) ends a
  segment, a line, a ray, a vector, an arc and a sector without its sides;
  every other stroke and the ticks of a segment end butt — in SVG, PDF, EPS,
  PNG, TikZ, the video and `resolve_paint` alike. The default stays `butt`.

### Fixed

- The video: a stroke without a cap or join of its own took those of the
  stroke drawn before it (ticks after a round-capped segment, a polyline
  after a round right-angle join); now butt and mitre, as the SVG.
- TikZ capped every stroke — a polyline, the arcs of an angle, the ticks —
  with the cap of the style.
- The video: the overlay of `flash` and `circumscribe` stayed on screen at
  its last opacity until the end of the interval after its window closed;
  it now follows a moving target, and overlays stack by the order of their
  events.
- A right-angle mark with `right_angle_marker: false` (drawn as the arcs
  of an angle) no longer reports its `tick_count` and `arc_shift_px` as
  ineffective overrides.

## [1.11.0rc3] - 2026-10-19

The contract of the paint between the native renderer and a second one
(the canvas of the web app): which style keys each element type reads, the
paint the renderer draws, computed without manim, and fixtures to compare
with. Two fixes make the video and the background fill of an angle agree
with the still frame and with the canvas. The operation registry stays
`1.5`. New `native.has` flags: `style_keys`, `resolve_paint`. The public
API snapshot gains `native.style_keys`, `native.resolve_paint`, the two
flags and the keyword `strip_zeros` of `ValueLabel`.

### Added

- `native.style_keys()` — the keys of `appearance.overrides` each element
  type reads, with their unit (`color`, `px`, `opacity`, `ratio`, `deg`,
  `count`, `enum`, `bool`, `number`, `string`), the allowed values and the
  default under the built-in style; a mark by its operation
  (`mark.right_angle`, `mark.equal_segments`, `mark.equal_angles`), and the
  keys an equality mark passes to its targets (`docs/native/kernel.md`
  §9.3).
- `appearance_plan` (and the report of `native.render`) warns
  `{code: "style_key_ineffective", elementId, key, type, reason}` about an
  override the element accepts but does not read: `not_read` (the dash of a
  polygon or a sector, `z_index_fill` of a polygon, the cap of a circle, the
  ticks of an angle, …), `not_drawn` (a number, an expression, a template),
  `mark_transfers_only`. The override is still applied; the keys of a role
  are not reported.
- The sizes of the ticks of `mark.equal_segments` (`tick_length_px`,
  `tick_width_px`, `tick_shift_px`, `tick_style`, `tick_radius_px`) and
  `arc_shift_px` of `mark.equal_angles` in `appearance.overrides` go to the
  targets of the mark, as its count does: an explicit key of a target wins,
  of several marks on one target the first in ID order wins.
- `native.resolve_paint(doc, style_config=None, t=None, *, timeline=None,
  inputs=None, export_layout=None)` — the paint `native.render` draws each
  element with, without manim: stroke (colour, opacity, width, cap, the
  dash and the pattern fitted to the path), fill (as drawn, hatching),
  point, arrow, ticks (with their lines in world units), the angle marker
  (base and automatic radius, arcs, the right-angle square), label (colour,
  size, anchor, text) and the format of values, layers, in style pixels;
  at `t` of a timeline with its style tracks (§9.8).
- Fixtures `animageo-paint-parity/v1` in `animageo/native/parity/v1/paint`
  (44 scenes in 10 files: ticks and the wave, the automatic radius, point
  shapes and arrows, caps and dashes, label anchors by type, the format of
  values, layers, `text.free`, the base without a style and under the
  built-in one, roles, hatching, a style track), written and checked by
  `python -m animageo.native fixtures paint [-o DIR] [--check]`. A test
  renders each scene without a timeline (40 of 44) and compares the stroke,
  fill, label and marker fields of the render context of each element with
  its entry.
- The style contract for code generation in `animageo/native/style`:
  `builtin.json` (the built-in style byte for byte) and `keys.v1.json`
  (`style_keys()`), written and checked by `python -m animageo.native style
  export [-o DIR] [--check]`.

### Fixed

- An `appearance` entry of a mark that is not an object no longer breaks
  `render`, `resolve_paint` and `loadDocument` (the keys a mark passes to
  its targets are read from object entries only).
- A value label of the video (`ValueLabel`, the dynamic value of the
  `value` and `name_value` labels) prints the text of the still frame: the
  digits of `labels._format_number` with the precision, stripped trailing
  zeros (`label_value_strip_zeros`), no thousands separator and no `-0`, so
  a frame of the video reads 60° where the still frame does. `ValueLabel`
  gains `strip_zeros` (`False` by default for direct callers), `number_text`
  and `tex`.
- An angle filled with the background colour has no fill: the built-in
  style fills an angle with the background at opacity 1, so a default angle
  inside a filled figure drew an opaque white sector (a white square for a
  right angle) over the fill. As on the web canvas, a fill of the
  background colour is no fill, in SVG, PNG, PDF, EPS and TikZ; the layer
  stays, transparent. The JSXGraph exporter still draws that fill.

## [1.11.0rc2] - 2026-10-13

1.11.0rc1 together with the three patch releases of the stable line made
after the two lines parted at 1.7.13: 1.7.14, 1.7.15 and 1.7.16 (their
entries stand below, after 1.8.0a1). `main` is merged into the 1.11 line;
the one change besides it is the fix of the indexed `Intersect` with a
sector below. The native kernel is that of 1.11.0rc1:
`animageo/native` differs in the version label of the generated fixtures
only, the operation registry stays `1.5`, and the public API snapshot
(`tests/snapshots/public_api.json`) is the same.

### Added

- `label_hint_px` (1.7.14) — a soft placement hint for a label: the desired
  offset of the label centre from its element (the point, a segment's
  midpoint, an angle's vertex), in `label_offset_px` pixels, y up.
  Auto-placement keeps the hinted side and still moves the label off lines
  and other labels; nothing is frozen. An angle label stays inside its
  angle while it fits there, and the label of a point on a closed figure
  stays outside it while there is room outside; both outrank the hint.
  Layouts without a hint are unchanged. The solver reads the hint from a
  `label_placement.LayoutInput` as from a scene, the label measured by the
  input's own `measure_label`. A native document does not carry the hint:
  the keys of `appearance.overrides` are those of 1.11.0rc1.

### Fixed

- GeoGebra caption modes resolve `dynamicCaption` text-object references,
  including hidden sources, forward references and updates during
  animation. Explicit label text, overlay rules and disabled import keep
  their priority (1.7.15).
- Imported GeoGebra LaTeX formulas without delimiters get mathematical
  mode; existing math delimiters, mixed text and formulas, plain text and
  Python-created `Text` objects keep their handling (1.7.15). `Text` takes
  the keyword `latex_math_mode` (`False` by default).
- Imported circle/conic intersections use the saved point coordinates to
  identify the chosen solution, explicit intersection indices included;
  circle/segment/ray intersections retain their solution slots after both
  solutions occur, also in a single-frame keyframe seek (1.7.16).
- Every declared command output exists even while undefined, keeping its
  GGB visibility and styling; a rebuild clears a missing solution and
  updates its dependents (1.7.16). 1.11.0rc1 made the outputs a result
  does not reach undefined as well; the two changes are one loop over the
  output slots now.
- `Intersect(sector, line, n)` and `Intersect(line, sector, n)` number the
  points of the arc only, as GeoGebra does and as 1.7 did. Since 1.8.1 the
  indexed form counted the points on the radii too, so a line drawn through
  a point of a radius got that point as its number one, and a drawing
  imported from GeoGebra lost the polygons built on such points. The list
  of `Intersect(line, sector)` keeps the points on the radii
  (`tests/test_classic_fixes_l2.py::TestLineAndSector`).

## [1.11.0rc1] - 2026-10-05

The native kernel stage L6, putting things in order, as the release
candidate of 1.11.0: the classic fixes left by the kernel spec §15, a lazy
`import animageo`, the public API as a snapshot, a deprecation policy, the
operation registry `1.5` frozen as the 1.0 contract, LaTeX of labels
without shell escape, the documentation of the native kernel and a runner
of a corpus of real drawings against the previous release. Versions: L6 is
`1.11.0rc1` (planned as `1.12.0rc1`), L4 (coordinates, functions, conics)
moves to `1.12`; `1.10.0` without a suffix is not released — its
acceptance goes into `1.11.0rc1` → `1.11.0`. The intended changes of the
classic behaviour since 1.8 are summed up below in «1.8 → 1.11: native».

### Added

- The public API is a snapshot: `tests/snapshots/public_api.json` holds
  the names and signatures of `animageo.native.__all__` (67), of
  `REGISTRY_VERSION`, `as_document`, `bound_producer` (outside `__all__`,
  imported by the web) and of the 96 own top-level names of the classic
  API; `tests/test_public_api.py` compares, `--write` rewrites it. A change
  goes only with a line here.
- Deprecation policy: `animageo/_deprecation.py`
  (`@deprecated(since, remove_in="2.0", alternative)`, `register`, `warn`
  → `DeprecationWarning`, `__deprecated__` as PEP 702); nothing is removed
  before 2.0; the list is `docs/native/deprecations.md` (a test keeps it
  equal to `DEPRECATIONS`).
- The registry `1.5` is the 1.0 contract:
  `tests/native/test_registry_frozen_1_0.py` with the snapshot
  `registry_frozen_1_0.json` (85 ops and every catalog entry). An op is
  never removed and keeps its signature; any other change of a record needs
  a new registry version and `since` set to it; `beta` → `stable` stays
  free (`docs/native/kernel.md` §4).
- Documentation: `docs/native.md` (overview, quick start, stability,
  safety) and `docs/native/api.md` (every public name with its signature;
  `TestApiDoc` checks it against the snapshot), a «Native kernel» section
  of the mkdocs navigation, README, `llms.txt` and section 12 of
  `AI_USAGE_PROMPT.md`.
- `scripts/classic_corpus.py`: `record` / `verify` / `compare --base OLD`
  of a corpus outside the repository (argument or `ANIMAGEO_CORPUS`):
  `.ggb` (loadGGB → SVG), a DSL block next to its `.ggb`, a DSL file, an
  animation of the web (`--web` or `ANIMAGEO_WEB`; the last frame, `--video
  N` short videos); every render in its own process; SVG compared byte for
  byte, then with numbers rounded and ids renumbered, PNG by pixels, video
  by frames; a Markdown/JSON report with timings.
  `docs/native/classic-diffs.json` lists the intended differences (scene →
  item → CHANGELOG line) and the numbers of the runs.
- Speed: `tests/native/test_native_l6_speed.py` (`slow`) — `evaluate` of
  300 operations within 50 ms (p95; the L0 chain of 302 ops and a mix of
  every op of the registry, 488 ops).
- The packaging tests cover every data file of the package (each matched
  by a `package-data` pattern, each pattern matching a file; the data read
  through `importlib.resources`; the wheel without `tests/` and `docs/`).
- `python -m animageo.parsers.dsl._regen_stubs --write | --check`:
  `namespace.pyi` and `animageo/dsl.pyi` are generated from the factories
  (`COMMAND_REGISTRY`) and checked in CI.

### Changed

- `import animageo` is lazy (PEP 562): it binds `__version__` and the
  submodules and loads neither manim nor the classic modules; the classic
  API loads on the first access to one of its names, and `from animageo
  import *` gives the same 683 names as 1.10.0a3
  (`tests/snapshots/star_import.json`, manim 0.21.0). `import
  animageo.native` stays without manim; without manim the classic names
  are absent as before. The command-line sniffing of 1.10
  (`_running_package_main`) is gone.
- `animageo/dsl.pyi` re-exports all 99 factories (`Direction`,
  `UnitVector`, `Slope`, `FunctionValue`, … were missing); `FunctionValue`
  has a typed stub; `CpxTo` is gone from both stubs.
- The warning of keyframes JSON v1 goes through `_deprecation` and adds
  "Deprecated since 1.6.0; removed in 2.0." to its old text.
- `Construction.element()` / `var()` stop at the first match instead of
  filtering the whole list (same result): `from_ggb` of 3000 objects
  4.55 s → 3.93 s.
- `convert/dsl_map.json`: `mapVersion` 3, the row `cpx_to_a` is gone.
- CI: the fuzz tests run as their own step (`-m fuzz`, 10³ random cases
  per run, the run number as the seed base; `ANIMAGEO_FUZZ_CASES`,
  `ANIMAGEO_FUZZ_SEED`), the main step `-m "not fuzz"`; the DSL stubs are
  checked.
- Fixtures of the parity scenes, steps, conditions, commands and timeline
  changed in the version label only.

### Removed

- `animageo.parsers.ggb_generator`: a `.ggb` writer of an old API that was
  never imported and wrote into `/temp` (kernel spec §15); there is no
  `.ggb` writer in 1.x.
- The DSL factories `CpxTo` and `Signature`: the factories were found by
  scanning the globals of `lib_commands`, so the helper `cpx_to_a`
  (imported from `lib_elements`) became the command `CpxTo` of one angle,
  and `signature_alias` the factory `Signature`, which could never
  dispatch. Factories and `_can_dispatch` now read `COMMAND_REGISTRY`,
  which takes only functions defined in `lib_commands`: 476 commands, 99
  factories; `CpxTo(…)` and `Signature(…)` in a DSL scene raise
  `NameError`. The helper `cpx_to_a` itself stays.

### Fixed

- `Equality` of a polygon (`equality_Pm`, `equality_PP`) reads the value
  of the area `Measure`; it read `.x`, so the command was always
  undefined.
- The value of a vector in a dynamic text (`format_object_value`) is its
  direction; it read `.coords` and raised.
- 1.10.0a3 skipped its classic API when `sys.argv` held an argument ending
  in `.ggb`, so a script run as `python script.py drawing.ggb` could not
  `from animageo import AnimaGeoScene`; the lazy import has no such rule.

### Security

- LaTeX of labels compiles with `-no-shell-escape`
  (`animageo/_tex_security.py`, installed by `animageo.ui` into manim's
  TeX compilation command, so every classic render path, `native.render`
  and a caller's own `make_tex_compilation_command` get it): a `\write18`
  in a label runs nothing (tested with real LaTeX). Restricting what TeX
  may read (`openin_any=p`) stays with the caller's environment.
- The lint of kernel spec §7 covers all of `animageo/native/**`: aliases of
  `importlib`/`os`/`builtins`, `import_module`, `os.exec*`/`spawn*`/
  `fork*`, `multiprocessing`, `pty`, `runpy`, `code`, `socket`, `shelve`,
  `__builtins__[…]`, aliases of `eval`/`exec`.

### 1.8 → 1.11: native

Every intended change of the classic API (`AnimaGeoScene`, the DSL,
`loadGGB`) made by the native kernel stages, with its test. Nothing else
of the classic output changed: on the owner's corpus of real drawings (147
`.ggb`, 24 DSL blocks, 40 animations of the web) 1.10.0a3 and 1.11.0rc1
give the same SVG, the same last frames and the same videos byte for
byte; one 3D drawing fails on both (`docs/native/classic-diffs.json`).

| Version | Change | Test |
|---|---|---|
| 1.8.0a2 | An intersection with fewer points than outputs leaves the missing outputs undefined (they kept the previous build) | `tests/test_classic_fixes_l1.py::TestTailOutputs` |
| 1.8.0a2 | A circle of zero or negative radius is undefined without an error; `Circle` no longer asserts | `tests/test_classic_fixes_l1.py::TestCircles` |
| 1.8.0a2 | `Line(A, B)` of points equal up to rounding is undefined (was a random direction) | `tests/test_classic_fixes_l1.py::TestLinePP` |
| 1.8.0a2 | Default positions of points on paths are reproducible; `Construction(seed=…)` | `tests/test_classic_fixes_l1.py::TestSeededRandomness` |
| 1.8.0a2 | `python -m animageo` starts without the manim API whatever its arguments | `tests/native/test_native_import.py` |
| 1.8.1a1 | `Circle(A, B, C)` of collinear or coincident points is undefined without an error | `tests/test_classic_fixes_l2.py::TestCirclePPP` |
| 1.8.1a1 | `AngularBisector(A, B, C)` with `A` or `C` at the vertex is undefined (was NaN) | `tests/test_classic_fixes_l2.py::TestAngularBisectorPPP` |
| 1.8.1 | `Tangent(A, c)` from a point inside the circle is undefined (was the polar) | `tests/test_classic_fixes_l2.py::TestTangentFromInside` |
| 1.8.1 | `Vector(v, k)` runs from the start of `v` | `tests/test_classic_fixes_l2.py::TestVectorScaled` |
| 1.8.1 | `Rotate(v, α, O)` of a vector turns both ends about `O` | `tests/test_classic_fixes_l2.py::TestRotateVector` |
| 1.8.1 | `CircleSector.contains` works (returned `None`), so `Intersect` filters with a sector work | `tests/test_classic_fixes_l2.py::TestSectorContains` |
| 1.8.1 | `AngleBisector(l1, l2)` of parallel lines is undefined without an error | `tests/test_classic_fixes_l2.py::TestBisectorsOfParallelLines` |
| 1.8.1 | `Intersect(line, sector)` also finds the points on the radii (the list; the indexed form numbers the arc only, see 1.11.0rc2) | `tests/test_classic_fixes_l2.py::TestLineAndSector` |
| 1.8.1 | Signature aliases: `Slope(s)` of a segment, `Tangent(l, c)`, `Mirror(A, x² + y² = 4)` … build (were errors) | `tests/test_classic_fixes_l2.py::TestSignatureAliases` |
| 1.8.1 | A locus gets the stroke of the other curves (style defaults `locuscurve`) | `tests/test_classic_fixes_l2.py::TestLocusDefaults` |
| 1.10.0a1 | The `.ggb` parser admits one assignment of an expression: no dunders, private attributes, lambdas, comprehensions, definitions, imports | `tests/test_ggb_parser_exec.py::TestGgbCodeGuard` |
| 1.10.0a2 | `polygon_ppi` of more than 10 000 vertices is undefined | `tests/native/test_native_l5_fuzz.py::test_a_regular_polygon_of_too_many_vertices` |
| 1.11.0rc1 | `Equality` of a polygon compares its area (was always undefined) | `tests/test_classic_fixes_l6.py::TestEqualityOfPolygons` |
| 1.11.0rc1 | The value of a vector in a dynamic text is its direction (raised) | `tests/test_classic_fixes_l6.py::TestVectorValueInText` |
| 1.11.0rc1 | The DSL factories `CpxTo` and `Signature` are gone (`NameError`) | `tests/test_classic_fixes_l6.py::TestHelpersAreNoCommands` |
| 1.11.0rc1 | `animageo.parsers.ggb_generator` is gone | `tests/test_removed_modules.py` |
| 1.11.0rc1 | `import animageo` loads no manim; `from animageo import *` gives the same names | `tests/test_lazy_import.py` |
| 1.11.0rc1 | A `.ggb` in `sys.argv` no longer hides the classic API | `tests/test_lazy_import.py::TestClassicApiOnFirstUse` |
| 1.11.0rc1 | LaTeX of labels without shell escape | `tests/test_tex_no_shell_escape.py` |
| 1.11.0rc1 | The warning of keyframes JSON v1 names its removal in 2.0 | `tests/test_deprecation.py` |
| 1.11.0rc1 | `Construction.element()` / `var()` faster, same result | `tests/native/test_native_l6_speed.py`, the construction tests |

New style keys of 1.8.1 (`fill_pattern` and `hatch_*`, `sector_sides`)
change nothing by default.

## [1.10.0a3] - 2026-10-05

The native kernel stage L5, stage 3 continued (without L4): three findings
of the corpus run of the web closed in the import only — a fixed LaTeX
text, the interface name `AngleBisector` and the expressions of numbers
GeoGebra writes — and a false `editable` of a point by object
coordinates removed (`docs/native/import.md`). The classic `loadGGB` and
its parser are unchanged.

### Added

- `from_ggb` reads the expression of a number of a `.ggb` itself
  (`convert/ggb_expr.py`: a tokenizer and a recursive descent into AST v1,
  nothing is evaluated) where the classic parser does not translate it:
  `sqrt(a)`, `sin(a)`, `2a`, `a²`, `abs(r - 7)`, `log(b, x)`, `cot`, `sec`,
  `csc`, `Min`, `Max`, `π`, `ℯ`, `°`, with the precedence of GeoGebra. A
  number with references is `number.expression` (its value is checked
  against the saved one, a wrong one is `differs`); without references
  (`2π`) it is the free number of its saved value; a constant angle
  (`2π/3`) is the free angle. What is read but stays outside says why
  (`formula_unsupported` instead of `parse_error`): `floor(a)`, a command,
  `x(A)`, a segment or a function in the expression, an angle computed from
  objects (`2α`), a tree past the limits of AST v1.
  `native.has("convert.ggb_expressions")`.
- `ggb.COMMAND_SYNONYMS`: `AngleBisector` — the name of the GeoGebra
  interface a hand-made file may carry — is `AngularBisector` for the
  import (the same op, command and signature; before, `no_registry_op`).
  `native.has("convert.command_synonyms")`.
- Tests: 3 deliberate `.ggb` files of `tests/native/ggb_synth.py` with
  their expectations — `latex_texts`, `command_synonym`,
  `number_expressions` (24 files, 2 refused, 141 objects, 80% editable);
  the reader of expressions by its own tests (grammar, precedence, limits,
  the round trip through `expr.printer`).

### Changed

- The import report: `depends_on` names the objects a definition refers to
  outside its string literals, so a fixed text (`"$S = \frac{1}{2} a h_a$"`
  of a file with a segment `a`) has no `depends_on` and a template without
  references; `"S = " + a` keeps `["a"]`; `t_{AB}` is one name, a
  superscript power is no part of a name. `import_report.v1` is unchanged.
  `native.has("import_report.text_literals")`.
- The expectation of `spreadsheet.ggb`: `B1 = 2 A1` is editable (was
  `unsupported`, `parse_error`); `P = (A1, B1)` is `picture`,
  `unsupported_signature` (was the closure of `B1`).
- Fixtures of the parity scenes, steps, conditions, commands and timeline
  changed in the version label only.

### Fixed

- `from_ggb`: a point by coordinates that are objects of the file
  (`P = (a, b)`) was a free point at its saved place — moving `a` did not
  move it, a false `editable`. It is `picture`, `unsupported_signature`
  until L4 brings the ops of points by coordinates; a point of literal
  coordinates and a DSL `Point(a, b)` stay free points.
- `from_ggb`: `abs` of a computed value (`abs(r - 7)`, no classic
  signature in 1.10.0a2) is `number.expression`.

## [1.10.0a2] - 2026-10-05

The native kernel stage L5, stage 3 (without L4: coordinates, functions and
conics stay unmapped): hatching and the TikZ frame, three requests of the
web to the import, the arithmetic of numbers, and the import under test —
fuzzing, three cases per table row, deliberate files with recorded
expectations, a style witness against the classic drawing and speed
budgets (`docs/native/import.md`).

### Added

- `appearance.overrides` of one element take `fill_pattern` and the
  `hatch_*` keys: the pattern is drawn on that element only, in SVG, PNG,
  PDF, EPS and TikZ (before, `unknown_style_key`).
  `native.has("appearance.hatch")`.
- `native.delete` (and every edit that removes elements) drops the removed
  operations from `steps` — an empty step goes — and the removed elements
  from `bindings.legacyNames`; the effects name the changed steps.
  `native.has("delete.cleanup")`.
- `native.from_ggb(…, empty_document=True)`: a file whose objects all stay
  out of the document (pictures only, or nothing) gives a valid document
  without operations, with the view of the file, instead of `None`. The
  default is unchanged. `native.has("from_ggb.empty_document")`.
- `ggb_value` of a text in the import report: `anchor` of every text that
  has a place (its start point, the saved position of the point it is
  attached to — `anchor_ref` —, the pixel of a text fixed on the screen in
  drawing coordinates — `screen: true`); for a `+` of literals and objects
  the template of `text.free` with `refs` (`{ggb_name, as: point | number |
  angle | length | area}`), `decimals` and `shown` (the text as the file
  shows it, equal to the classic `resolve_text_string`).
  `native.has("import_report.text_template")`.
- `convert/dsl_map.json` version 2: formula rows. The arithmetic of numbers
  and measures — 24 classic keys (`+ - * / ^`, the opposite, `Abs`, `Sqrt`,
  `Sin`, `Cos`, `Tan`, `Ctan`, a copy) — is `number.expression` with the
  numbers of the document as `refs`; `from_ggb` puts the formula of a
  nested arithmetic expression into the formula that uses it. 477 keys:
  166 rows to 48 ops; 46 arithmetic keys of points, vectors, angles or
  segments stay `formula_unsupported`; `opsWithoutClassic` 37.
  `native.has("convert.formula")`.
- CLI: `convert corpus record|verify <dir> [--expected <dir>]` (expectations
  `animageo.import_expectation` v1: outcome, summary, dropped kinds, warning
  codes and the category and reason of every object) and `convert map
  --coverage <dir> [--json]`.
- Tests: fuzzing of `from_ggb` (marker `fuzz`: broken and lying archives,
  zip bombs, DTD in any encoding, non-finite numbers, odd labels, cycles,
  seeded random series); three cases for every op, free and formula row
  (general, another configuration, degenerate — 14 rows without a reachable
  degenerate configuration name the reason, 35 degenerate configurations
  where the classic and the kernel disagree are pinned as `differs`);
  21 deliberate `.ggb` files from the generator `tests/native/ggb_synth.py`
  with their expectations (2 refused, 114 objects, 78% editable); a style
  witness (`slow`, needs manim): 10 files drawn by the classic `loadGGB`
  and by `native.render` with `ggb_style` as overrides have the same
  strokes and fills; speed (`slow`): `from_ggb` of 3000 objects 4.0–5.4 s
  (budget 30 s), `from_construction` of 300 operations 0.1 s (budget 1 s).

### Changed

- `native.render(fmt="tikz" | "tex")` of a document scene clips and bounds
  the picture by the export canvas of SVG (`int(ptWidth) × int(ptHeight)`)
  instead of the 16:9 camera frame, so a compiled TeX page is the PDF page;
  `TikZOptions.frame` chooses. The classic `exportTikZ` is unchanged.
  `native.has("render.tikz_frame")`.
- The import report: an argument that is an expression with no object of
  its own (`Circle(A, r/2)`, `Circle(A, Distance(A, B))`) is
  `formula_unsupported` with the expression in `detail` (before, a
  translated part gave `depends_on_unsupported` without a cause); a second
  `<element>` or expression of a name is the warning `duplicate_definition`
  (the first one stands); `ggb_style` of a shape without fill keeps
  `fill_opacity` 0, as the classic; a number the classic computes as `nan`
  or infinite (a division by zero) is an undefined expected value, so it
  matches an undefined value of the kernel.
- Fixtures of the parity scenes, steps, conditions, commands and timeline
  changed in the version label only.

### Fixed

- `from_ggb` (found by fuzzing): any damage of the archive is
  `import_not_ggb`; a `DOCTYPE` in any encoding and an undecodable encoding
  are `ggb_invalid`; a label over 200 characters refuses the file and the
  long strings of the report are cut to the schema; an output without its
  `<element>` is `parse_error`; a free input whose value fails the check is
  `differs`; a non-finite literal or view is ignored; the categories settle
  so that the closure is exactly the dependents of unsupported objects and
  an editable object never refers to an element outside the document; a
  regular polygon takes 3…100 vertices in the translator.

### Deviations

- Classic: `polygon_ppi` (a regular polygon by two points and a count)
  refuses more than 10 000 vertices — it built them in memory, a `.ggb`
  could ask for millions. The only change of classic behaviour in this
  release.

## [1.10.0a1] - 2026-10-05

The native kernel stage L5, stages 0–1: a `.ggb` file and the classic graph
become an `animageo-construction/v1` document by one table of commands,
with a report of what translated and why the rest did not
(`docs/native/import.md`; the spikes C0–C4 — `docs/native/l5-notes.md`).

### Added

- `native.from_ggb(path | bytes, *, id_namespace, mode="partial")` and
  `native.from_construction(constr, *, id_namespace, mode="strict",
  key_of=None, origin_of=None)` → `(document | None, report)`;
  `native.ConvertError` (strict mode, `.items`), `native.ImportRefused`
  (`.code`). `native.has("from_ggb")`, `has("from_construction")`,
  `has("import_report.v1")`.
- `convert/dsl_map.json`: a row per classic dispatch key (477) — 140 op rows
  to 47 registry ops, 2 free rows (`Point(x, y)`, `AngleSize(a)`), 335
  unmapped with a reason (224 `no_registry_op`, 70 `formula_unsupported`,
  41 `unsupported_signature`); `opsWithoutClassic` lists 38 registry ops no
  classic key builds. `map_problems()` checks both directions and the GGB
  commands of the web seed.
- IDs `uuid5(namespace, key)`: `ggb:<label>`, `dsl:<name>`,
  `anon:<key>(<input keys>)#<n>` for phantoms (an inserted line changes no
  ID); names in `bindings.legacyNames`. Multi-output commands choose the
  slot of each output by value (one probe evaluation); a point on a path
  gets its parameter by `native.project`.
- `value_check` against the GGB XML or the classic values, `tol.import =
  1e-6·S`: 17 real files, the largest delta 3.6·10⁻¹⁶·S. Undefined in both
  passes; GGB angle styles accept the counter-clockwise or the shown size.
- `schema/import_report.v1.schema.json` (master copy of the web's draft
  with additions): every XML element in exactly one entry — `editable`,
  `differs`, `picture`, `unsupported`, `closure` — with `reason`, Russian
  `detail`, `ggb_value` / `native_value` / `delta`, `label`, `ggb_style`
  (appearance overrides the classic `loadGGB` would give), `hidden`,
  `layer`; `dropped` (scripts, animation, conditional visibility, dynamic
  colours, layers, 3D, CAS, images) and `warnings`.
  `convert.report_problems` checks the rules the schema cannot.
- `seq` of the operations follows the construction protocol; `steps` come
  from the breakpoints of the XML.
- CLI: `python -m animageo.native from-ggb <file.ggb> [-o] [--report]
  [--namespace] [--mode]` and `convert map [--check]`.
- Tests: the table row by row on a general case (138 of 139 op rows
  editable; a locus is `differs` / `value_unchecked` by design), degenerate
  and by-value cases, keys, synthetic `.ggb` files for every reason and
  limit, the real files, witnesses of the spikes C0–C4, an AST lint that
  keeps `exec`, `eval`, `subprocess` out of `animageo.native`.

### Security

- A `.ggb` is untrusted: `from_ggb` refuses files over 20 MB, 50 entries,
  50 MB unpacked (by the headers and by a bounded read, so a zip bomb with
  lying sizes too), XML over 10 MB or 64 levels deep, a `DOCTYPE` or
  `ENTITY`, more than 3000 objects; the archive is read in memory; GGB
  scripts are counted, never run.
- The classic `.ggb` parser (`ggb_parser`) turned GGB expressions into
  Python for `dsl.run`, and a crafted expression could reach
  `object.__subclasses__()`. It now admits one assignment of an expression
  only: no `__dunder__` name, no private attribute, no lambda,
  comprehension, definition or import.

### Changed

- Fixtures of the parity scenes, steps, conditions, commands and timeline
  changed in the version label only.

## [1.9.0a5] - 2026-10-05

The fifth part of the native kernel stage L3: the frame of `render(t)` is the
frame of the video, styles and the camera of a timeline reach it, and the
remainder of «Команды» (edit mode speed, «Дано» with a title, determinism).

### Added

- `native.render(fmt="png", video={fps?, quality})`: the frame through the
  manim camera of the video (its pixel size) instead of cairosvg of the SVG;
  with `t` and `timeline` an MP4 frame matches it at 45.7 dB – ∞ on the 20
  frames of `tests/native/frames` (the rest is H.264). The report gains
  `video {quality, width, height}`. `native.has("render.frame")`.
- `native.render(t=…, timeline=…)` applies `styles` and `@camera` of the
  timeline as the playback leaves them (held after their keyframe, the
  classic interpolators inside the interval); `rendering.timeline_extras`.
  The camera shows in the video-camera PNG; vector exports keep the export
  frame of the style, as the classic `exportSVG` does.
- «Команды»: `# Дано: <title>` — a `given` step with a title; the printer
  writes a titled `given` step that way, so it reads back as `given`.
- Tests: a polygon point shifted by |d| ≥ 2π per interval (an 8-gon) plays
  in the bridge as the kernel samples it; determinism of «Команды» (plan L3
  §7) on 40 parity scenes — key order of the document, `load → dump → load`,
  runs and edit mode against a reordered base.

### Changed

- Edit mode of «Команды» loads `base` once, prints it once (the step
  signature comes from the same plan) and caches line signatures: 300 lines,
  fastest run 57 → 40 ms (cold cache), 35 ms warm.
- PNG without `video` is unchanged (cairosvg of the SVG).

## [1.9.0a4] - 2026-10-05

The fourth part of the native kernel stage L3: time by element ID — a
timeline sampled without the classic code, the document at time t, video
from a document and the construction step by step.

### Added

- `animageo/easing.py`: the easing functions of the keyframe JSON as a leaf
  module (pure math); `animageo.native` samples timelines with them.
- `native.sample_timeline(doc, timeline, t) → {t, inputs, visible}`: keyframes
  v2 with element IDs as keys; points `[x, y]`, points on a path
  `{"tparam", "direction": short | long | cw | ccw}` (wrapping on a circle,
  a polygon and a sector), numbers; values and visibility carry forward (the
  formula of the web's visibility parity fixture); IDs not in the document
  are skipped.
- `native.evaluate(doc, t=…, timeline=…)`: the document at time t with
  `ev.t` and `ev.visible` (`to_dict()` adds `t` and `visible` only then).
- `native.timeline_to_bridge(doc, timeline)`: the classic keyframe JSON of
  the bridge scene (`e_<hex>` names, unwrapped path parameters, numbers
  clamped to their range); the classic playback matches the native sample
  on segment, ray, line, circle, polygon, arc, sector and polyline.
- `native.render(…, t=…, timeline=…)`: the frame at time t for the static
  formats, the report gains `t` and `visible`; `fmt` `mp4`, `gif`, `webm`,
  `mov` — the video of a timeline (`ValueError("timeline_required")`
  without one), `video={fps, quality}`.
- `native.steps_timeline(doc, *, lag=0.3, duration=0.5, pause=0.6,
  effects=None, start=0.0) → StepsTimeline(keyframes, steps, duration)`: the
  steps of `native.steps` one after another, effects by element type.
- Fixtures `animageo-timeline/v1` (`parity/v1/timeline`, 27 cases;
  `python -m animageo.native fixtures timeline [--check]`); the steps
  fixtures carry `expect.timeline`; CLI `steps`, `describe`, `timeline`;
  `native.has`: `timeline`, `steps_timeline`, `render.t`, `render.video`.
- `docs/native/timeline.md`.

### Changed

- `keyframes.py` imports the easing functions from `animageo/easing.py`
  (bitwise the same values; the old names stay importable).
- `native.render` refuses `t` or `timeline` alone and a video without a
  timeline with `ValueError` (was `NotImplementedError` for all of them).

## [1.9.0a3] - 2026-10-05

The third part of the native kernel stage L3: «Команды» take conditions,
checks, relation queries and steps from comments; the printer follows the
steps and prints conditions in place; edit mode keeps conditions.

### Added

- «Команды»: `Условие(statement[, двигать X])` / `Condition(…)` — a
  construct condition; the parser stays structural and returns
  `conditionRequests` (`apply`, `release`, `replace`, `move`, each with the
  line and the receiver) instead of applying recipes. Refusals known without
  computation are errors of the line: `unsupported_condition`,
  `receiver_not_free`, `receiver_is_ancestor`, `too_many_conditions`.
- `Проверить(statement)` / `Check(…)` — a `check` condition kept in the
  document (`c<n>`, `seq`); check commands for kinds without a sign
  (`ПроверкаКоллинеарности`, `ПроверкаКонцикличности`,
  `ПроверкаКонкурентности`, `ПроверкаПараллельности`,
  `ПроверкаПерпендикулярности`, `ПроверкаКасания`, `ПроверкаПринадлежности`,
  `ПроверкаРавенства`, `ПроверкаСовпадения` with English aliases), usable in
  both.
- Statements in the text: `=`, `≠`, `∥`, `⟂`, `∈`, `касается`, `|AB|`, `∠ABC`,
  `∠α`, numbers, degrees, `π`, arithmetic, `√` and functions; the AST of
  `native.conditions` (`coincident` for two points). `Отношение(a, b)` /
  `Relation(…)` returns `queries` and changes nothing.
- Steps from comments: a comment-only line opens a group step (`# Дано` — the
  `given` step), a blank line closes it, a trailing comment is the text of
  the step of its line. `ParseResult` gains `conditionRequests` and
  `queries`; condition and check lines are in `lines` with `conditionId`.
- The printer prints in the order of `native.steps` (explicit steps, then
  `seq`), group headers, step texts, and condition lines after the last step
  of their participants; it prints a receiver by its origin and leaves out
  places and automatic marks (`printable_document`). The warning
  `unprintable_condition`.
- `apply_condition_requests(doc, requests)` carries out the requests of a
  parse (apply, release, replace, move) in the sandbox or a test and reports a
  refusal per line.
- Lexicon: a `keywords` block (`condition`, `check`, `move`, `touches`, `not`,
  `near`, `given`, `relation`), check entries (`check` instead of `op`), names
  of all registry 1.4 operations but `number.expression` and `text.free`;
  `lexicon_problems` checks keywords and check names. The lexicon hash
  changes.
- Commands fixtures: 7 new files (`parse_l2a4`, `conditions`,
  `condition_errors`, `checks`, `comment_steps`, `print_order`,
  `edit_conditions`, 246 cases, 458 in all); conditions cases carry
  `afterRequests`. Features `commands.conditions`, `commands.steps`.

### Changed

- Comments are no longer dropped: the warning `comment_dropped` is gone (the
  fixture case is `comment_step`).
- `apply_condition` takes the receiver out of an explicit step before
  applying (it used to fail with `step_cycle`).
- Statements outside `Условие`/`Проверить` stay `forbidden`, and so does
  `около`.
- `parse_commands`/`print_commands` build the shipped lexicon once; 300 lines
  parse in ≈ 35 ms and print in ≈ 15 ms (p95), edit mode ≈ 60 ms (median);
  a slow budget test.

## [1.9.0a2] - 2026-10-05

The second part of the native kernel stage L3: conditions of a document,
the general case with a counterexample, recipes v1 and automatic marks.

### Added

- The document takes `conditions[]` (`construct` and `check` conditions:
  receiver, statement, recipe, places and their operations, the origin of the
  receiver), `suppressedMarks[]`, `elements.<id>.origin` (`kind: "auto"`,
  `source`) and `viewDefaults.autoMarks`; `validate` reports the
  `condition_*` codes, `mark_origin_unknown` and
  `suppressed_mark_unknown_kind`. The JSON schema follows.
  `docs/native/conditions.md`.
- Statements (the AST shared with the web, with `coincident`) and their
  compiler to `check` predicates (`statement_checks`, `measure_statement`,
  `relation`); new predicates `equal_value`, `not`, `on_object`,
  `coincident`, `congruent`.
- `native.check_general`: the general case of a statement by SplitMix64
  trials (seed `sha256(documentId:checkId)`, step `0.5·S·k/trials`), a
  counterexample `{trial, inputs}` and `inconclusive` when more than 20 % of
  the trials are unmeasured.
- Recipes v1 (`animageo-recipe/v1`, 13 recipes: lengths, right angles,
  perpendicular and parallel lines, a point on a line or an object, equal
  angles and angle values, tangency) and `native.apply_condition`,
  `native.release_condition`, `native.condition_candidates`,
  `native.shape_conditions` (right, isosceles and equilateral triangles,
  parallelogram, rhombus, rectangle, square, trapezoid); the receiver by
  default, the intersection of two places, refusals with a reason. Cards for
  the assistant: `docs/native/ops/recipes.md`.
- Automatic marks: `native.auto_marks`, `native.add_auto_marks`,
  `native.auto_sources` with the table `animageo/native/marks/auto.v1.json`
  (`animageo-auto-marks/v1`: equal segments, right angles, equal angles,
  halves of a midpoint and a median, the angles of a bisector, Thales);
  `apply_condition` adds the marks of its condition (`marks=False` to skip).
- `native.steps` makes a `condition` step per condition and puts a mark in
  the step of its source; `native.describe` phrases conditions and takes
  `values=True` (lengths, angles and numbers of the operations and
  statements).
- `native.has`: `check.general`, `conditions`, `apply_condition`,
  `auto_marks`, `describe.values`.
- Fixtures `animageo-recipes/v1`, `animageo-general/v1`, `animageo-marks/v1`
  (`python -m animageo.native fixtures conditions [--check]`), 17 parity
  scenes `recipe_*` and `shape_*` with their steps and describe snapshots.

### Changed

- `native.delete` and `native.redefine` respect conditions: deleting a
  participant of a condition restores its receiver (`receiverOrigin`, or a
  free point at the current position with the warning `origin_unusable`)
  and removes the condition with its places and marks; redefining a receiver
  removes its conditions; `condition_cycle` refuses a receiver built on its
  own participant. Effects `removed.conditions`, `modified.restoredFrom`. A
  document without conditions edits as in 1.9.0a1.
- An angle element in a statement measures the convex angle
  (`min(size, 2π − size)`), as an angle of three points does.
- Edits copy a document through JSON, and the JSON check of `load` builds
  pointers only for a value that is not plain JSON: faster on large
  documents, the same results. Budgets of plan L3 on 300 operations:
  `apply_condition` p95 ≈ 22 ms, `auto_marks` ≈ 2.7 ms per source,
  `check_general` of 50 trials ≈ 350 ms (tests with a margin of 2).

### Fixed

- `native.redefine` takes the default of an optional free input of the new
  operation (for example, the angle of a rotation) instead of refusing it
  with `missing_input`.

## [1.9.0a1] - 2026-10-05

The first part of the native kernel stage L3: registry 1.5 (triangle
operations and the locus), steps and the text of a construction, EPS/TikZ
output and style roles.

### Added

- Registry 1.5 of `animageo.native`: `triangle.altitude` (with the foot and
  the extension of the side), `triangle.median`, `triangle.bisector`,
  `triangle.centroid`, `triangle.incenter`, `triangle.circumcenter`,
  `triangle.orthocenter`, `triangle.excenters` and `locus.of_point`; the
  type `locus` `{points, range, closed}`, the family `locus_driver` and the
  reasons `not_dependent`, `empty_range`. The centres are bit for bit the
  centres of `circle.incircle`, `circle.three_points` and `circle.excircle`.
  A locus samples 256 parameters of its mover over the range of its
  definition and re-evaluates only the operations between the mover and the
  trace. `docs/native/kernel.md` §11, `docs/native/ops/`.
- The document takes `operations.<id>.seq`, a top-level `steps` array of
  explicit groups and `appearance.<id>.role`; `validate` reports
  `step_unknown_operation`, `step_duplicate_operation`, `step_duplicate_id`,
  `step_empty`, `step_cycle`, and the warnings `seq_duplicate`,
  `role_unknown`. The JSON schema follows.
- `native.steps`, `native.steps_merge`, `native.steps_split`,
  `native.assign_seq`; `native.describe` with the phrase table
  `animageo/native/phrases/ru.v1.json` (`animageo-phrases/v1`, every
  `stepKind`, context phrases of a triangle); `native.has` and
  `native.FEATURES`. `docs/native/steps.md`.
- `native.render(fmt='eps' | 'tikz' | 'tex')`.
- Style roles: `appearance.<id>.role` (`given`, `aux`, `sought`) styles an
  element from the new `roles` section of the style (defaults in
  `builtin.json` and `animageo.style.schema.ROLE_DEFAULTS`); the render
  report gives the role and the box of a locus.
- Classic `LocusCurve(points, breaks=None)`: optional starts of runs, drawn as
  separate polylines by the renderer, the TikZ exporter and JSXGraph; without
  `breaks` the output is unchanged.
- «Команды»: `Высота`, `Медиана`, `Биссектриса`, `ТочкаПересеченияМедиан`,
  `Инцентр`, `ЦентрОписанной`, `Ортоцентр`, `ЦентрВневписанной`, `ГМТ` (and
  their aliases); a pair `BC` in the side of an altitude is a hidden line.
- Parity: 14 scenes of registry 1.5 (101 in all), fixtures
  `animageo-steps/v1` for every scene (`fixtures generate --steps`), describe
  snapshots, commands fixtures `parse_triangle`.

### Changed

- Fixtures of the earlier scenes and the commands fixtures changed in their
  labels only (registry 1.5, version): a document without the new fields
  evaluates as in 1.8.1.

## [1.8.1] - 2026-10-05

The final release of the native kernel stage L2 (registry 1.4).

### Changed

- Registry 1.4 of `animageo.native` is frozen: the 76 records of 1.0–1.4
  and their `signatureHash` stay as they are (a test pins the hashes of the
  50 records of 1.4, as it did for 1.0–1.3); a new operation or a changed
  signature goes to registry 1.5. `beta` (`ray.by_vector`,
  `angle.between_vectors`, `intersect.nearest`) is a status outside the
  hash and may become `stable`. `docs/native/kernel.md` §4.
- Parity fixtures: 87 scenes (with the web's, 124 subject scenes; at least
  3 cases for every operation), all undefined reasons of every operation
  reached; the fixtures of «Команды» changed in the version label only.

### Added

- Parity scene `l2_reasons`: the undefined reasons of registry 1.2–1.4
  operations that no other scene reached (`parallel` and `zero_length` of
  `intersect.line_sector`, `coincident`, `concentric` and `zero_length` of
  `intersect.nearest`, `zero_length` of `line.perpendicular`,
  `invalid_parameter` of `polygon.regular_center`, `coincident_points` of
  `sector.on_circle`, `collinear_points` of `sector.three_points`); a test
  now asks every reason of every operation to be reached by that
  operation.
- Classic dispatcher: signature aliases. When a command has no
  implementation for the exact input types, a segment or a ray stands for
  its carrier line (`Slope`, `AreParallel`, `ArePerpendicular`,
  `AreConcurrent`, `AngleBisector`, `Tangent`, `Polar`, `Line`,
  `OrthogonalLine`, `PerpendicularLine`, and the axis of `Mirror` /
  `Reflect`), a circle stands for a conic, and a conic that is a circle (a
  circle given by its equation) for a circle. So `Slope(s)` of a segment,
  `Tangent(l, c)` (tangents to a circle parallel to a line) and
  `Mirror(A, x² + y² = 4)` now build; signatures that had an
  implementation are untouched. `lib_commands.signature_alias`.
- Style defaults for `locuscurve` (`style/builtin.json`): a locus gets the
  stroke colour and width of the other curves instead of the renderer
  fallbacks.
- Fill patterns (kernel spec §9.1): the style keys `fill_pattern`
  (`solid`, `hatch`, `crosshatch`, `dots`, `none`), `hatch_angle_deg`,
  `hatch_spacing_px`, `hatch_width_px`, `hatch_color` (`"stroke"` or a
  colour) and `hatch_opacity` for polygons, circles and circle sectors. A
  pattern replaces the solid fill and is drawn by geometry
  (`animageo/hatch.py`: `hatch_segments(region, angle, spacing, phase)`,
  `hatch_dots`), not as an SVG pattern, so SVG, PDF, PNG, EPS, video and
  TikZ show the same segments; the lines are anchored in the plane and the
  `*_px` sizes follow the export layout. The keys are animatable
  (`fill_pattern` snaps, `hatch_color` snaps from `"stroke"`).
- Style key `sector_sides` for circle sectors: `true` strokes the two radii
  as well as the arc, as GeoGebra draws a sector (renderer and TikZ). The
  default stays `false`, the classic arc only, so existing drawings do not
  change.
- Style defaults for `region` (registry regions, L4): fill or hatch without
  a stroke. `docs/ai_style_json_schema.json` knows the new keys and the
  `locuscurve` and `region` types.

### Fixed

- `Tangent(A, c)` from a point inside the circle is undefined, as in
  GeoGebra; it used to give the polar of the point as a "tangent". On the
  circle it is still the tangent at the point.
- `Vector(v, k)` (`vector_vi`) runs from the start of `v`; the ends used to
  be scaled from the origin.
- `Rotate(v, α, O)` of a vector turns both ends about `O`; the centre used
  to be ignored (the vector turned about its own start).
- `CircleSector.contains` (it returned `None`): a point is on a sector when
  it is on its arc or on one of its two radii; `Intersect` filters with a
  sector now work.
- `Intersect(line, sector)` also finds the points on the two radii of the
  sector (after those on the arc, without repeating a shared point); it
  used to intersect the arc only.
- `AngleBisector(l1, l2)` of parallel or coincident lines is undefined
  without an error in the log (it raised inside the command).

## [1.8.1a5] - 2026-10-05

### Added

- Registry 1.4 of `animageo.native` grows (1.8.1a5; records with `since:
  "1.4"` may still change until 1.8.1, earlier records do not):
  - `angle.between_lines` — the convex angle between the directions of two
    linear inputs at the crossing of their carriers (`parallel`,
    `coincident`); `angle.between_vectors` (beta) — counterclockwise from
    the first vector to the second at its start; `angle.by_size` — GeoGebra
    `Angle(A, V, α)`: the angle and the point `A` turned about `V`;
  - `number.angle` — a free angle parameter (input kind `angle`, radians,
    `0` when absent; params `min`, `max`, `step`), `unit: "angle"`;
  - measures with a unit: `measure.length` (segment, vector, polyline,
    arc), `measure.distance` (point to a point or a path),
    `measure.area` and `measure.perimeter` (polygon, disc, sector),
    `measure.angle`, `measure.radius`, `measure.circumference`; output slot
    `number`;
  - families `measurable`, `bounded`, `figure`; six parity scenes
    `l2a5_*`;
  - `measure.polygon_angles` — the interior angles of a polygon, slots
    `angle.1…N` at vertex `k` (`vertex_index`);
  - transformations `transform.translate`, `transform.rotate`,
    `transform.reflect_line`, `transform.reflect_point` and
    `transform.dilate` of a `transformable` object (point, segment, ray,
    line, vector, circle, arc, sector, polygon): output `image` of the type
    of the object, and for a polygon also `side.i` and `vertex.k`; a
    reflection in a line reverses the orientation (an arc keeps its
    counterclockwise sweep, its ends swap), a dilation by `k ≈ 0` is
    `invalid_parameter`; mandatory checks against an independent map;
  - record field `like` on an output (the type of the element of that
    input; in the signature only when set, so earlier hashes stay) and a
    `repeat` that names a single reference input (the vertex count of that
    polygon, read from the slots of its producer); `output_type` and
    `output_slots` take the document graph; six more scenes `l2a5_*`;
  - `number.expression` — a number computed by a formula: the new argument
    kind `{"kind": "expr", "ast": Expr}` (document schema and structure
    check) holds a tree of AST v1 (`docs/native/expr.md`): numbers, `pi`,
    `{"ref": k}` into the list input `refs`, `+ - * / ^`, unary minus,
    `sqrt abs sin cos tan asin acos atan exp ln lg min max`; depth at most
    32, at most 256 nodes, integer literal powers up to 64. A tree outside
    these rules is the `validate` issue `formula` with a JSON pointer to
    the node and the state `error/formula`; evaluation walks the tree (no
    `eval`) and gives `out_of_domain` or `non_finite`. AST v1 is a subset
    of the planned AST v2, so v1 trees stay valid. Package
    `animageo.native.expr` (`problems`, `evaluate`, `to_text`); the type
    `expr` and the limits `expr` join `_types.json` and `_numeric.json`.
    «Команды» print the formula (`e = sqrt(a) + b^3`) with the warning
    `unprintable_operation`: the grammar has no expressions yet, the line
    reads back as `forbidden` and an edit keeps the operation;
  - `text.free` — a text at a point with inserts: the argument kind
    `{"kind": "template", "value": string}` (at most 1000 characters;
    schema and structure check), `{k}` inserts item `k` of the list input
    `refs` (a number or a point, family `insertable`), `{{`/`}}` are
    braces; a bad insert is the issue `formula`. The value type `text` is
    `{anchor, text, parts}` without markup; numbers print rounded to the
    param `decimals` (default 2) half to even, angles in degrees with `°`,
    points as `(x, y)`. The bridge draws it as a classic `Text`. «Команды»
    print `Текст("…", A, a)` with `unprintable_operation`.
  - `intersect.nearest` (beta) — GeoGebra `Intersect(a, b, <Point>)`: of
    the solutions of two curves (the base pair, its order and part filters)
    the one nearest to the point `near`; new policy `nearest_to` (a tie
    within `tol.decide` keeps the earlier solution); without a defined
    solution the reason of the pair; check `on_both`.

## [1.8.1a4] - 2026-10-05

### Added

- «Команды»: the warning `ambiguous_name`. When the name of an element also
  reads as two names of points of the document (an element `BC` next to
  points `B` and `C`), the name still means the element; `parse_commands`
  and `print_commands` both flag it, once, at the name on the left of the
  line that defines it, at the same line and column.
- `naming.json` has a `keys` section: raw names with their `name_key`.
- Registry 1.4 of `animageo.native` (30 operations, `docs/native/ops/`):
  - value types `arc` and `sector` (`{c, r, a0, a1}`, counter-clockwise,
    `a0 ∈ [0, 2π)`, `a1 ∈ [a0, a0 + 2π]`) and `polyline`
    (`{vertices, length}`); families `circular` and `curve` take an arc,
    `path` takes an arc, a sector and a polyline; new families `round`
    (circle, arc, sector) and `vertexed` (segment, polyline, polygon);
  - points: `point.divide` (ratio `m : n`), `point.center`,
    `point.closest`, `point.at_distance`, `polygon.vertex`;
  - lines: `line.angle_bisectors_of_lines`, `line.external_bisector`,
    `ray.at_angle`, `ray.by_vector` (beta), `line.tangents_from_point`,
    `line.tangent_at`, `segment.from_point_length`, `segment.midline`,
    `polyline.by_points`;
  - circles, arcs and sectors: `circle.diameter`, `circle.center_segment`,
    `circle.excircle`, `arc.center_two_points`, `arc.three_points`,
    `arc.semicircle`, `arc.on_circle`, `sector.center_two_points`,
    `sector.from_angle`, `sector.three_points`, `sector.on_circle`;
  - polygons: `polygon.regular` and `polygon.regular_center` (the side and
    vertex slots repeat by the param `n`), `polygon.parallelogram`,
    `polygon.centroid`;
  - `intersect.line_sector` with four fixed slots;
  - slot policies `tangent_side`, `bisector_kind`, `vertex_index` and
    `sector_sides`; mandatory checks for every new operation.
- The free input kind `angle` (`{"kind": "angle", "value": radians}`, the
  direction of `segment.from_point_length`). It may be absent and is `0`
  then; the input of a free operation belongs to the element of its first
  output slot.
- Path frames of an arc (`t ∈ [0, 1]`, clamped), a sector (`t` wraps into
  `[0, 3)`: the arc, then the radius to the centre and back) and a polyline
  (`t ∈ [0, n − 1]`, clamped), with `project` and `distance_to_path`.
- The bridge draws an arc as a classic `Arc`, a sector as a
  `CircleSector` and a polyline as a `LocusCurve`.
- 22 parity scenes `l2a4_*` (71 in all, 328 cases).
- Relations in `native.check(doc, checks=None, *, inputs=None,
  relations=None, trials=0, seed=None)` (`docs/native/checks.md`):
  `incident`, `parallel`, `perpendicular`, `equal_length`, `equal_angle`,
  `collinear`, `concyclic`, `concurrent`, `tangent` between elements, under
  the keys `relation:<id>`; an unknown predicate or argument type is
  `unsupported`. `CheckReport.details` says why a result is not decided.
- `general_position`: with `trials = N > 0` every check and relation must
  also hold in `N` re-evaluations with perturbed free inputs. The trials
  use a stdlib SplitMix64 generator seeded from `sha256` of the document ID
  (or `seed`) and the check ID, so the browser kernel repeats them bit for
  bit; a failed trial is reported as a counterexample.

### Changed

- An arc in `intersect.line_circle`, `intersect.circle_circle` and
  `intersect.other_than` is intersected as its carrier circle; then a
  solution off the arc leaves its slot `undefined/outside_part` with the
  arc's argument slot in `detail`.
- `validate`: `missing_input` no longer applies to an absent `angle` input
  or to the other outputs of a free operation; an input for an output other
  than the first is `input_not_free`.
- «Команды»: the operations of registry 1.4 have no Russian names yet and
  are printed by their IDs (`segment.from_point_length(A, 5, 0.6)`); the
  angle input prints as its last argument and defaults to `0`.

- `docs/native/commands.md` states that clients must give time-ordered IDs:
  the printer orders independent lines by operation ID.

## [1.8.1a3] - 2026-10-05

### Added

- «Команды», the text form of a construction document
  (`animageo.native.commands`, `docs/native/commands.md`):
  - `native.parse_commands(text, *, lexicon, base, id_factory, document_id)`
    builds a document from lines such as `M = Середина(A, B)`,
    `A = (0, 0)`, `r = 3`, `α = ∠ABC` or `X = Пересечение(c, d, не A)`;
  - a pair of points `BC` in an argument becomes a hidden segment or line
    (and `∠ABC` a hidden angle) that is printed back as `BC`;
  - outputs without a name on the left get the default names of the web
    canon, with school names for the sides of a triangle;
  - a line with an error is skipped, with an issue that carries a code, the
    line, the column in the text as typed, a Russian message and a hint; the
    document is built from the other lines;
  - the notation outside the subset (conditions, equations, functions,
    expressions, `key = value`, `около A`) is refused as «будет позже».
- `native.print_commands(doc)` prints a document as «Команды». The lines
  follow the topological order with ties by operation ID; free points and
  numbers have short forms; each call uses the first lexicon entry that
  reads back as the operation. `parse_commands(print_commands(doc).text)`
  rebuilds every parity scene.
- Edit mode: `parse_commands(text, base=doc)` changes a document to match
  the text and keeps IDs.
  - A changed coordinate or number becomes a new input value.
  - A changed definition goes through `redefine`; a refusal is an error of
    the line.
  - A removed line deletes its operation and what is built on it.
  - A line typed back unchanged keeps its operation exactly.
  - `effects` lists what changed.
- The lexicon `animageo-lexicon/v1` maps command names and aliases to
  operations, with the order of the arguments and how many are required.
  - Overloads are told apart by the number and the kinds of the arguments.
  - `lexicon_problems` reports ambiguous and unreachable overloads.
  - A copy of the lexicon for the operations of registry 1.3 ships with the
    library.
- Fixtures `animageo-commands/v1` (184 cases: parsing, pairs, overloads,
  names, numbers, every error code with its column, edit mode with
  effects) and `animageo-naming/v1` (default names), generated from
  templates for any lexicon:
  `python -m animageo.native commands fixtures --lexicon <file> -o <dir>`
  writes or `--check`s them, and `commands parse` and `commands print`
  help debugging.
- Default IDs of new operations and elements are time-ordered (the UUID
  version 7 layout), so independent lines print in the order they were
  typed.

## [1.8.1a2] - 2026-10-04

### Added

- Registry 1.3 of `animageo.native`: the angle by three points
  (`angle.by_points`, counter-clockwise from the first side as GeoGebra's
  `Angle(A, B, C)`; the value type `angle {vertex, a0, a1, size}` in
  radians), the incircle of a triangle with its centre and the three touch
  points (`circle.incircle`), and marks: equal segments and equal angles
  with one to three ticks or arcs (`mark.equal_segments`,
  `mark.equal_angles`, param `count`) and a right angle
  (`mark.right_angle`); the value type `mark {kind, count}`. A mark is
  defined whenever its arguments are; whether the claim holds is its check,
  so a failed check is a warning and the mark stays drawn.
- The bridge and `native.render` draw an angle as a classic angle (the arc
  of a DSL `Angle`), a right-angle mark with the right-angle marker and an
  equality mark as ticks or arcs on its targets (`tick_count`; an explicit
  override wins, and of several marks on one target the first in ID order).
  The render report box of an equality mark is the union of its drawn
  targets.
- `native.layout_labels(doc, …)` gives the label boxes of a document where
  `native.render` would draw them, without manim or LaTeX: the anchor, the
  offset in pixels and world units, the box, the leader, the labels and
  points it overlaps, whether the solver placed it and whether it is
  pinned. `place=True` runs the placement solver; a suggestion is kept by
  pinning `appearance.label.offsetWorld` and `overrides.label_anchor`.
  Labels are measured by setting their TeX with the metrics of the label
  template's fonts (`animageo/native/labels/metrics.v1.json`, rebuilt by
  `scripts/native/build_label_metrics.py`): on a corpus of 2000 labels the
  boxes equal manim's `Tex` within 1 %. `backend="tex"` measures with manim
  instead.
- The render report lists the labels that enter the marker of a drawn
  point, a label over its own point included (`pointOverlaps`,
  `[labelId, pointId]`); the format stays `animageo-render-report/v1`.
- Classic pieces usable without a scene: `label_placement.LayoutInput` (the
  placement solver reads it in place of an `AnimaGeoScene`),
  `label_placement.label_spot`, `label_size` and `ANCHOR_EDGES`;
  `export_layout.static_export_dict` (the export dict `applyStyle`
  computes) with `merge_reference`, `reference_size_from_config`,
  `source_bounds_px_from_config`, `source_view_from_bounds_px` and
  `rendered_view_from_bounds`; `geo.DRAW_ORDER` and `geo.is_drawn`;
  `style.config.style_path_for_geostyle`. `correctedLabel` moved to
  `animageo.labels` and is still importable from `animageo.ui`.
- 8 new parity scenes (49 in all) for angles, marks and the incircle.

### Changed

- `animageo.native` evaluates documents of registry 1.3; documents of
  registries 1.0–1.2 give the same results, the signature hashes of their
  operations did not change and their expectations changed only in
  `registry`. The fixture generator refuses cases near the jumps of an
  angle's direction and size between `0` and `2π` (the decisions
  `angle_wrap` and `zero_angle`, not noise decisions).
- Point labels of a construction document clear their marker: a point
  label that is not pinned and whose offset no style layer sets keeps
  `size_px / 2 + point_gap_px` decoration pixels between the centre of the
  point and the label box. Before, the anchor corner of the label sat on
  the point and the label covered it. The rule applies to
  `AnimaGeoScene.loadDocument` only (`native.render`, `python -m animageo
  doc.json`); `.ggb` files and DSL scenes keep the classic offset.
- The labels of elements a document does not draw (an undefined element,
  an equality mark, a number) are hidden, so automatic placement no longer
  avoids labels that are never drawn.

## [1.8.1a1] - 2026-10-03

### Added

- Registry 1.2 of `animageo.native`: the foot of a perpendicular from a point
  to a line, segment or ray (`point.projection`; the param `strict: 1` keeps
  the foot on the segment or ray itself), the parallel and the perpendicular
  through a point, the perpendicular bisector, the angle bisector (into the
  angle, numerically stable near a straight angle), a vector by two points,
  a circle by its centre and a radius (a number element or a number written
  in the document) and the circle through three points with its centre as a
  separate output; `number.free`, a free number with optional `min`, `max`
  and `step`.
- Document contract: the number input `{"kind": "number", "value": v}`, op
  params written as number literals in `args` (optional with a default, or
  required), number literals in input slots of type `number`; the value
  types `vector {a, b, length}` and `number {value, unit}`, compared in
  parity fixtures by their unit. Points on the new lines keep their place
  relative to the definition (the path frame of a perpendicular bisector
  starts at the midpoint).
- The document schema accepts a `workIntent` section (the problem text and
  its source, what the assistant must not do, assumptions, a brief
  revision) and `appearance.<id>.locked`; both are kept by load and dump,
  covered by `content_hash` and ignored by evaluation and rendering. They
  are additive: the format stays `animageo-construction/v1`.
- The bridge and `native.render` draw vectors as arrows; numbers are not
  drawn, and a free number is a classic `Var` holding the kernel value.
- 10 new parity scenes (41 in all) with 45 cases for the new operations.

### Changed

- `animageo.native` evaluates documents of registry 1.2; documents of
  registries 1.0 and 1.1 give the same results, the signature hashes of
  their operations did not change and their expectations changed only in
  `registry`.
- The render report box of an arrow covers its shaft as well as its tip.
- The fixture generator treats the rounding noise of a straight angle built
  from collinear points as exact (`straight_angle` joins `noiseDecisions`).

### Fixed

- `Circle(A, B, C)` through collinear or coincident points is undefined
  without an error in the log (the centre was looked up on a missing
  intersection).
- `AngularBisector(A, B, C)` with `A` or `C` equal to the vertex `B` (up to
  rounding, as in `Line(A, B)`) is undefined instead of a line made of NaN.

## [1.8.0a2] - 2026-10-03

### Added

- Registry 1.1 of `animageo.native`: a ray through two points, the
  intersections of a line, segment or ray with a circle and of two circles,
  "the other intersection point" (`intersect.other_than`, the explicit form of
  GeoGebra's reordering by a known point) and a point on a path (segment,
  line, ray, circle or polygon) given by a path parameter. Two-point
  intersections keep each solution in its own output slot by a documented
  rule, so a dragged point never swaps two elements and a vanished solution
  leaves its slot undefined; a tangency fills both slots and says so
  (`detail: {"multiplicity": 2}`). `intersect.line_line` accepts rays.
  `native.project(doc, id, (x, y))` gives the path parameter of the nearest
  point of a path.
- Pure document edits: `native.closure`, `dependencies` and `free_inputs`
  answer graph questions in topological order; `native.delete`, `redefine`
  and `rename` return the new document and a JSON-ready list of what changed,
  never change their input and refuse a broken result with
  `native.EditError`.
- `native.render(doc, style_config=…, export_layout=…, fmt="svg"|"png"|"pdf",
  out=…)` draws a construction document with the same renderer, styles and
  layout as a `.ggb` (`AnimaGeoScene.loadDocument`), applies the document's
  `appearance` (visibility, labels, style overrides) and returns a report
  `animageo-render-report/v1` with the pixel boxes of every element and
  label by element ID and the overlapping labels. `native.source_view(doc)`
  gives the source view of a document without manim.
- `python -m animageo doc.json -o out.svg` renders a construction document
  from the command line (SVG, PNG, PDF) with the usual placement and style
  flags; `--style-from-document` takes the style snapshot stored in the
  document.
- 22 new parity scenes (31 in all) for rays, circle intersections, the other
  point and points on paths; the fixture generator accepts the rounding noise
  of exact tangents and known points (`noiseDecisions`).

### Changed

- `animageo.native` evaluates documents of registry 1.1; documents of
  registry 1.0 give the same results and the signature hashes of the 1.0
  operations did not change.
- `python -m animageo` starts without loading the manim-backed API whatever
  its arguments, as it did for a `.ggb` argument.

### Fixed

- An intersection that gives fewer points than it has outputs leaves the
  missing outputs undefined: when a line touches a circle, the second point
  disappears instead of staying where the previous build put it.
- A circle with a zero or negative radius is undefined without an error in
  the log (`Circle(O, O)`, `Circle(O, 0)`, a radius from a zero segment); the
  `Circle` class no longer asserts a positive radius.
- `Line(A, B)` with `A` and `B` equal up to rounding (`|A − B| ≤ 1e-12` of
  their size) is undefined instead of a line in a random direction; a `Line`
  with a zero normal has the direction `(0, 0)`.
- Default positions are reproducible: a point on a circle, segment, line or
  ray without a parameter gets the same place on every run and keeps it on a
  rebuild. `Construction(seed=…)` sets the seed (0 by default, `None` for
  fresh randomness).

## [1.8.0a1] - 2026-10-03

### Added

- `animageo.native`, a new module that does not need manim: the construction
  document `animageo-construction/v1` and a reference geometry kernel.
  `native.load`, `validate`, `dump`, `dumps` and `content_hash` read and write
  documents (a JSON Schema ships in `animageo/native/schema/`);
  `native.evaluate` gives every element a value or a state (`defined`,
  `undefined`, `unsupported`, `error`) with a reason, and an element that
  depends on a broken one names the root cause; `native.check` runs the
  mandatory checks of each operation (`passed`, `failed`, `inconclusive`).
- The semantic operation registry `ops/v1` (registry version 1.0): free point,
  midpoint, segment and line through two points, circle by center and point,
  intersection of two lines or segments, polygon with its sides. Each record
  has a signature hash; `INDEX.json` lists them. The formulas, tolerances and
  degenerate cases are documented in `docs/native/`.
- Canonical JSON (`native.canonical_json`): numbers are written as JavaScript
  writes them, keys are sorted, so the same document gives the same bytes and
  the same hash in Python and in a browser.
- Parity fixtures `parity/v1`: nine scenes with expected values, states and
  check results, and the command line
  `python -m animageo.native fixtures generate|verify`, `registry index
  [--check]`, `evaluate` and `validate`. The generator refuses inputs that lie
  closer than 1000 decision tolerances to a degeneracy threshold.

### Changed

- `import animageo` skips the manim-backed API when manim cannot be found
  (before, it started importing it and stopped at the missing manim), and
  `python -m animageo.native` never imports it. `animageo.geo` now loads its
  modules in a working order by itself, so `import animageo.geo.lib_elements`
  still works without manim. With manim installed nothing changes; the
  classic API is the same as in 1.7.13.

## [1.7.17] - 2026-10-26

### Fixed

- Labels and free texts with Greek letters outside math (`γ`, `ω_1`,
  `cos α`, `угол φ`, a bare `\alpha`) compile: under the T2A template such
  a letter, with its index and primes, is set in math (`$\gamma$`). Math
  segments, Cyrillic text and escaped `\$` stay as written. These labels
  used to be dropped silently, as was their plain-text fallback.
- A TeX body that fails to compile is remembered for the process and not
  compiled again on every render (manim caches successful bodies only).

## [1.7.16] - 2026-10-07

### Fixed

- GGB circle/conic intersections use saved point coordinates to identify the
  chosen solution, including explicit intersection indices. Geometry stays
  dynamic; a reversed line normal no longer selects the other circle centre.
- Imported circle/segment/ray intersections retain solution slots after both
  solutions occur. Single-frame keyframe seeks establish the earlier
  intersection history, matching sequential playback.
- Every declared command output exists even while undefined, retaining GGB
  visibility and styling. Rebuilds clear missing solutions and update their
  dependents, preventing visible black points and arcs with stale endpoints.

## [1.7.15] - 2026-10-06

### Fixed

- GeoGebra caption modes now resolve `dynamicCaption` text-object references,
  including hidden sources, forward references and updates during animation.
  Explicit label text, overlay rules and disabled import retain their priority.
- Imported GeoGebra LaTeX formulas without delimiters now receive mathematical
  mode. Existing math delimiters, mixed text/formulas, plain text and
  Python-created `Text` objects keep their previous handling.

## [1.7.14] - 2026-10-06

### Added

- `label_hint_px` — a soft placement hint for a label: the desired offset of
  the label centre from its element (the point, a segment's midpoint, an
  angle's vertex), in `label_offset_px` pixels, y up. Auto-placement keeps the
  hinted side and still moves the label off lines and other labels; unlike
  `label_offset_px` + `label_placement_locked`, nothing is frozen. The hint is
  read on every pass, including for labels created by `putCode`. An angle
  label stays inside its angle while it fits there — past
  `angle_label_max_arm_fraction` if that is what it takes — and the label of
  a point on a closed figure stays outside it while there is room outside;
  both outrank the hint. The hinted side is kept while the label can sit
  within 1.6 font sizes of its point there; a sector that needs more gives
  way to the neighbouring one nearest the hint. Layouts without a hint are
  unchanged.

## [1.7.13] - 2026-10-01

### Added

- A formula reads the typographic minus `−`, the multiplication signs `·` and
  `×`, `÷`, `π` and `ℯ`, so a formula copied from a textbook or a web page
  works as typed: `f(x) = 2πx − 1`, `y = ℯ^(−x^2)`, `x·y = 1`. `π` and `ℯ` are
  the constants even where the construction has objects named `pi`, `e` or `E`.
- In the DSL, `Line("y = 2x + 1")` builds a line from its equation, and
  `a = 2` then `Line("y = a x + 1")` follows `a`, as in a GeoGebra file.
  `Line(A, B)` and the other forms are unchanged.

### Fixed

- A formula that is only a coordinate of a point — `y = x(A)`, the line
  `x = x(A)` — builds again; it failed since 1.7.11.
- A graph of `tan`, `cot`, `sec`, `csc` or their hyperbolic counterparts no
  longer hangs while its asymptotes are found; the graph still breaks at every
  asymptote within |x| ≤ 1000.
- In the DSL, a boolean computed by a command (`b = AreCollinear(A, B, C)`)
  works in a formula again. A boolean is a condition in `If(b, x, -x)` and
  counts as 0 or 1 elsewhere (`y = x + b`), in functions, implicit curves and
  conics alike, from the DSL and from a GeoGebra checkbox.
- A GeoGebra formula with a number right before a name, `f(x) = 2a x`, follows
  the number `a`; it used to be imported as a fixed graph.
- `round` rounds halves away from zero, as GeoGebra does (`round(2.5) = 3`,
  `round(-2.5) = -3`), and `y = round(x)` is a graph.
- In the DSL, a comment after `f(x) = …` is no longer read as part of the
  formula.
- The length limit of a formula (4000 characters) applies to the text after
  `π` and `ℯ` are expanded, so a long run of them is refused at once.

### Documentation

- The documentation describes 1.7.12 and 1.7.13 throughout (formulas, labels
  placed in GeoGebra, keyframe labels, dashes); references to design notes that
  are not in the repository are removed from the code and the changelog.

## [1.7.12] - 2026-09-30

### Fixed

- The `*` may be left out of a formula: `f(x) = 2x + 1`, `k x`, `2(x + 1)`,
  `(x + 1)(x - 1)`, `x (x + 1)` and `2x(A)` (twice A's x-coordinate) are read
  as products, as GeoGebra reads them. `x(A)` with no space before the bracket
  is still A's x-coordinate, and `k(x + 1)` with a number `k` is a product.
- A number or slider named like a mathematical constant or function — `E`, `N`,
  `S`, `O`, `I`, `gamma` — can be used in a formula (`f(x) = E x + gamma`,
  `N(x + 1)`); such formulas used to fail to parse or, for `N(…)`, `S(…)`,
  `O(…)`, silently mean something else.
- A function that calls another one with a restricted domain,
  `f(x) = g(x) + 1` or `g(g(x))`, is undefined wherever `g` is, instead of
  extending `g`'s formula past its domain.
- In the DSL, `g(t) = 2t + 1` and `g(t) = t(t + 1)` define functions of `t`.

### Changed

- A formula calls only mathematical functions (`sin`, `sqrt`, `exp`, `log`,
  `abs`, `floor`, `gamma`, `erf`, …); any other name it calls is an object of the
  construction. `(x^2 + x)/x = y` is no longer read as a conic (the conic
  equation has to be a polynomial as written).

### Security

- A formula that asks for a huge exact computation is refused at once instead of
  stalling the load of an uploaded file: powers and roots (`7^(9^9)`,
  `root(7, 1/10^9)`, `sqrt` of a 30 000-bit number), factorials (`(10^7)!`),
  `exp(10^9 log(7))`, `floor`/`round` of a number beyond 1e308, `re`/`im` of a
  power with a huge exponent, and conic equations of too high a degree
  (`(x + y)^10000 = 1`). Sympy's integer functions (`fibonacci`, `binomial`, …)
  and number constructors (`Float(1, 10^9)`) are not callable, and formula text
  is limited to 4000 characters. Formulas are still evaluated exactly by sympy,
  so a service parsing uploaded files should keep a time limit on it.

## [1.7.11] - 2026-09-30

### Fixed

- A graph whose formula reads point coordinates is drawn and follows the points:
  `g(t) = y(A) (t - x(B)) (t - x(C)) / … + …` (a Lagrange polynomial through
  A, B, C) or `f(x) = x(A) + x` is rebuilt whenever a point moves. Such graphs
  used to vanish from the preview and every export. `x(v)`, `y(v)` of a vector
  work the same way, and so do conic, line and implicit equations
  (`(x - x(A))^2 + (y - y(A))^2 = 4` follows `A`).
- A function's variable is the one named on the left: `g(t) = t²` is the graph of
  `t²`; it used to be read as a function of `x` with an unknown `t` and was not
  drawn.
- A function that calls another one, `f(t) = g(t) + k (t - x(A))`, is built and
  follows `g`; it used to be dropped (or frozen at the load-time values).
- A function or implicit curve that cannot be read is reported in
  `command_diagnostics` (`expression_parse_error`) instead of only in the log.
- A graph between two points, `f(x) = If(x(A) ≤ x ≤ x(B), x²)`, is built and
  follows them.
- In the DSL, `Function("y = x(A)*x")` and `f(x) = g(x) + 1` follow `A` and `g`
  the same way.
- A DSL line that defines a name from itself (`A = Midpoint(A, B)`,
  `f = Function("y = f(x) + 1")`) raises a dependency-cycle error instead of
  hanging.

### Security

- Functions calling functions are inlined only up to a size limit: a chain such
  as `h_k(x) = h_{k−1}(sin x) + h_{k−1}(cos x)`, which doubles at every level,
  is cut with an `expression_parse_error` diagnostic instead of stalling the
  load of an uploaded file.

## [1.7.10] - 2026-09-26

### Added

- The dash period is set in style pixels: `stroke_dash_period_px` (per element,
  in `overlay`, `defaults` and `import.policy`; animatable in keyframes) and the
  style-wide `rendering.dash_period_px` (default 10). `stroke_dash_ratio` is the
  dash's share of the period: 0.65 of 10 px draws 6.5 px dashes and 3.5 px gaps.

### Changed

- A dashed line is exported as one line with a dash pattern — `stroke-dasharray`
  in SVG, a native dash in PDF and EPS — instead of a row of separate pieces, so
  other editors can restyle it and the files are smaller. Video frames draw the
  same pattern.
- Dashes are sized like line widths: they follow the style's prominence and no
  longer grow when the GeoGebra applet is zoomed in (a ×2 zoom used to double
  every dash while the lines kept their width).
- A segment, a vector or an arc starts and ends with a dash, and circles and
  ellipses close without a seam; a ray's dashes start at its vertex. With round
  or square line caps the visible dash keeps its nominal length.
- A `stroke_dash_ratio` of 1 or more, or below 0, draws a solid line.

### Fixed

- Dashes are drawn on arcs, ellipses, parabolas, hyperbolas, function graphs,
  implicit curves and loci; there they used to be ignored.
- A dashed vector keeps its arrow tip.
- Interactive export (JSXGraph and the `animageo-board/v1` spec): every dashed
  line used to come out dotted; it now gets the nearest JSXGraph dash by its
  length in pixels.
- TikZ export draws the same dash as the picture, taken from the style's
  period, instead of a fixed pattern.
- A line-cap change made during an animation reaches the drawn line.

## [1.7.9] - 2026-09-26

### Fixed

- A graph or curve given by a formula with a slider follows the slider:
  `f(x) = a x²`, `p: y = a x²`, `g: y = a x + 1` and implicit curves are rebuilt
  from their formula with the current value whenever the number changes, so the
  exact frame and the video move with the applet. They used to be imported as a
  snapshot at the load-time value and stood still. A conic or line keeps the
  curve GeoGebra saved if its equation does not reproduce it. In the DSL,
  `f(x) = a*x^2` (and `Conic("…")`, `ImplicitCurve("…")`) follow `a` the same way;
  before, the function kept an unbound symbol.
- A point whose coordinates contain brackets, such as `F = (0, 1/(4a))` or
  `P = (1, f(1))`, is built and follows the numbers in it. It used to vanish from
  the scene (or stand still at its saved position).
- `Translate(P, a*u)` — a vector expression as a command input — is built and
  follows `a`; the translated object used to vanish.
- `Dilate` of a function, conic or implicit curve (`Dilate(f, a, O)`) is
  supported, together with `Translate` of these curves, `Reflect` in a point,
  and `Reflect` in a line / `Rotate` of a conic.
- `Point(path, t)` with a number — a point driven by a slider along a path — is
  built with GeoGebra's parameter: `t` runs over `[0, 1]` (clamped). On a circle
  or an ellipse it is the angle `−π … π` from the conic's first axis, chosen as
  GeoGebra chooses it (a tall ellipse starts from its vertical axis); a
  hyperbola is walked right branch first, then the left one; a parabola from one
  end to the other, oriented like GeoGebra's (`Parabola(F, d)` follows the
  directrix). On a segment `t` is the fraction from A to B, and on a function
  graph it spans the x-range of the view saved in the file.
- A formula may use any number of the construction, not only a slider: a
  length or distance (`Radius(c)`, `Distance(A, B)`), an area, an angle object
  (`Angle(A, B, C)`) or a checkbox (`If(b, x, -x)`); moving a point that such a
  number depends on moves the graph. A point with a measure among its
  coordinates, such as `(0, -Radius(c))`, is built too.
- An object that still cannot follow the numbers it mentions is reported in
  `command_diagnostics` (`parametric_dependency_frozen`,
  `expression_parse_error`) instead of freezing silently. A `Point(path, t)`
  whose computed position disagrees with the one saved in the file keeps the
  saved position.

### Security

- Formula text from a `.ggb` file is no longer evaluated as Python: function,
  conic, line and implicit-curve formulas are parsed with a restricted
  namespace, and text that is not a formula (dunders, quotes, attribute access)
  is refused. Before, a crafted file could run code when it was loaded.

## [1.7.8] - 2026-09-21

### Fixed

- A label placed in GeoGebra stays next to the same part of its element when
  the export draws the figure at another scale than the applet (a small preview
  canvas makes labels relatively larger). The offset was replayed wholly in
  font space — right for a point, which has no extent, but a label parked near
  a segment's endpoint drifted far past it. Now an applet-placed label is
  re-attached to the point of its element nearest to where the applet drew it
  (`label_anchor.nearest_point`): that point scales with the figure, only the
  remaining offset stays in font space, so the gap to the line survives any
  font size. A label inside a region (polygon, sector, the inside of a circle
  or an ellipse) is attached to its own spot of the region. At the applet's own
  scale placement is unchanged; points are unaffected.

## [1.7.7] - 2026-09-21

### Fixed

- A label placed in GeoGebra lands where the applet drew it, for every element
  type GeoGebra has a label rule for — segments, vectors, rays, polygons,
  circles, ellipses, arcs and sectors, not only points. GeoGebra starts each
  label from a per-type base point (a segment's midpoint plus 16 px along its
  normal, a polygon's vertex average, a point on a circle's upper-left arc, …)
  and adds the stored `labelOffset`; the renderer started every non-point label
  from its own generic spot, so a segment label sat on the middle of its line.
  The rules now live in one table (`animageo/label_anchor.py`, transcribed from
  GeoGebra's `Draw*` classes) and are checked against label ink measured on the
  live applet (`tests/fixtures/label_anchor_types.*`, ≤ 2 px). Lines keep their
  previous placement — GeoGebra puts a line label relative to the applet window
  border, which an export frame does not have — and angles keep their own logic.
- Circles and ellipses draw their label; they drew none at all.
- A label that becomes visible during an interval (its element or the label
  itself hidden at the interval's start keyframe) appears already at its
  auto-placed position instead of at the unplaced default for the whole
  interval.
- Keyframe label snapshots run only with auto-placement enabled
  (`overlay.label_placement.enabled`). With it off they still ran whenever
  `keyframe_snapshots` was set and overrode hand-placed label offsets.
- With snapshots on, they own every label position: a keyframe's own
  `label_offset_px` style track no longer fights the snapshot interpolators, and
  a label first placed at a later keyframe gets the snapshot's anchor and
  auto-placed flag, so its offset is read in the solver's convention.
- `apply_keyframes_at` (single-frame preview) places labels from the same
  keyframe snapshots as playback, computing only its interval's two.

## [1.7.6] - 2026-09-21

### Fixed

- An element that is undefined in the loaded `.ggb` and becomes defined later
  (during an animation, or after a DSL/value change) now draws on its own layer.
  GeoGebra saves such an element with `NaN` coordinates — e.g. an intersection
  with a circle that does not exist in the saved state — and the parser created
  it without data, so it never received the defaults its type carries
  (`z_index`, label defaults). Once a rebuild defined it, it rendered on the fill
  tier: a point under the segments drawn through it. The first build now seeds
  the missing type defaults as intrinsic (non-explicit) style keys; values
  written while the element was undefined are kept.

## [1.7.5] - 2026-09-21

### Fixed

- The `grow` / `shrink` enter–exit effects keep a labelled element in place.
  Element mobjects are `VGroup([geometry…, label])`, and the effect scaled the
  whole group about its bounding-box centre, which sits between a point and its
  label: the dot started off-position and slid into place while growing, and the
  label shrank to nothing with it. The geometry now scales about its own centre,
  and the label stays where it stands and fades instead.

## [1.7.4] - 2026-09-05

### Fixed

- A point on a path whose path is written inline keeps the position GeoGebra
  saved for it. `Point(Circle(A, 1/2))` — a path that was never given a name of
  its own — was looked up under its raw expression string, which resolves to
  nothing. The point was then treated as an ordinary command output: its
  serialized `<coords>` were skipped and no path parameter was derived, so it
  landed at the arbitrary angle `point_c` falls back on when no parameter is
  given (a random value in `[0, 1)` radians). Every load placed such a point
  somewhere else, and the geometry built on it came out rotated by a different
  amount each render. Named paths (`Point(c)`) were never affected.

## [1.7.3] - 2026-08-31

### Fixed

- A degree suffix on a numeric GeoGebra variable (for example `K°` in a
  `Rotate` command) is parsed as an angle value rather than as part of an
  object name. This completes the non-identifier handling introduced in 1.7.2
  without breaking compound angle expressions.

## [1.7.2] - 2026-08-31

### Fixed

- GeoGebra labels containing non-identifier suffixes such as the degree sign
  (for example `K°`) are normalized consistently in element names and
  expressions. They no longer leak invalid characters into generated Python
  DSL or make thumbnail/export rendering fail.

## [1.7.1] - 2026-08-17

### Changed

- `docs/styles.md`: new §16 "Sizing & proportions" — the calibrated ratio
  system between size families (line width / point size / font / angle
  radius), canvas-scaling rules, the `content.prominence` dial and
  `decoration_scale_source` modes, and density adjustments for dense/sparse
  figures.
- `AI_USAGE_PROMPT.md`: principles-first revision — a new §0 "Working
  principles" (ten distilled rules the rest of the guide instantiates), a
  sizing-principles block in §7 (ratios, framing-vs-style diagnosis,
  `prominence`), compressed worked examples (§6 recipes, §11 sketch), and a
  known-limit note on angle value labels after motion. Validated end-to-end
  by context-free external-agent runs (codex gpt-5.6-sol / gpt-5.5,
  DeepSeek v4-pro chat API): 9/9 tasks produced correct figures/animations
  with the shipped guide, plus a re-validation run against the revised one.
- `AI_USAGE_PROMPT.md`: two fixes driven by a 10-case gallery re-validation —
  §4 warns that unbounded curves (parabola/hyperbola/function/`Line`) break
  `fitView` (the semantic core collapses to a few pixels) and prescribes an
  explicit viewport or extent points; §9 adds mandatory numeric frame checks
  for agents that cannot view images (a `to_px` mapping from
  `scene.style.export`, on-canvas margins, minimum pixel distance between
  key points, per-axis span share), with a matching troubleshooting row.

## [1.7.0] - 2026-08-11

### Changed

- Public-release documentation and packaging overhaul: internal working
  materials removed from the repository, core docs translated to English,
  packaged style presets (`style='default'`, `book_*`) resolvable by bare
  name, PyPI project URLs, `py.typed`, CI and GitHub Pages workflows, and
  corrected Apache-2.0 metadata for the source-distributed web packages.
- The declared Python floor is now 3.11, matching the mandatory
  `manim>=0.20.1` dependency. The previous `>=3.10` metadata described an
  installation that pip could not resolve.

### Fixed

- The CLI accepts packaged style names such as `--style default` and no longer
  writes `<construction>_stubs.pyi` beside input files during one-shot exports.
- Auto-placement now treats collision clearance as a hard constraint when
  `respect_current_position` is enabled. If a manual GeoGebra offset lies on
  geometry or another label, the solver preserves its side as a preference
  but moves it to the nearest reachable clear position instead of pinning or
  recompacting it back onto the obstacle.

## [1.6.5] - 2026-08-11

### Fixed

- **Manual GGB label offsets now reproduce the applet's label positions.**
  GeoGebra draws a point label with
  its left edge on the baseline at `(x + 4, y − 2·pointSize) + labelOffset`
  screen px — the stored offset is relative to that up-right base. The
  renderer instead anchored the label by the style anchor (web styles: `BC`,
  bottom-center) at the bare point centre plus an empirical `0.25·font`
  lift, leaving every hand-aligned label ~9 px left and 6.5 px below its
  applet position. Imported, non-auto-placed point labels without an explicit
  element/overlay/defaults `label_anchor` now take a GGB-faithful path: base
  `(4, 2·pointSize_raw)/ptUnit_ggb`, left-edge/baseline anchoring with a
  per-label baseline-depth correction (measured against a `.` probe glyph in
  the same LaTeX run, cached), no descender fudge, and the aesthetic
  `rendering.label_anchor` is bypassed. A label never dragged in GGB now
  also sits up-right of its point like the applet, instead of centred above
  it. Auto-placed labels and non-GGB scenes are unchanged.
  Known follow-up: the TikZ/JSXGraph exporters still use the old label
  semantics for these labels.

- **Manual labels keep their visual gap to the point when the font size
  changes (size-invariant anchoring).** GGB anchors a label at its
  left/baseline corner, so at a non-native font size the glyphs grow up-right —
  TOWARD the point for a label dragged left/below (В at 48px font swallowed
  its point entirely). A manual label is now anchored by the PROJECTION of
  its point onto the label's native (applet-size) bbox: the box's nearest
  face/corner is pinned, so the gap is preserved exactly for every direction
  around the point, and the label grows away from it. The projection onto a
  convex box is 1-Lipschitz, so the anchor is a continuous function of the
  offset — an animated offset (even one passing straight through the point)
  moves the label without jumps, with no sector quantisation or hysteresis.
  At the native font the scheme reduces to the exact applet placement, so
  GGB fidelity is untouched. Guarded by an all-8-directions gap test and a
  two-resolution continuity test (halving the animation step must halve the
  largest per-step movement — a genuine jump would not shrink).

- **Manual offsets keep their proportion to the glyphs at any render
  density.** In GGB both the label glyphs and the labelOffset are screen px,
  so their ratio survives any zoom. The GGB-faithful path initially divided
  offsets by ``ptUnit_ggb`` (figure space) while the font divides by
  ``ptUnit_style`` (reference-canvas px): at low reference density (e.g. a
  preview canvas fitting an 1160px view into 480px) offsets
  shrank ×2.4 while glyphs did not, and labels sat on their points. Manual
  offsets (and the GGB base) now divide by ``ptUnit_style`` — the same pixel
  space as the font, matching how every other decoration px is imported.

- **Auto-placement respects the manual side of a point label** (TZ §5.3).
  Three defects made a hand-placed label end up on the opposite side of its
  point when auto-placement was on:
  - an **arc/sector registered its FULL circle as an obstacle** («treat as
    full circle for simplicity» — and `Arc`/`CircleSector` subclass `Circle`,
    so the dedicated branch was unreachable): the phantom part of the circle
    blocked visibly-empty space, and the solid-circle rescue kicked labels
    across. Arcs now register as a polyline over their actual angular span
    (sectors also add their two radii edges);
  - **re-runs lost the user's intent**: the second placement pass (the web
    loads a scene twice for its rendered-bounds auto-config) saw only the
    first pass's `_auto_placed` offsets and re-solved from scratch. The
    respect pass now recovers the original applet offset from `ggb_raw`, so
    placement is idempotent;
  - **`_recompact_pass` rotated respected labels** up to its 40° cone while
    pulling them in. Labels pinned to a manual position now compact
    radially only.
  Plus: the sector-inference model now includes the GGB base
  `(4, 2·pointSize)` for substantive imported offsets (matches the part-1
  renderer), and gap-centring keeps the USER'S direction when the free gap
  exceeds 270° (an arc terminus / near-endpoint has no meaningful "middle";
  240°-corner centring — scene4 — is unchanged). Side effect: the
  point→label gap at zero distance is now near-uniform (spread 6 px → 2 px,
  TZ §6.4). Remaining §5.1 nuance: a descender's tail (Д, Щ) still counts
  into the bbox when a label sits North of its point.

## [1.6.4] - 2026-07-28

### Fixed

- **GIF export no longer scrambles colours (yellow/green artifacts).** manim
  0.19–0.21 builds GIFs through a `palettegen`/`paletteuse` filter graph —
  pal8 frames carrying an adaptive 256-colour palette — but declares the
  output stream as `pix_fmt "rgb8"`, a *fixed* 3-3-2 RGB grid, so the
  adaptive palette was discarded at encode time: dark blue rendered as pure
  yellow, fills broke into green/yellow dithered patches.
  `render_config.install_gif_palette_fix()` (installed automatically by
  `AnimaGeoScene.__init__`) wraps `SceneFileWriter.combine_files` so gif
  output streams keep `pal8`. Measured on a real animated scene vs the MP4
  render: mean per-pixel error 6.0 → 0.54 (of 255), p99 85 → 2, ~40 000
  hue-shifted pixels per frame → ~0, file size ~4× smaller. Transparent GIFs
  (already pal8) and all non-GIF renders are byte-unchanged; the wrap is a
  no-op on manim versions that stop assigning `rgb8`.

## [1.6.3] - 2026-07-25

### Fixed

- **Cyrillic labels no longer break rendering.** Two root causes fixed (see
  `docs/gotchas.md`):
  - `create_label` passed `tex_template=RusTex` via `.set(...)` **after** the
    `Tex` constructor, so the label was actually compiled under manim's stock
    (non-Cyrillic) template. Any visible Cyrillic label (e.g. a point named `Б`)
    raised `LaTeX Error: Unicode character … not set up` and the whole element
    (marker + label) was dropped. `tex_template` is now passed to the
    constructor, and a Cyrillic-capable template (`RusTex`) is installed as the
    global default once per scene via `ui.install_cyrillic_tex_template()`
    (`config["tex_template"]`, not `set_default` — no partialmethod recursion
    leak).
  - **Cyrillic in math mode compiled to nothing.** `$Б$` under `T2A` produced
    an empty box (the math alphabet has no Cyrillic glyphs); `$Б_1$` drew a lone
    `1`, and text like `$БВ$` lost a chunk. Cyrillic runs inside `$…$` are now
    moved to text mode via `geo.lib_elements.textify_cyrillic`
    (`$Б$` → `$\text{Б}$`, braced under sub/superscripts), applied in
    `correctedLabel`, `_render_text`, `ShowText`, and the TikZ exporter.
- **Label-compile failures degrade gracefully.** `ui._compile_label_tex` now
  falls back LaTeX → escaped plain-text → no-label instead of dropping the whole
  element; `label_placement._measure_label_bbox` estimates the bbox when a label
  can't be typeset, so auto-placement never aborts the render.

### Notes

- Latin/Greek/math labels are byte-for-byte unchanged. Labels with `\frac`,
  `\angle`, `\triangle`, etc. now typeset under `RusTex` (as free texts and
  value labels already did), fixing a small bbox mismatch with auto-placement.
- JSXGraph export is unaffected (MathJax renders math-mode Cyrillic natively).

## [1.6.2] - 2026-07-14

### Added

- **Native element prominence** (`content.prominence`) — a single decoration-size
  multiplier applied at render time. The layout, crop and label placement are
  computed at nominal prominence (1.0) and stay unaffected; prominence only
  scales the density that decoration sizes (points/strokes/labels/markers) are
  resolved against. Enables a prominence ("decoration size") UI control that never re-frames the drawing.
- **Frame-independent decoration density** (`content.decoration_scale_source`):
  - `frame` (default) — `ptUnit_style` tracks the actual export crop; `fitView`
    relies on this for two-pass convergence.
  - `reference` — re-base `rendered_bounds` density on the style reference over
    the full source view, so decoration prominence stays constant across framing choices.
  - `output` — anchor decoration size to the geometry's export zoom, so
    point/stroke/label pixels are a fixed output size set only by prominence;
    reframing or resizing the view rescales geometry alone.
  - `ggb` — GeoGebra-like: decorations keep their relative applet size and
    scale uniformly with the output canvas (not with the crop);
    `decoration_px = authored_px × (output_width / ggb_view_width) × prominence`.
- **Label-excluding crop** (`content.label_bounds='exclude'`) for
  `rendered_bounds` — crop to the geometry only, ignoring outward-placed labels.
  Default `reserve` keeps edge labels from clipping (unchanged behaviour).

### Fixed

- `apply_ggb_font_size` now `setdefault`s the global GeoGebra font onto imported
  elements instead of overwriting each element's faithful per-element font, so
  label size no longer flips with the `content.source` framing mode.

All additions are opt-in; library defaults (`fitView`, `frame`/`reference`) are
unchanged. Full suite: 1924 passed, 2 skipped.

## [1.6.1] - 2026-07-07

### Added

- `content.bounds` for `source: "rendered_bounds"` exports, allowing callers to
  provide an explicit source-pixel crop rectangle without re-measuring mobjects.
- Free GeoGebra text objects are now independent inputs in construction
  summaries/keyframes and JSXGraph specs; their positions can be animated and
  restored through the web runtime state bridge.
- Archived label-placement feedback comparison fixtures for regression work.

### Fixed

- GeoGebra `pointStyle` codes `4` and `5` now import as a rotated diamond
  (`point_shape: "diamond"`) instead of an unrotated square, matching
  GeoGebra's `POINT_STYLE_FILLED_DIAMOND` / `POINT_STYLE_EMPTY_DIAMOND`.
- `addAllGeometry()` now includes text elements in the render pass.

## [1.6.0] - 2026-07-06

### Added

- Public keyframe animation reference (`docs/keyframes.md`) and updated
  README/API/quickstart/export documentation for the v2 timeline format:
  style tracks, absolute visibility maps with entrance/exit effects, full
  easing set, dependency-order construction reveal, camera keyframes,
  emphasis events, and static playhead previews.

- New GeoGebra-compatible commands: `Tangent(line, conic)` / `Tangent(P, func)`
  / `Tangent(c1, c2)` (tangents parallel to a line; tangent to `y=f(x)` at
  `x(P)`; common tangents of two circles), `Trilinear(A, B, C, x, y, z)`,
  `Dilate(obj, k, O)` (homothety), `ClosestPoint(path, P)`, `Slope(line)`, and
  the vector helpers `Direction(line)`, `UnitVector(v)`,
  `PerpendicularVector(v)`, `Dot(u, v)`, `Cross(u, v)`.

- Keyframe easing grew from 5 to the full 17-name set (`smootherstep`, sine
  in/out/in_out, cubic in/out/in_out, `rush_into`/`rush_from`,
  `ease_out_back`, `ease_out_elastic`, `ease_out_bounce`), a lossless port of
  the web frontend's `applyEasingValue` — the same `"easing"` name renders
  identically in the web preview and the exported video.
- `AnimaGeoScene.get_element_states()` — a read-only per-element snapshot
  `{name: {type, visible, style}}` (every non-axis element's type, current
  visibility, and resolved animatable style values), symmetric to
  `get_independent_elements()`, for the web keyframe-state inspector and
  diffs.
- Keyframes v2 (`"version": 2`): per-keyframe `styles` maps animate element
  styles between keyframes — colors (Oklab-interpolated; `rendering.
  color_interpolation: "srgb"` opt-out), opacities, pixel sizes,
  `label_offset_px`, discrete props (snap at mid-transition), `null` = revert
  to pre-animation style. Styles may target any element. v1 keyframe JSON
  still plays byte-identical but is deprecated (DeprecationWarning).
- `updateGeoElements` now carries `z_index` through `become()` so z-order
  changes take effect without a remove/add cycle.
- Keyframes v2: per-keyframe `visible` maps (absolute `{name: bool}`; `show`/
  `hide` arrays are v2 sugar that fold into it) animate element
  appearance/disappearance with entrance/exit effects — enter: `fade`
  (default), `none`, `create` (progressive stroke draw), `grow` (scale from
  center); exit: `fade` (default), `none`, `uncreate`, `shrink`. Effects are
  set per-keyframe via `enter`/`exit` maps (`{name: {effect, duration, at}}`
  or a bare effect string), with optional top-level `defaults` for
  `easing`/`enter`/`exit`.
- Keyframes v2 plays show/hide at exact interval duration — the legacy extra
  0.4s injected per show/hide batch in v1 is dropped. v1 keeps the injected
  0.4s (unchanged, deprecated).
- `AnimaGeoScene.reveal_construction(lag, duration, effect, play)` — a macro
  that stages a dependency-ordered, staggered reveal of the whole
  construction, picking a sensible per-type entrance effect (points fade,
  lines/circles/curves `create`, text/labels `write`) unless a single
  `effect` is forced; returns the generated v2 keyframes and plays them
  unless `play=False`.
- `label_text` is now an animatable style key in keyframes v2 `styles` —
  a discrete swap at mid-transition (like `label_visible`), not a
  cross-fade or glyph-by-glyph morph.
- `write` entrance effect: progressive glyph reveal for text/labels, usable
  per-keyframe (`enter: {name: "write"}`) and in top-level `defaults.enter`.
- Keyframe `keyframe_snapshots` label-placement pre-pass is now style-aware:
  it applies each keyframe's `styles` (font/arc size, `label_visible`, …)
  before measuring label bboxes, so label layouts stay correct for keyframes
  that animate those properties.
- Keyframes v2: `"@camera"` reserved pseudo-element in `values` animates the
  viewport (`{"center": [x, y], "width": w}`) — a cinematic pan/zoom of
  `camera.frame` where geometry and pixel-sized decorations scale together
  with the zoom, unlike GeoGebra's pixel-invariant `ZoomIn`.
- `AnimaGeoScene.apply_keyframes_at(keyframes_data, t)` — statically places
  the scene at playhead time `t` (no animation), for a single-frame preview
  (e.g. followed by `exportSVG`). Idempotent.
- Keyframes v2: per-keyframe `"events"` play one-shot, self-restoring
  emphasis on one or more targets — `indicate` (scale+colour pulse),
  `flash` (radial flash lines), `circumscribe` (temporary box around the
  target). Each event is `{effect, targets, at, duration, color?, scale?}`,
  timed within the keyframe interval; the scene returns to its prior state
  once the event completes. `passing_flash` is not available yet.

### Changed

- **Background resolution now honours the GeoGebra background as an opt-in
  secondary source.** Priority: explicit style background → parsed GeoGebra
  `<bgColor>` → white. Clearing a style's background (no concrete
  `presets.color.background` / `rendering.background`) lets the construction's
  own GeoGebra background show through instead of forcing white. The effective
  colour is mirrored into `presets.color.background` so fills follow it.

### Fixed

- GeoGebra function expressions are now imported when the `<expression>` omits
  `type="function"` but the companion `<element>` carries it. Function
  expressions may reference numeric sliders/angles/booleans from the same
  construction; those parameters are substituted before sampling.
- GeoGebra `If(...)` function expressions produced by the XML converter now
  parse as SymPy `Piecewise`, matching the existing `If[...]` support and
  preventing piecewise functions from failing during rendering/export.

## [1.5.0] - 2026-07-04

### Changed

- **Relicensed MIT → Apache-2.0** as part of the initial public source release
  (`LICENSE` + `NOTICE`; `pyproject.toml` `license = "Apache-2.0"`). All
  releases from 1.5.0 on are Apache-2.0; 1.0.0–1.4.6 were published under MIT.

### Added

- **First-class GeoGebra text objects across the whole pipeline** — parse,
  render (SVG/MP4), and export (TikZ, JSXGraph). Supports static text, LaTeX
  text, and dynamic text that resolves live values (`Point → (x, y)`,
  `Polygon → area`, `Segment → length`, numbers/angles/booleans with
  trailing-zero stripping). Previously LaTeX text was dropped and plain text
  was unrenderable.
  - `Text` element with position/anchor and `is_latex`; manim-free value
    formatting shared by the renderer and exporters.
  - GGB parser splits string-literal expressions into literal/object segments,
    with `<startPoint>` anchoring, `<isLaTeX>`, `<font>`, and kernel decimals.
  - `_render_text` (top-left anchor, live dynamic resolution), TikZ `\node`,
    and a JSXGraph text creator + `animageo-board/v1` spec element.

## [1.4.6] - 2026-07-04

### Changed

- Updated the packaged AI usage guide with stronger autonomous-animation
  defaults: prefer native AnimaGeo marks over manual Manim overlays, reveal
  polygons as single drawable objects when that is the intended construction,
  enable automatic label placement for labeled staged animations, and verify
  label placement before the first motion frame.

### Fixed

- **`autoPlaceLabels(dynamic=True)` now synchronizes labels during visibility
  transitions.** `Show`/`playShow`, `Hide`/`playHide`, and
  `setVisible(update=True)` recompute the current visible label layout and seed
  the dynamic tracker before the next mobject/render frame, so staged labels
  appear in solved positions immediately instead of correcting only when the
  first `addUpdater`/`updateVar` animation starts.
- **Indexed conic intersections now use GeoGebra-style known-point ordering.**
  `Intersect(conic, line, 2)` and related indexed conic intersections now share
  the same known-point ordering contract previously applied to circle
  intersections, avoiding selection of the already-known point when GeoGebra's
  second intersection is requested.

## [1.4.5] - 2026-07-03

### Added

- **AI agent usage guide shipped in the package** (`animageo/AI_USAGE_PROMPT.md`,
  rewritten as a self-sufficient reference). Written for an AI agent with zero
  prior knowledge of animageo: environment setup, canonical static-SVG and
  MP4-animation script skeletons, the two-pass `fit_view` viewport recipe for
  DSL-built scenes, verified DSL factory signatures, construction-correctness
  rules, marks/labels/value-labels, style JSON, staged reveal + animated
  variables + keyframes, a visual verification protocol, and a troubleshooting
  table. Validated end-to-end by independent context-free AI agents (six
  scenarios: nine-point circle animation, incircle figure, parabola definition
  animation, tangents from external point, parallelogram diagonals, inscribed
  angle theorem). The wheel now includes `animageo/*.md` (MANIFEST.in +
  package-data).
- `animageo --ai-guide` / `python -m animageo --ai-guide` — print the packaged
  AI usage guide and exit (no `.ggb` argument needed); README gained an
  "AI agent usage" section pointing agents at it.
- **`AnimaGeoScene.fitView(width, height, *, padding=40, style=None,
  passes=2)`** — canonical framing for DSL-built scenes (which have no
  meaningful default viewport). Measures the rendered bounds of the visible
  elements and configures the reference→content→export layout so the content
  fills the canvas with a uniform pixel margin; runs two
  `applyStyle(content='rendered_bounds')` + `updateAllGeometry()` passes (the
  first fixes the pixel-style scale, the second re-measures with correctly
  sized points/labels). Keeps the scene's current style when `style=` is
  omitted. Replaces the hand-rolled double-`applyStyle` recipe from the AI
  guide.

### Fixed

- **`Point(Polygon)` is now imported instead of dropped.** A GeoGebra point
  constrained to a polygon boundary had no dispatch (`point_P` was missing), so
  the point built as `None`, cascaded every dependent segment to
  `depends_on_unsupported`, and recorded a spurious `unsupported_signature`
  diagnostic (a hard failure under `--strict`). Added the `point_P` creator and
  taught the parser to recognise `Polygon` as a point host: the point is now
  materialised at its serialized coordinates (a fixed point — no perimeter
  `tparam` yet) so it renders and unblocks its segments. Also fixed a latent
  bug where the parser's point-element handler appended a duplicate `Element`
  instead of overwriting an already-created output.
- **Transparent GeoGebra arcs/sectors (`type="conicpart"`) no longer render
  filled.** `conicpart` was missing from the fill-import type list, so a
  `CircleArc` with `<objColor alpha="0">` never wrote `fill_opacity` into
  `ggb_style`; the resolver then fell back to the builtin `arc` default
  (`fill_opacity = 1`) and drew an opaque fill. `conicpart` is now honoured in
  both import paths (`ggb_parser` and `ggb_resolver`), so the arc's real alpha
  wins.
- `applyStyle(reference={'size': [w, h]})` — the documented list/tuple form of
  the reference size was silently ignored (only the
  `{'width': ..., 'height': ...}` dict form worked), so pixel styles resolved
  against a degenerate `ptUnit_style` and DSL-only scenes rendered with giant
  points/labels. Both forms now behave identically.
- Style validation no longer warns about underscore-prefixed top-level keys
  (`_comment` etc. are comments by convention — the shipped `builtin.json`
  itself uses one), and `applyStyle` logs a dict style's `name` instead of
  dumping the whole style dict into the INFO log.

## [1.4.4] - 2026-07-03

### Added

- **Points on conics, loci and function graphs are now fully animatable in
  keyframes.** A `tparam_point` on an ellipse/hyperbola/parabola/circle-as-conic,
  a locus, or a function graph can be driven through `play_keyframes` the same
  way circle/segment/line points already were. `get_independents()` reports the
  path type in the new `constraint` field (`circle`/`segment`/`ray`/`line`/
  `ellipse`/`hyperbola`/`parabola`/`locus`/`function`); ellipse and circle
  interpolate cyclically with 2π wrap (shortest arc), hyperbola carries a
  `(branch, t)` pair (branch snaps at t=0.5), everything else is linear.
- **Keyframe values for `tparam_point`s may be plain `[x, y]` coordinates** in
  addition to `{"tparam": ...}` — the library projects them onto the point's
  path via the new public API `Construction.tparam_from_coords(name, coords)`.
- `animageo/geo/tparam.py`: new module unifying point↔path-parameter math
  (`tparam_from_point_and_path` dispatcher, `get_tparam_from_point_and_function`
  for function graphs); the classic circle/line/segment/conic/locus helpers
  moved here from `ggb_parser`, which now re-exports them for compatibility.
- `point_F` command — a point constrained to a function graph; GGB `Point[f]`
  now imports with a `tparam`.

### Changed

- **Locus point parameter now uses nearest-segment projection** (with
  fractional position along the segment), matching GeoGebra's
  `GeoLocus.pointChanged` semantics, instead of snapping to the nearest sampled
  vertex.

### Fixed

- **RecursionError after ~1000 renders in one process (labels and points
  silently vanishing).** `applyStyle` (via `setStyle`) called
  `Text/MathTex/MarkupText.set_default(color=…)` on every invocation; manim's
  `set_default` wraps the
  current `__init__` in a new `functools.partialmethod` each time (nested
  partialmethods never flatten because the class attribute read returns the
  descriptor's compiled `_method` function), so the chain grew by one layer
  per render. Once it exceeded `sys.getrecursionlimit()`, every label
  construction raised `RecursionError`: per-element error recovery silently
  dropped points and labels, `autoPlaceLabels` crashed on Tex bbox
  measurement, and DecimalNumber-backed value labels failed too. The
  `set_default` calls are removed: the label render path always passes its
  colour explicitly (`col_label`), and `ShowText` now receives explicit
  colours too. `setStyle` no longer mutates any global manim class state,
  which also makes concurrent renders in threads safe from racing on
  `MathTex.__init__`.
- **Cyclic GGB macros no longer crash `loadGGB` with RecursionError.**
  `expand_macros_in_construction` recursed once per expansion pass with no
  bound, so a `geogebra_macro.xml` whose macro body calls itself (directly
  or mutually) blew the stack after ~1000 passes. Expansion now stops after
  32 passes with a warning; the unexpanded calls surface through the
  existing unsupported-command diagnostics.
- **RecursionError render failures now log a root-cause hint.** A
  `RecursionError` caught by the per-element recovery in `CreateMObject` is
  process-wide state corruption, not an element defect; the warning now says
  so instead of reading like a per-element failure.

## [1.4.3] - 2026-06-30

### Fixed

- **Angle markers are now obstacles for automatic label placement.** A vertex
  point's label could be placed in the sector occupied by its angle marker (a
  right-angle square or arc), leaving the marker between the label and its
  point. The new opt-in `overlay.label_placement.angle_marker_obstacle` flag
  (default `false` → byte-identical GGB import) registers the *real* drawn
  marker at its rendered pixel radius as an obstacle (mirroring `_render_angle`
  via `_angle_drawn_sector` / `_angle_marker_obstacle_segments`, replacing the
  legacy coarse `0.3·min(arm)` arc) and excludes the marked wedge from the
  point-label direction resolvers (`_bisector_of_largest_gap`,
  `_bisector_of_gap_nearest`), so a GGB offset hint can no longer pin a label
  onto the marker. Enabled in the recommended label-placement preset.

## [1.4.2] - 2026-06-27

### Fixed

- **Stable Manim layer order during MP4 animation.** Equal z-index tiers now get
  a tiny construction-order tie-breaker before being passed to Manim. This keeps
  polygon stroke overlays and ordinary segments in the same relative order after
  `Polygon` objects are recreated via remove/add during `updateGeoElements()`.

### Documentation

- Documented the z-index tie-breaker and the `Polygon` remove/add layer-order
  contract in the style guide and gotchas.

## [1.4.1] - 2026-06-27

### Fixed

- **GeoGebra-style ordering for multi-output intersections.** Multi-output
  `Intersect(circle, ...)` now uses the same already-known-point ordering as
  indexed `Intersect(..., index=1/2)`, so `.ggb` imports keep GeoGebra's output
  label mapping when one intersection coincides with a point used to construct
  the input objects. This fixes dependent constructions such as circles through
  a named second intersection being built through the wrong point.

### Documentation

- Documented the public intersection-ordering contract: tuple-unpack order,
  indexed `Intersect(..., index=N)`, `.ggb` import, and export/JSXGraph paths
  must agree; `index` remains 1-based.

## [1.4.0] - 2026-06-23

### Added

- **Comprehensive automatic label placement** (`autoPlaceLabels()` /
  `compute_label_layout` / `apply_label_layout`). A deterministic greedy solver
  with continuous (non-octant) direction search, then a sequence of opt-in
  refinement passes, all configured under `overlay.label_placement`. Every flag
  defaults OFF so a bare GGB import stays byte-identical; enable the documented
  **recommended preset** (see `docs/styles.md`) for the validated layout. Key
  mechanisms:
  - **Visual-glyph-box reasoning** — a vertex label's sector is chosen from where
    its text actually renders (anchor corner + descender), not the raw offset
    vector, so it keeps the user's original part of the angle.
  - **Compaction + association (`compact_labels`, `overlap_tol_px`)** — pulls a
    label that overshot a dense node back next to its point, accepting a small
    clip of a SOLID line *incident to its own point* rather than a far
    displacement; never moves it past the Voronoi midpoint to another point
    (no false attachment). Dashed lines/circles and angle markers stay hard.
  - **Solid-circle rescue** — a label stuck on a solid circle is moved to the
    nearest clear spot (e.g. radially outward).
  - **Anti-hug** — a label clinging to a line in a *sparse* spot is nudged out
    for clearance, bounded by a small cap and the association limit.
  - **Point-on-circle radial placement** — a point on a solid circle takes the
    symmetric radially-outward direction.
  - **Region-aware cluster consistency** — a collinear row/column of free points
    aligns to one side, with blocked members nudged out so the run reads uniform.
  - **Contrast-aware label colour**, **viewport clamp**, **declutter**,
    **dashed-vs-solid overlap weighting**, and **per-frame / keyframe dynamic
    trackers** (EMA + anchor hysteresis) for animation.
  - Obstacles are culled to each label's reach, keeping dense scenes fast.
- **Leader lines (P2-A, opt-in, `label_overflow: "leader"`)** — a genuinely
  stuck POINT label is displaced to a free spot with a thin connector, rendered
  in SVG/manim, TikZ and the eval-free JSXGraph spec. Default `"overplot"` (off).
- **Label-name canonicalization** — primed names (`U'''`) recovered from the GGB
  `name_mapping` for display.

### Notes

- The auto-placement passes are static-layout only and do not change default
  (un-`enabled`) GGB import. Known limit: two *equal adjacent* angles still get
  ambiguous value labels (both show the same measure).

## [1.3.4] - 2026-06-19

### Fixed

- **`content.padding` is now a uniform canvas-edge margin**, not a source-crop
  inset. It previously expanded the `rendered_bounds` source view (an inward
  crop margin that scaled the whole figure in source px and did nothing for
  other sources). Now it fits the content into the export canvas reduced by
  `padding` on every side and insets it by `padding` — an exact margin in
  output pixels, applied at the reference→export stage for all content sources.
  `rendered_bounds` crops tight again. Exposed to UIs as a padding control.

## [1.3.3] - 2026-06-18

### Fixed

- **Angle labels no longer fly far off very small angles.** The narrow-angle
  clearance in `compute_angle_label_center` pushed the label out by
  `clearance / sin(half_angle)`, which blows up as the angle → 0 — so a
  value-label on a shrinking angle (e.g. during an animation) drifted far from
  the marker. The push is now capped at `base_dist * 2.5`
  (`ANGLE_LABEL_NARROW_MAX_FACTOR`), keeping the label a reasonable distance
  from the vertex (it may then slightly overlap the near-parallel sides, which
  is preferable to flying away). Wide angles are unchanged.

## [1.3.2] - 2026-06-18

### Fixed

- **Right-angle labels no longer drift away from their marker during
  auto-placement.** `compute_label_layout` targeted a right angle's label at the
  non-right arc radius (`arc_size_px`), while the square right-angle marker is
  sized from `right_angle_size_px`. When those differed (or auto-radius enlarged
  the arc), the label floated out to the phantom arc distance, detached from the
  smaller square. The label target now follows the actual square marker's outer
  corner (`right_angle_size_px`). No change when
  `right_angle_size_px == arc_size_px`.

### Added

- **`fill: "stroke"` — fill follows the element's own outline colour.** The style
  resolver now treats the literal fill value `"stroke"` as "use this element's
  resolved stroke colour", so a shape can be filled with a translucent tint of its
  own border (opacity set separately) rather than a fixed palette slot — e.g. a
  blue-outlined polygon gets a blue wash, not a reddish `accent_light`. Resolved
  centrally in the style resolver, so the manim renderer and the TikZ/JSXGraph
  exporters stay consistent. Explicit/literal fill colours are unaffected.

## [1.3.1] - 2026-06-13

### Fixed

- **`rendered_bounds` no longer clips auto-placed edge/corner labels.** When
  `content.source="rendered_bounds"` (the tight fit-to-content crop) was combined
  with label auto-placement (`overlay.label_placement.enabled`), labels of points
  at the extreme edges of the figure were clipped off the export canvas. The crop
  was measured inside `applyStyle` *before* `autoPlaceLabels()` shifted labels
  outward, so the frozen canvas had no room for them. `applyStyle` now re-fits the
  rendered-bounds crop *after* placement (a second measurement pass that picks up
  the placed offsets), so the canvas always contains the labels. Other content
  sources (`ggb_view`, `source_view`) and placement-disabled styles are unchanged.

## [1.3.0] - 2026-06-01

### Added

- **Fast value labels (DecimalNumber-backed).** Labels that display a changing
  numeric value (`label_mode` `value`/`label_value`: angle measure, segment
  length, vector norm, circle radius, polygon area, measure) now animate via a
  new `ui.ValueLabel` (manim `DecimalNumber` with cached digit glyphs) instead
  of recompiling a `Tex` every frame — ~80× faster per value label (~130–280 ms
  of LaTeX per frame → ~2 ms). `labels.resolve_label_spec()` exposes the
  structured prefix/value/suffix; `ValueLabel` is also exported from the package
  for hand-built live read-outs. Static SVG/PDF/TikZ export keeps the `Tex` path
  (trailing-zero stripping, byte-identical output); the fast path engages only
  while animating (`play_keyframes`, `addUpdater`/`animating`). Master switch
  `rendering.fast_value_labels` (default `true`).
- **Framework-agnostic web integration** for controllable, movable geometry
  figures — embeddable in any web project (React/Vue/Svelte/vanilla/no-build),
  not just a standalone HTML page.
  - **Declarative board spec** `exportJSXGraph(output="spec")` →
    `animageo-board/v1`: eval-free structured JSON (elements with semantic kind +
    engine render-instruction + structured parents; an interactive-input schema;
    coverage). No JS strings. JSON Schema shipped in the wheel at
    `animageo/exporters/jsxgraph/board.schema.json` and loadable via
    `animageo.exporters.jsxgraph.load_schema()`; real exports are validated
    against it in the test suite. CLI: `-o board.json --format jsxgraph`.
  - `Construction.get_independents()` now surfaces optional slider `min`/`max`/
    `step` (from a var's style), feeding the spec's input schema.
  - **`web/runtime`** (`@animageo/runtime`): headless `createBoard(spec,
    container, opts) -> BoardHandle` with construction-relative **signals**
    (`ready`/`change`/`commit`/`viewchange`/`error`) and **actions**
    (`getState`/`setState`/`setValue`/`reset`/…). JSXGraph is injected (peer
    dep); no globals; multi-instance safe.
  - **`web/web-component`** (`<animageo-board>`): the zero-framework primitive —
    signals as `CustomEvent`s, actions as element methods.
  - **`web/adapters/`**: thin React / Vue / Svelte / vanilla templates.
  - Tests: `tests/test_jsxgraph_spec.py` (Python) + `node --test` in each web
    package, including a cross-language contract test against real exported specs.
  - Verified end-to-end with a real headless-Chrome smoke against live JSXGraph
    (`web/runtime/scripts/browser-smoke/run.mjs`): a real exported spec builds,
    `setState` moves a point, `change`/`commit` fire on real drag events, and the
    SVG renders.

- **TikZ export** (`scene.exportTikZ(...)`): comprehensive, semantic TikZ output
  for inclusion in LaTeX documents — the TikZ counterpart of `exportSVG`. Emits
  native primitives (`\draw circle`/`ellipse`/`(a)--(b)`/`arc`/`[->]`), real
  LaTeX `\node` labels, and `\draw plot coordinates` for sampled curves
  (parabola/hyperbola/function/implicit/locus). All drawable types are covered,
  reading the same style resolver as the renderer (GGB import → overlay →
  explicit `elem.style`): colours (interned into `\definecolor`), opacities,
  dash patterns, line caps, tick marks, angle-arc auto-sizing, point shapes and
  z-order. Coordinates are math units; the picture's `x=/y=` unit reproduces the
  SVG physical size while markers/widths/fonts use absolute `pt`.
  - Snippet output by default (for `\input{}`); `standalone=True` wraps a
    compilable `\documentclass{standalone}` document with a Cyrillic-ready
    preamble.
  - CLI: `-o foo.tex` (format inferred), `--format tikz`, `--standalone`.
  - New package `animageo/exporters/tikz/`; docs in `docs/tikz_export.md`.
  - Verified end-to-end: every drawable type and every `TikZOptions` setting are
    covered in `tests/test_tikz_export.py`, including `pdflatex` compile smoke
    tests (skipped when no LaTeX toolchain is available).

- **PDF / EPS export** (`scene.exportPDF(...)`, `scene.exportEPS(...)`): vector
  output on the existing Cairo path (the same mobject walk as `exportSVG`).
  `dpi` (default 96, matching the TikZ exporter) controls the physical page
  size; the figure stays vector and rescales via `\includegraphics[width=...]`.
  EPS warns once when the scene has semi-transparent fills/strokes (EPS has no
  transparency — cairo flattens them; PDF/SVG preserve opacity).
  - CLI: `-o foo.pdf` / `-o foo.eps` (format inferred) or `--format pdf|eps`,
    with `--dpi`.
  - Internals: `parsers/svg_parser._get_cairo_context(surface=…, dpi=…)` now
    builds SVG/PDF/PS/EPS cairo surfaces; `exportSVG/PDF/EPS` share
    `_export_cairo`. Tests in `tests/test_pdf_eps_export.py`.

- **Animation containers GIF / WebM / MOV** (in addition to MP4) via the manim
  renderer. `animageo.configure_render(format=…, fps=…, transparent=…)` selects
  the container before a render.
  - CLI render track: `--format png|gif|mp4|webm|mov` (inferred from `-o`),
    `--keyframes file.json` to animate, plus `--fps` / `--transparent` /
    `--quality {l,m,h,p,k}`. The produced file is moved to the requested `-o`
    path.
  - CLI now propagates `PYTHONPATH` to the `manim` subprocess so the generated
    driver imports `animageo` when running from a source checkout (not only when
    pip-installed). Tests in `tests/test_render_config.py`,
    `tests/test_cli_main.py`.

- **Interactive JSXGraph export (Phase 1)** (`scene.exportJSXGraph(...)`): a
  live, draggable construction in the browser. Unlike the SVG/PDF/TikZ
  exporters, which serialise a rendered frame, this *transpiles the construction
  graph*: free points → draggable points, points-on-curves → gliders, numbers →
  sliders, booleans → checkboxes, and derived elements are created in terms of
  their parents so JSXGraph recomputes them live on drag.
  - Live creators: midpoint/center, segment, line (+parallel), ray, vector,
    circle (center+point / +radius / +slider-driven radius), semicircle,
    **polygon** (named edges bound to `poly.borders[i]`, so the shape and
    everything built on its edges tracks drags), perpendicular,
    perpendicular-bisector (composite), angular bisector, angle, **ellipse /
    hyperbola / parabola / conic (5-point)**, reflection/mirror, and
    intersection (indexed; *smart* — live only when both parents are line/conic
    objects, otherwise placed at the computed coordinates).
  - Everything else is **drawn statically**: functions, implicit curves,
    conics-by-expression, arcs, sectors and loci are sampled into JSXGraph
    `curve` elements (level-0 directly-defined curves are emitted before their
    dependents). Only genuinely-empty (`None`) outputs are skipped; a
    **coverage report** lists live vs static (logged at INFO).
  - Verified in a real browser (headless Chrome) on `ex_general.ggb`
    (17 live / 0 static) and `func5.ggb` (conics/functions/implicit all drawn):
    renders, MathJax labels typeset, no JS errors, dragging a free point
    recomputes dependents live.
  - Live **transforms**: `rotate` / `translate` of points and of segments /
    lines / circles / vectors / polygons via a JSXGraph `transform` object
    (dragging the source moves the image). Live **Tier-V numeric values**: a
    derived number feeding a creator — e.g. `Circle(M, Distance(A,B))` — becomes
    a live JS function (`distance`/`length`/`radius` +
    `add/sub/mult/div/pow/abs/sqrt/sin/cos/tan`). `tangent`-from-a-point is
    drawn statically (single-output / branch-ambiguity — see the plan doc).
  - Output flavours: `html` (default), `js`, `json`, and `moodle`
    (`<jsxgraph>` block for the filter_jsxgraph plugin, best-effort).
  - Output `html` (self-contained, default — CDN JSXGraph `1.10.1` + MathJax 3
    labels), `js` (board fragment), or `json` (board spec).
  - CLI: `-o foo.html` (format inferred) or `--format jsxgraph`.
  - **Visibility fidelity:** hidden elements are emitted with `visible: false`
    (kept in the board so visible dependents still recompute on drag) instead
    of being drawn — mirrors a hidden GeoGebra object still participating in the
    construction.
  - **Angle orientation fidelity:** a 3-point `Angle` now honours GeoGebra's
    reflex/non-reflex setting by emitting the dedicated `reflexangle` /
    `nonreflexangle` element (keyed off the resolved `angle_range`, same as the
    SVG renderer) instead of the plain `angle`, which always sweeps CCW
    `p1`→`p3` and so could draw the wrong side of the plane.
  - **Board chrome from the scene:** background colour, axes and grid
    show/hide, per-axis visibility, and axes/grid colours are now imported from
    the GeoGebra view (`bgColor` / `showAxes` / `showGrid` / `axesColor` /
    `gridColor`) instead of being hard-coded. `JSXGraphOptions.axis` / `grid`
    default to `None` (mirror the scene; GeoGebra defaults — axes on, grid off —
    when the scene is silent) and accept an explicit `True`/`False` override;
    `background` defaults to the scene colour, takes a CSS override, or `""` to
    let the page show through. Also imported (mirroring the SVG renderer):
    grid boldness (`gridIsBold` → grid stroke width), grid spacing
    (`gridDistX/Y` → `majorStep`), per-axis tick numbering (`showNumbers` →
    `drawLabels`) and tick spacing (`tickDistance` → `ticksDistance`), and the
    x/y unit scale → `keepaspectratio` (equal scales keep circles round;
    unequal scales reproduce GeoGebra's distortion; `JSXGraphOptions.keepaspectratio`
    is now `Optional` and overrides). GeoGebra polar/isometric grids have no
    JSXGraph equivalent and fall back to a rectangular grid (logged).
  - **Element size fidelity:** angle arcs carry GeoGebra's `arcSize` over to the
    JSXGraph angle `radius` (px → user units), and a deliberate `labelOffset` is
    emitted as the JSXGraph label `offset` (near-zero offsets keep JSXGraph's
    own sensible default). Stroke/fill colour, width, opacity, dash, point
    size/shape and label colour already route through the shared style resolver.
  - New package `animageo/exporters/jsxgraph/`; tests in `tests/test_jsxgraph_export.py`.

### Changed

- **Manim 0.20.1** is now the minimum supported renderer (`manim>=0.20.1,<0.22`).
- JSXGraph export: dash patterns now map to JSXGraph dash indices by the
  dash/line-width ratio (dotted → 1, dashes → 3, loose dashes → 4), mirroring
  the TikZ exporter's thresholds, instead of collapsing every dash to one style.
- JSXGraph export: the resolved z-index maps to a JSXGraph `layer` so the live
  widget stacks like the SVG/PNG renderer (fills below angles below lines below
  strokes below points), instead of relying on JSXGraph's per-type defaults.
- JSXGraph export: an explicit 9-point label anchor (from GGB import or the
  `label_placement` solver) now maps to JSXGraph `label.anchorX`/`anchorY`, so a
  label offset is applied relative to the same corner the renderer uses (most
  visibly fixes solver-placed and angle labels) instead of JSXGraph's default
  anchor.
- JSXGraph export: angle arc radius now mirrors the renderer — the resolved
  `arc_size_px` run through `compute_effective_arc_size_px` (multi-arc expansion
  for `tick_count > 1`, plus `overlay.angle_radius` auto-scaling when enabled),
  instead of the raw base radius. Byte-for-byte unchanged when `angle_radius` is
  off (the default) and `tick_count` is 1.
- JSXGraph export: **decorations now carried** — vectors get a native, live
  arrowhead sized from the resolved GGB `arrow_length_px`/`stroke_width_px`
  (`lastArrow`), and segments with `tick_count > 0` get **live congruence tick
  marks**: short perpendicular dashes at the midpoint, built from
  function-valued anchor points tied to the segment's parents (so they track
  drags — no frozen geometry). Mirrors the renderer/TikZ geometry
  (`tick_length_px`/`tick_shift_px`). None emitted when `tick_count` is unset.
  Verified on live JSXGraph (headless Chrome) incl. the GGB congruence marks in
  `ex_general.ggb`.
- JSXGraph spec: now carries `ptUnitGgb` / `ptUnitExport` (the GGB authoring and
  export px-per-unit). A live board rendering the bounding box at a different
  scale can rescale label offsets (`offset / ptUnitGgb`) and reproduce the
  absolute pixel size of pixel-sized decorations. Schema updated accordingly.
- JSXGraph export: segment congruence ticks now keep a **fixed pixel length
  under zoom** — the tick coordinate functions divide the pixel size by the
  board's live px-per-unit on every redraw (like GeoGebra), instead of baking a
  math-unit size at export time.
- JSXGraph export: closed shapes with a fill colour now always pin
  `fillOpacity` (even at 0), so a stroke-only GeoGebra circle/conic/polygon is
  not painted solid by JSXGraph's default; point `size` is kept fractional
  (no longer rounded to an int) so the point-size : line-width ratio matches the
  SVG/preview.

### Documentation

- The HTML user guide was reworked end-to-end: migrated under `docs/guide/`
  (old `docs/style_guide/` removed and links redirected), renumbered to 12
  chapters, added an outputs map and a new interactive-web chapter with a live
  board, and an expanded export/reference covering every exporter, the web spec
  and the CLI.

## [1.2.6] - 2026-05-24

### Changed

- Finalized the style/layout API cleanup around the canonical
  `style` / `reference` / `content` / `export` arguments.
- Renamed the faithful GeoGebra style mapping helper from the legacy adapter
  naming to `style.ggb_resolver.resolve_ggb_style()`.
- Style validation is now stricter: removed legacy top-level sections,
  removed visual aliases, `rendering.scale_export`, and unknown
  `import.policy` keys fail fast instead of being silently accepted.
- Overlay and label-placement documentation now describe the resolver-based
  style path directly.

### Removed

- Removed runtime compatibility shims for deprecated API arguments such as
  `style_file`, `px_size`, `reference_size`, and flat `export_*` kwargs on
  `loadGGB()` / `applyStyle()`.
- Removed the deprecated CLI `--debug` shortcut; use `--verbose` or
  `--log-level DEBUG`.
- Removed the `angle_gap_px` label-placement fallback in favor of explicit
  `angle_gap_arc_px` and `angle_gap_sides_px`.

### Tests

- Updated style/import-policy tests to assert the canonical API and removed
  legacy compatibility behavior.

## [1.2.5] - 2026-05-24

### Fixed

- GeoGebra XML parsing now accepts both the historical misspelling
  `euclidianView` and the correct `euclideanView` element emitted by current
  GeoGebra files.

## [1.2.4] - 2026-05-17

### Added

- Added a unified logging configuration helper and wired CLI verbosity flags
  through it.
- Added GeoGebra custom macro expansion before construction parsing.

### Fixed

- Unsupported command diagnostics are now summarized through structured
  logging instead of ad-hoc console output.

## [1.2.3] - 2026-05-15

### Added

- Imported GeoGebra axes/grid view settings are now preserved and can render as
  a quiet coordinate background layer.
- DSL `Intersect(...)` factories now accept `index=` as a semantic keyword for
  selecting a specific intersection.

### Changed

- `content.infinite_policy` now defaults to `ignore` for `rendered_bounds`;
  use `clip` explicitly to include `Line`/`Ray` bounds clipped by the current
  source camera.
- Style preset references now also accept short forms such as `color.main`,
  `line_width.main`, and `tick.main` where the preset group is unambiguous.
- Value-label precision now defaults to one decimal place and can be set via
  `rendering.label_value_precision`.
- Expanded API docs for the accepted `style`, `reference`, `content`, and
  `export` shapes, values, and defaults.
- Removed the PyPI `Development Status :: 5 - Production/Stable` classifier
  from package metadata.

### Fixed

- Automatic label placement now clips line/ray obstacles to the current scene
  bounds and uses exact segment/bbox clipping instead of dense sampling.

## [1.2.2] - 2026-05-09

### Added

- **Unified layout API** — `loadGGB()` and `applyStyle()` now accept
  `style`, `reference`, `content`, and `export` blocks. `style` can be a JSON
  path, raw style dict, or `StyleConfig`; `reference`, `content`, and `export`
  can be passed as dictionaries for structured runtime layout control.
- **Top-level style reference** — style JSON now uses
  `reference: {size: {width, height}, source}` as the authoring/reference
  canvas metadata.
- **Reference-to-export layout pipeline** — geometry/content placement on the
  reference canvas is separated from physical export placement, preserving
  authored visual scale while still supporting different output sizes.

### Changed

- Public examples, guide snippets, docs, style-guide generated sources, and
  bundled style JSON files now use the new `style` / `content` / `export`
  shape instead of legacy `style_file`, `px_size`, and flat `export_*` fields.
- Runtime export sizing is now expressed through
  `export={'size': {'width': ..., 'height': ...}}`; one side may still be
  `"auto"`.
- Rendered-bounds fitting is now configured as
  `content={'source': 'rendered_bounds', 'padding': ...}`.
- AI construction summaries now report viewport dimensions under
  `viewport.size` instead of `viewport.px_size`.

### Fixed

- `applyStyle(style=...)` now correctly passes the style path/dict into the
  legacy `GeoStyle` container while keeping `StyleConfig` as the canonical
  resolver source.
- Updated the guide render server and standalone style-guide example
  generator to emit runnable snippets with the new API.
- Migrated conics/functions helpers and all example style files away from
  obsolete public export/style fields.

### Tests

- Added and updated coverage for reference/export layout separation, style
  reference parsing, dict-based style loading, guide overlay examples, AI
  summary viewport metadata, label placement behavior, and migrated examples.

## [1.2.1] - 2026-05-08

### Added

- **Split export layout** — `loadGGB()` and `applyStyle()` now support
  `reference_size`, `export_size`, `export_fit`, `export_source_rect`,
  `export_scale`, `export_anchor`, `export_offset`,
  `export_bounds_padding`, and `export_infinite_policy`. This separates the
  style-authoring reference canvas from the physical SVG/MP4 canvas.
- **Rendered-bounds export source** — `export_source_rect='rendered_bounds'`
  measures visible finite geometry and labels before fitting content into the
  export canvas, with `clip`/`ignore` handling for infinite lines and rays.
- **CLI export-layout flags** — the `animageo` command now exposes
  `--reference-size`, `--export-size`, `--fit`, `--source-rect`,
  `--export-scale`, `--anchor`, `--offset`, `--bounds-padding`, and
  `--infinite-policy`.
- **Canvas reference metadata** — style JSON may now include
  `canvas.reference` for preview/export reference dimensions.

### Changed

- Visual `*_px` style values now resolve through `ptUnit_style` in split
  export-layout mode, so strokes, points, labels, tick marks, and angle arcs
  scale with the reference canvas when exporting to a larger physical size.
- `overlay.angle_radius` and `overlay.label_placement` are read directly from
  `StyleConfig`; they are no longer projected through `rendering`.
- Style import maps now require fully-qualified preset references such as
  `presets.color.main`, `presets.point_size.main`, and
  `presets.line_width.main`.

### Fixed

- **Keyframe playback initial state** — `AnimaGeoScene.play_keyframes()` now
  applies the first keyframe's values and `show`/`hide` visibility before
  playback starts, rebuilds geometry, and rerenders touched mobjects. MP4
  exports no longer show the saved `.ggb` editor state before the first
  keyframed motion begins.
- **Measure/AngleSize keyframe updates** — parsed keyframe values now update
  the real `.value` field for measure-like variables and mark dependents
  dirty, so downstream geometry rebuilds from the animated value.

### Removed

- Legacy style JSON migration is no longer part of runtime loading. Old
  top-level sections and legacy visual keys such as `line_width`, `font_size`,
  `ang_rdefault`, and `label_r_offset` now raise validation errors; canonical
  `*_px` fields are required.

### Tests

- Added coverage for export layout math, rendered-bounds export integration,
  CLI export options, canonical style validation, overlay automation access,
  construction-level parsed keyframe application, and scene-level
  first-keyframe state application.

## [1.2.0] - 2026-05-06

AI style-generation support release. This release adds a compact construction
summary exporter, machine-checkable style schema, and LLM prompt context for
generating style JSON plus optional loadCode-compatible DSL.

### Added

- **Compact construction summary exporter** — new
  `animageo.exporters.construction_summary` module with
  `construction_to_ai_summary(...)` and `write_ai_summary(...)`.
- **Scene-level AI summary API** —
  `AnimaGeoScene.exportStylePromptSummary(filepath=None, **kwargs)` exports
  `animageo-construction-summary/v1` as a dict or JSON file. The summary keeps
  names, canonical types, visibility, compact geometry, selected GGB style,
  construction dependencies, vars, groups, and parser diagnostics without raw
  `.ggb` XML.
- **AI style-generation context** —
  `docs/ai_style_generation_context.md` defines the style-layer model,
  resolver priority, when to use `overlay.per_type`, `overlay.per_name`,
  automation blocks, and when optional Python DSL is appropriate.
- **AI output contract** — the context now explicitly separates generated
  `STYLE_JSON`, optional `PYTHON_DSL`, and `NOTES`. `PYTHON_DSL` is limited to
  the body of a file passed to `scene.loadCode(...)`; it must not contain
  `AnimaGeoScene`, `loadGGB`, render/export calls, Manim animation code, or
  scene orchestration.
- **NOTES contract for LLM output** — the AI context now requires notes for
  ambiguity, construction-summary-based selections, overlapping geometry such
  as polygon sides vs. separate segments, DSL usage/avoidance, relative
  numeric changes, visibility changes, automation blocks, out-of-scope
  requests, and other follow-up-relevant assumptions.
- **Style JSON Schema** — `docs/ai_style_json_schema.json` provides a
  Draft 2020-12 schema for validating generated style JSON.
- **Construction summary documentation** —
  `docs/construction_summary.md` documents the
  `animageo-construction-summary/v1` format and exporter options.
- **AI style-generation fixture** — `examples/ai_style_generation_scene10/`
  contains a reproducible GeoGebra-based test setup for AI-generated style JSON
  and optional DSL, with output SVG generated into the same folder.

### Changed

- **Documentation navigation** — README, docs index, and API docs now link to
  the construction summary exporter, AI context, and style JSON schema.
- **AI guidance for layer choice** — the context now prefers `overlay.per_name`
  when a supplied construction summary is sufficient to resolve computed
  requests such as "longest segment", and reserves DSL for missing geometry or
  logic that cannot be represented by style JSON alone.
- **AI guidance for polygon-side highlights** — the context now warns that
  imported polygon outlines can duplicate side segments; highlighted sides
  should be raised above normal stroke layers or the polygon outline should be
  restyled/disabled, with the choice reported in `NOTES`.

### Fixed

- **GeoGebra `Point(Conic)` import** — points constrained to conics now keep
  their canonical curve parameter from GGB XML coordinates. This fixes scenes
  where a point on a hyperbola was imported as `data=None`, causing downstream
  `Line`, `Intersect`, `Segment`, `Distance`, `CircumcircleArc`, and `Angle`
  commands to remain unbuilt.
- **Wrapped arc containment** — `Arc.contains()` now compares point angles in
  the same unwrapped interval as the arc itself. This fixes
  `CircumcircleArc(A, M, B)` choosing the opposite side of chord `AB` when the
  intended arc crosses the `0` angle.
- **GeoGebra arc/ray intersections with Unicode labels** —
  `Intersect(Arc, Ray, index)` and `Intersect(Arc, Segment, index)` are now
  dispatchable, and command inputs such as `β` are treated as simple
  identifiers instead of being rewritten through empty phantom expressions.
- **DSL redefinition redraws dependents** — `loadCode()` and `putCode()` now
  run a final full rebuild before rerendering, so redefining an imported GGB
  element (for example `E = Rotate(...)`) updates downstream elements such as
  `Segment(B, E)` instead of drawing stale geometry.

### Tests

- Added coverage for construction summary export.

## [1.1.1] - 2026-05-01

Patch release for the resolver-based style architecture introduced in 1.1.0.
This release separates GGB import data, project overlay rules, explicit
Python/DSL edits, and construction visibility into distinct layers.

### Fixed

- **Explicit Python/DSL style priority** — `elem.style` is now reserved for
  explicit Python/DSL writes and remains the highest-priority style layer.
  `overlay.per_type` / `overlay.per_name` are no longer materialized into
  `elem.style`; the resolver reads overlay rules lazily from `StyleConfig`.
  This fixes cases like `d.style.stroke_width_px = 10` being overwritten by
  overlay during `addAllGeometry()` / `updateAllGeometry()`.
- **GGB visual import isolation** — GGB visual values are stored in
  `elem.ggb_style` and consumed by the resolver below overlay and above
  defaults. `import.enabled=false` now disables the whole visual import layer
  without clearing `elem.ggb_raw` or seeding defaults into `elem.style`.
- **Construction visibility separation** — GeoGebra `show_object` and
  `ImportPolicy.visible` are treated as geometry/construction visibility
  (`elem.visible`), not visual style. Runtime `Show` / `Hide` /
  `addAllGeometry(show=False)` stay above imported visibility.
- **Label placement resolver call** — label-placement code now consistently
  uses the imported `_resolve_style(...)` helper, preventing the
  `_resolve is not defined` crash when automatic label placement is enabled.
- **Canonical import color remapping** — `import.colors` writes canonical
  `#rrggbb` colors plus optional opacity into `elem.ggb_style`, avoiding raw
  RGB/RGBA arrays and stale-opacity edge cases.
- **Background export parity** — `rendering.background` is applied consistently
  to Manim preview/MP4 and SVG/PNG export.
- **Renderer no longer needs web-side legacy style bridge** — render paths read
  canonical `StyleConfig` defaults and resolver values directly; web clients do
  not need to add legacy `defaults.tick` / `defaults.arrow` / angle aliases.
- **GGB unsupported-command warning cascades** — GGB loading now records root
  unsupported commands in `scene.geo.command_diagnostics`, deduplicates repeats,
  and suppresses downstream `NoneType` warning cascades in non-strict mode.
- **Unicode GGB identifiers in generated expressions** — names such as `α_2`
  now resolve before command dispatch, fixing expression chains like
  `4 * (α_2 - 90°)` that previously degraded into `Sub(str, AngleSize)`.

### Changed

- **Resolver priority is explicit**:
  `elem.style → overlay.per_name → overlay.per_type → elem.ggb_style → defaults`.
- **Overlay API compatibility** — `scene.applyOverlay()` / `StyleOverlay.apply`
  remain as no-op compatibility hooks; rendering uses lazy resolver reads.
- **GGB import/adaptation coverage** — `import.point_size` now maps GGB point
  sizes to `size_px`, and `ImportPolicy` covers raw-derived fields such as
  `stroke_opacity`, `stroke_dash_ratio`, `label_text`, `angle_range`, and
  `tick_count`.
- **Legacy visual fields are input migration only** — `line_width`,
  `ang_width`, `strich_*`, `arrow_*`, `label_r_offset`, and `font_size` in
  style JSON are normalized to canonical pixel-unit keys before resolving.
  Runtime render code reads `stroke_width_px`, `tick_*_px`, `arrow_*_px`,
  `label_radial_offset_px`, and `font_size_px`.
- **Manim baseline updated** — runtime dependency now requires
  `manim>=0.20.1,<0.22`, matching the latest PyPI release tested before
  1.1.1.
- **Documentation refresh** — README, API docs, architecture docs, style guide,
  field-name reference, import-policy docs, examples, and snapshots now
  describe the separate `ggb_raw` / `ggb_style` / `overlay` / `elem.style`
  layers.

### Tests

- Full suite: `1036 passed` with Manim Community `0.20.1`.

## [1.1.0] - 2026-04-29

Style-system release: semantic presets, per-type defaults, overlay parity for
GGB and DSL scenes, and a rewritten style guide. This release completes the
transition to the canonical style schema and removes the temporary alias and
normalization layer.

### Added

- **Semantic `presets` registry** — canonical style constants now live under
  `presets`: `presets.color`, `presets.point_size`, `presets.line_width`,
  `presets.angle_radius`, `presets.tick`, `presets.arrow`, and
  `presets.font_size`. Names such as `main`, `bold`, and `aux` are conventions;
  user-defined names are valid and can be referenced from other blocks.
- **Generic style references** — values like `presets.color.main`,
  `presets.line_width.bold`, and `presets.arrow.main` are resolved
  recursively by `StyleConfig`.
- **Structural preset includes** — per-type style maps can use `$include` to
  merge reusable structured presets, for example vector arrows and segment
  tick marks.
- **Scene background styling** — `rendering.background` accepts a hex color or
  a preset reference such as `presets.color.background` and is applied to the
  Manim camera background.
- **Canonical tick/arrow style keys** — renderers now understand
  `tick_length_px`, `tick_width_px`, `tick_shift_px`, `arrow_length_px`, and
  `arrow_width_px` through the resolver.

### Changed

- **`presets.color` is the only color registry** — builtin styles, examples,
  docs, and runtime access now use `presets.color`.
- **`defaults` is now a per-type baseline** — defaults choose or include
  semantic presets for element types (`point`, `segment`, `vector`, `angle`,
  etc.) instead of storing scene-level `angle` / `tick` / `arrow` / `font`
  knobs directly.
- **Overlay application order** — `overlay.per_type` and `overlay.per_name`
  apply uniformly to GGB-imported and DSL-created elements, with `per_name`
  winning over `per_type`.
- **Style import maps** — `import.colors`, `import.point_size`, and
  `import.line_width` accept fully qualified preset refs as well as bare
  preset names. `import.colors` now normalizes remap results to hex colors and
  applies target opacity separately, preserving the current opacity when the
  target does not specify one.
- **GGB import adaptation** — `import.point_size` is now applied by
  `applyStyle`; `ImportPolicy` can target raw-derived visibility, labels,
  angle range, tick count, line opacity and dash style. `obj_color` raw data
  exposes normalized `hex` and `opacity` aliases for policy callables/remaps.
- **ImportPolicy scope** — `ImportPolicy` is now limited to raw-GGB
  adaptation. Type/name stylization moved fully to `overlay.per_type` and
  `overlay.per_name`, which apply uniformly to GGB and DSL elements.
- **Documentation and examples** — README, style docs, field-name reference,
  migration guide, policy examples, and the HTML style guide were updated to
  the canonical `presets` schema.

### Removed

- Removed top-level `palette` and `palette.*` reference resolution.
  Use `presets.color` and `presets.color.<name>` references.
- Removed normalization of old scene-level `defaults` blocks for tick, arrow,
  font, and angle-radius settings. Use `presets.tick`, `presets.arrow`,
  `presets.font_size`, `presets.angle_radius`, and per-type `defaults`.
- Removed `strich_*_px` per-element aliases. Use `tick_length_px`,
  `tick_width_px`, and `tick_shift_px`.
- Removed public support for automation settings under `rendering`; use
  `overlay.angle_radius` and `overlay.label_placement`.

### Tests

- Full suite: `1013 passed` with Manim Community `0.19.0`.

## [1.0.2] - 2026-04-24

Security, correctness, dead-code cleanup and manim 0.20 compatibility pass.
Driven by a full library audit; every item below has a regression test.

### Removed (breaking)

- **``animageo/_stubs.py``** — 613-line orphan IDE-stub snapshot that
  referenced pre-1.0 field names (``Measure.x``, ``Angle.angle``).
  Unreferenced from package; deleted.
- **``mult_ff`` / ``mult_fm`` / ``mult_mf`` / ``mult_if``** — unreachable from
  dispatch (``f`` was never registered in ``type_to_shortcut``); deleted.
- **Unused Lark parser block in ``ggb_parser.py``** (~130 lines: grammar +
  ``GeoGebraTransformer`` + ``parse_geogebra_xml``). Never called.
  ``lark`` removed from ``pyproject.toml`` dependencies.
- **DSL sandbox**: ``type`` and ``getattr`` removed from ``SAFE_BUILTINS``
  (classic sandbox escape via ``type(x).__mro__[-1].__subclasses__()``).
  Use ``isinstance(x, Cls)`` and the new ``type_name(x)`` DSL helper.
- **CLI ``-d/--debug`` flag** — semantic reversed to ``action='store_true'``
  (intuitive: ``-d`` turns debug ON). Previously was ``store_false`` which
  meant ``-d`` silenced debug output.

### Added

- **``AnimaGeoScene.resetScene()``** — explicit state wipe for reusing one
  scene instance across render jobs. Called automatically by ``loadGGB``.
- **``setElementStyle(..., update=True)`` / ``setVisible(..., update=True)``**
  — auto-rerender by default so changes are visible immediately.
  ``update=False`` defers for bulk operations.
- **``COMMAND_REGISTRY`` + ``list_commands()``** in ``lib_commands``. Dispatch
  uses the explicit registry instead of ``globals()``. Emits a warning when
  a command name doesn't match any implementation (previously silent ``None``).
- **Pixel-invariant decoration overrides** — per-element opt-in keys in
  ``elem.style``: ``strich_len_px`` / ``strich_rshift_px`` / ``arrow_width_px``
  / ``arrow_length_px``. When set, rendered at an absolute pixel size
  regardless of canvas ``ptUnit``. Scene-level defaults keep legacy
  scale-with-canvas semantics (backward-compatible).
- **DSL helper ``type_name(x)``** — returns ``type(x).__name__`` as a string.
  Safe stand-in for the removed ``type(x).__name__`` pattern.

### Fixed

- **Shell / Python injection in ``python -m animageo``** — CLI used
  ``os.system`` with f-string interpolation of user-supplied arguments into
  generated Python source. Rewritten to ``subprocess.run`` with argv-list
  and ``repr()``-escaped placeholders.
- **ZIP slip + zip bomb in ``.ggb`` loader** — ``ZipFile.extractall`` ran
  without path validation. New ``_safe_extract_ggb`` rejects traversal
  paths, absolute paths, archives with >4096 members, and >256 MB
  uncompressed total.
- **``loadGGB`` state leakage** — a second ``loadGGB`` on the same scene
  instance stacked new geometry on top of the old (visible as leftover
  elements from the prior file). Now starts from a fresh ``Construction``.
- **Global ``_bbox_cache`` thread-safety** in ``label_placement`` — added
  ``threading.Lock``; extended cache key with ``tex_template`` identity.
- **``Angle.equivalent`` / ``AngleSize.equivalent``** — used the non-existent
  ``.angle`` attribute; would raise ``AttributeError``. Now use ``.value``.
- **``are_congruent_aa`` / ``are_complementary_aa``** (``lib_commands``) —
  same ``.angle`` bug; 100% crash on any invocation. Fixed.
- **``_apply_interp_value`` for Measure vars** — wrote to ``.x``, which
  doesn't exist on ``Measure`` (phantom attribute created; real ``.value``
  unchanged). Keyframe animations on Measure variables were silently no-ops.
- **``Element.value()`` for Measure/AngleSize/Boolean** — circular import
  between ``lib_vars`` and ``lib_elements`` left those classes unbound at
  method-call time → ``NameError``. Fixed with local imports.
- **``font_size_px`` dead key** — builtin defaults and overlay shipped the
  key, but the renderer only read ``font_size`` (manim units), silently
  dropping pixel-invariant font overrides. Renderer and label placement
  now prefer ``font_size_px`` through the resolver.
- **``label_radial_offset_px``** — name said pixels, code treated value as
  manim units. ``5`` meant 5 MU ≈ 500 px. Now honoured as actual pixels.
- **Sandbox hardening** — see "Removed" above for ``type``/``getattr``.
- **Marching-squares ``_edge_point``** — unguarded divisions by corner-
  difference could yield ``inf``/``nan`` for near-coincident corner values.
  Now collapses to mid-edge.
- **``intersect_*`` near-zero endpoint detection** — ``if a == 0`` on a
  float could miss a true zero rounded to ±1e-17, losing a valid root.
  Replaced with ``abs(a) < 1e-12`` + symmetric case at the other endpoint.
- **``play_keyframes`` on a missing element** — silently skipped via
  ``info is None``; now logs a warning with context so debug traces aren't
  lost.

### Changed

- **Python requirement** relaxed from ``>=3.13`` to ``>=3.10``. Code uses
  PEP 604 unions and PEP 585 generics; no newer syntax.
- **Dependency pins** — ``numpy<3.0``, ``manim<0.20`` upper bounds added
  (manim has had breaking API changes between minor versions).
- **Internal project notes**: stale statistics removed (test count,
  render-method count).
- **``style/schema.py``** doc table split into pixel-invariant vs
  scale-with-canvas unit classes (previously mixed).

### Docs

- The HTML guide's downloadable example scene was using pre-1.0 API names
  (``show_label``, ``stroke_width``, ``technic``,
  ``ggb_export.import_policy``); synced with the current source (the guide
  tree has since moved to ``docs/guide/``).
- ``examples/main.py``: 15 SyntaxWarnings from invalid escape sequences
  (``'$...\circ...$'``) fixed with raw-string prefix.

### Tests

- 937 → 988 (+51 new regression tests).
- 0 regressions; ``_safe_extract_ggb`` path traversal / bomb prevention,
  DSL sandbox escape vectors, state-reset on ``loadGGB``, overlay reaching
  renderer for stroke/font/size, ``Element.value()`` for each variable
  type, ``Angle.equivalent`` symmetry, float-tolerance edge cases, CLI
  injection payload lock-in, pixel-invariant decoration overrides.

### Compatibility

- Tested against manim 0.19.0 and 0.20.1. Upper bound in ``pyproject.toml``
  relaxed to ``manim>=0.19.0,<0.22``.
- Fixed manim 0.20 deprecations in our code:
  ``VMobject.get_cap_style()`` → direct ``cap_style`` attribute read.
- Fixed NumPy 2.0 deprecations in our code: replaced 2-D ``np.cross``
  calls (``lib_commands.area`` and ``are_concurrent_lll``) with explicit
  scalar ``x1*y2 − y1*x2`` expressions.
- Silenced the startup ``pytest-asyncio`` deprecation via
  ``[tool.pytest.ini_options]``.

## [1.0.1] - 2026-04-24

Patch release: reliability fixes in rendering and DSL re-definition.

### Fixed

- **Arc / CircleSector rendering** (`animageo.py`) — both renderers read `elem.data.sizes`, but the geometry classes expose the attribute as `angles`. Any scene containing Arc or CircleSector crashed during `CreateMObject`, cascading through dependents. Renamed to `elem.data.angles`.
- **`.contains` typos in `lib_commands.py`** — `arc.centerontains(...)` / `line.offsetontains(...)` were pre-1.0 search-and-replace artifacts with no matching method on the target classes. Broke `intersect_Cl` (arc∩line), `circumcircle_arc_ppp` / `circumcircle_sector_ppp`, `contained_by_pc` / `contained_by_pl`. All five call sites now use `.contains(...)`.
- **DSL command failure with forward-ref Vars** — when a command's inputs contain a forward-reference Var with no data yet, `Construction.apply()` only wrote `None` into outputs that *already existed* as elements. Phantom outputs (e.g., intermediate `_3` from `4 + x` arithmetic) were silently skipped, so `element(name)` later returned `None` and `styleGeometry`-style code raised `AttributeError`. Fix: `apply()` now creates placeholder elements for all outputs, including not-yet-existing phantoms.
- **`Construction.rename()` broke downstream dependency graph** — when a DSL file redefined a GGB-loaded element (e.g., `X = A + x * (B - A)` where `X` was already a Point in the GGB), the `_forget(X) + rename(phantom, X)` sequence cleared every `state[downstream].inputs` reference to `X`, but did not restore them for the new command using `X`. Symptom: animating the Var re-computed `X` itself, but `q1`/`g`/… that depended on `X` never rebuilt, so the animation was visually frozen. Fix: `rename()` now re-runs `updateStateLevels` on every command that references the new name.

### Notes

- All 937 unit tests continue to pass.
- No API surface changes.

## [1.0.0] - 2026-04-23

First stable release. Substantial rewrite of the style system, parsers, and geometry core, with three new element types and full animation/labeling pipelines.

### Added

- **Python DSL (`animageo.dsl`, `parsers/dsl/`)** — exec-based mini-DSL replacing the old short-parser. Supports `for`/`if`/`def`, keyword args, tuple unpacking, live `.field` access on elements, proxy arithmetic (`A-B`, `-v`, `abs(x)`), `f(x) = expr` sugar for functions, and auto-generated `.pyi` stubs per scene.
- **Style subsystem (`animageo/style/`)** — three-layer resolver architecture: package-shipped `builtin.json` defaults (pixels), user JSON defaults, `overlay.per_type` / `overlay.per_name` stylization, with explicit `elem.style[...]` writes always winning. Mini-DSL for policy values: `const:`, `scale:`, `quantize:`, `remap:`.
- **`ImportPolicy`** — configurable GGB-to-style mapping. Pass to `loadGGB` or embed under `import.policy` in the style JSON. Supports scalar, callable, and DSL-string rules. `scene.reloadPolicy()` reapplies a new policy without reparsing XML. Type/name overrides belong to `overlay.per_type` / `overlay.per_name`.
- **`Conic` element** — first-class conic stored as a 3×3 symmetric matrix with lazy classification into 9 types (circle / ellipse / parabola / hyperbola / intersecting / parallel / double lines / point / empty). Canonical parametrizations via eigendecomposition. Constructors: `Conic(matrix)`, `from_ggb_matrix`, `from_coeffs`, `from_string`.
- **`Function` element** — explicit `y = f(x)` with sympy parsing: `^` → `**`, Unicode `≤/≥`, chained comparisons, `If[...]` → `Piecewise`. numpy `lambdify` on the hot path.
- **`ImplicitCurve` element** — `F(x, y) = 0` for any sympy expression, rendered by marching squares.
- **Adaptive curve sampling (`geo/curve_sampling.py`)** — viewport-aware sampler with Liang–Barsky clipping, analytic t-ranges for parabola / hyperbola branches, marching squares for implicit curves. Hard `max_samples` caps guarantee no hangs on pathological curves.
- **Intersections across all type pairs** — analytic for `Kl` / `KK` / `Kc` (pencil method); numeric with sympy + `scipy.brentq` / `fsolve` fallbacks for `F*` and `I*`. 150+ commands in `lib_commands.py`.
- **Conic geometric constructors** — `Ellipse`/`Hyperbola` from foci + semi-axis, `Parabola` from focus + directrix, `Conic` from 5 points.
- **Conic properties** — `Center`, `Focus`, `Vertex`, `Axes`, `Directrix`, `Eccentricity`, `Polar`, `Tangent`.
- **Automatic label placement (`label_placement.py`)** — priority-ordered greedy solver with 8 candidate directions, analytic bisector placement for angles, EMA smoothing + anchor hysteresis for dynamic tracking, per-keyframe snapshots with interpolation.
- **Keyframe animation (`keyframes.py`)** — JSON-driven animation: free points, tparam-constrained points, numbers, angles, booleans; linear / smooth / in / out / in\_out easing; per-keyframe `show` / `hide`.
- **Batch API** — `setElementStyle(names, **kwargs)`, `setVisible(names, visible)`, `animating(...)` context manager.
- **Pixel-invariant sizing** — all GGB sizes (point radius, line width, font, arc, label offset) stored in pixel units, divided by `ptUnit` at render time. Same pixel output across canvas sizes.
- **Angle arc auto-sizing** — opt-in `rendering.angle_radius` scales arc radius by `(π/2 / angle) ** exp`, clamped by arm-length fraction. Shared between renderer and label placement.
- **Z-index tiers** — named constants in `constants.py` (`Z_FILL`, `Z_LABEL`, …).
- **`CreateMObject` dispatch** — split into 13 per-type `_render_<typename>` methods plus a small context builder. `CreateMObject` itself is a 20-line dispatcher.
- **Structured logging** — all modules use `logging.getLogger(__name__)`; no stray `print` in library code.
- **`CHANGELOG.md`** (this file).

### Changed

- **Version:** 0.1.11 → 1.0.0.
- **Python requirement:** bumped to `>=3.13`.
- **Metadata:** added MIT license, `Development Status :: 5 - Production/Stable`, audience and topic classifiers. Homepage switched to `https://`.
- **Topological rebuild** — Construction now uses Kahn's algorithm with cycle detection and per-element error recovery, so one broken element no longer aborts the whole scene.
- **CLI entry point** — `animageo` console script remains, unchanged surface.

### Fixed

- **`intersect_cc`** — edge-case reliability (tangent / coincident circles).
- **Angle arc radius units** — no longer collapse to sub-pixel values when `elem.style` is empty (builtin default of 17 px now applies).
- **GGB label offsets** — now scale proportionally with canvas size via `ptUnit_ggb`.

### Removed

- **`animageo/style.py` / `animageo/style_schema.py`** — replaced by the `animageo/style/` subpackage.
- **`animageo/parsers/short_parser.py`** — replaced by the Python DSL.
- **`requests` dependency** — was unused.
- **Legacy `geodynamic/` package** — earlier rename; no longer shipped in the wheel after build hygiene fix.

### Packaging

- **`pyproject.toml`** is now the single source of truth; `setup.py` reduced to a one-line shim.
- **`package-data`** — `style/builtin.json` and `*.pyi` stub files now ship inside the wheel.
- **`find_packages`** — restricted to `animageo*`; `tests/` is no longer included in the distribution.

[Unreleased]: https://github.com/ivaleo/animageo/compare/v1.37.0...HEAD
[1.37.0]: https://github.com/ivaleo/animageo/compare/v1.36.1...v1.37.0
[1.36.1]: https://github.com/ivaleo/animageo/compare/v1.36.0...v1.36.1
[1.36.0]: https://github.com/ivaleo/animageo/compare/v1.35.0...v1.36.0
[1.35.0]: https://github.com/ivaleo/animageo/compare/v1.34.1...v1.35.0
[1.34.1]: https://github.com/ivaleo/animageo/compare/v1.34.0...v1.34.1
[1.34.0]: https://github.com/ivaleo/animageo/compare/v1.33.0...v1.34.0
[1.33.0]: https://github.com/ivaleo/animageo/compare/v1.32.1...v1.33.0
[1.32.1]: https://github.com/ivaleo/animageo/compare/v1.32.0...v1.32.1
[1.32.0]: https://github.com/ivaleo/animageo/compare/v1.31.0...v1.32.0
[1.31.0]: https://github.com/ivaleo/animageo/compare/v1.30.0...v1.31.0
[1.30.0]: https://github.com/ivaleo/animageo/compare/v1.29.0...v1.30.0
[1.29.0]: https://github.com/ivaleo/animageo/compare/v1.28.0...v1.29.0
[1.28.0]: https://github.com/ivaleo/animageo/compare/v1.27.0...v1.28.0
[1.27.0]: https://github.com/ivaleo/animageo/compare/v1.26.0...v1.27.0
[1.26.0]: https://github.com/ivaleo/animageo/compare/v1.25.0...v1.26.0
[1.25.0]: https://github.com/ivaleo/animageo/compare/v1.24.0...v1.25.0
[1.24.0]: https://github.com/ivaleo/animageo/compare/v1.23.0...v1.24.0
[1.23.0]: https://github.com/ivaleo/animageo/compare/v1.22.1...v1.23.0
[1.22.1]: https://github.com/ivaleo/animageo/compare/v1.22.0...v1.22.1
[1.22.0]: https://github.com/ivaleo/animageo/compare/v1.21.0...v1.22.0
[1.21.0]: https://github.com/ivaleo/animageo/compare/v1.20.0...v1.21.0
[1.20.0]: https://github.com/ivaleo/animageo/compare/v1.19.0...v1.20.0
[1.19.0]: https://github.com/ivaleo/animageo/compare/v1.18.0...v1.19.0
[1.18.0]: https://github.com/ivaleo/animageo/compare/v1.17.0...v1.18.0
[1.17.0]: https://github.com/ivaleo/animageo/compare/v1.16.0...v1.17.0
[1.16.0]: https://github.com/ivaleo/animageo/compare/v1.15.0...v1.16.0
[1.15.0]: https://github.com/ivaleo/animageo/compare/v1.14.1...v1.15.0
[1.14.1]: https://github.com/ivaleo/animageo/compare/v1.14.0...v1.14.1
[1.14.0]: https://github.com/ivaleo/animageo/compare/v1.13.0...v1.14.0
[1.13.0]: https://github.com/ivaleo/animageo/compare/v1.12.1...v1.13.0
[1.12.1]: https://github.com/ivaleo/animageo/compare/v1.12.0...v1.12.1
[1.12.0]: https://github.com/ivaleo/animageo/compare/v1.11.4...v1.12.0
[1.11.4]: https://github.com/ivaleo/animageo/compare/v1.11.3...v1.11.4
[1.11.3]: https://github.com/ivaleo/animageo/compare/v1.11.2...v1.11.3
[1.8.1]: https://github.com/ivaleo/animageo/compare/v1.8.1a5...v1.8.1
[1.8.1a5]: https://github.com/ivaleo/animageo/compare/v1.8.1a4...v1.8.1a5
[1.8.1a4]: https://github.com/ivaleo/animageo/compare/v1.8.1a3...v1.8.1a4
[1.8.1a3]: https://github.com/ivaleo/animageo/compare/v1.8.1a2...v1.8.1a3
[1.8.1a2]: https://github.com/ivaleo/animageo/compare/v1.8.1a1...v1.8.1a2
[1.8.1a1]: https://github.com/ivaleo/animageo/compare/v1.8.0a2...v1.8.1a1
[1.8.0a2]: https://github.com/ivaleo/animageo/compare/v1.8.0a1...v1.8.0a2
[1.8.0a1]: https://github.com/ivaleo/animageo/compare/v1.7.13...v1.8.0a1
[1.7.14]: https://github.com/ivaleo/animageo/compare/v1.7.13...v1.7.14
[1.7.13]: https://github.com/ivaleo/animageo/compare/v1.7.12...v1.7.13
[1.7.12]: https://github.com/ivaleo/animageo/compare/v1.7.11...v1.7.12
[1.7.11]: https://github.com/ivaleo/animageo/compare/v1.7.10...v1.7.11
[1.7.10]: https://github.com/ivaleo/animageo/compare/v1.7.9...v1.7.10
[1.7.9]: https://github.com/ivaleo/animageo/compare/v1.7.8...v1.7.9
[1.7.8]: https://github.com/ivaleo/animageo/compare/v1.7.7...v1.7.8
[1.7.7]: https://github.com/ivaleo/animageo/compare/v1.7.6...v1.7.7
[1.7.6]: https://github.com/ivaleo/animageo/compare/v1.7.5...v1.7.6
[1.7.5]: https://github.com/ivaleo/animageo/compare/v1.7.4...v1.7.5
[1.7.4]: https://github.com/ivaleo/animageo/compare/v1.7.3...v1.7.4
[1.7.3]: https://github.com/ivaleo/animageo/compare/v1.7.2...v1.7.3
[1.7.2]: https://github.com/ivaleo/animageo/compare/v1.7.1...v1.7.2
[1.7.1]: https://github.com/ivaleo/animageo/compare/v1.7.0...v1.7.1
[1.7.0]: https://github.com/ivaleo/animageo/compare/v1.6.5...v1.7.0
[1.6.5]: https://github.com/ivaleo/animageo/compare/v1.6.4...v1.6.5
[1.6.4]: https://github.com/ivaleo/animageo/compare/v1.6.3...v1.6.4
[1.6.3]: https://github.com/ivaleo/animageo/compare/v1.6.2...v1.6.3
[1.6.2]: https://github.com/ivaleo/animageo/compare/v1.6.1...v1.6.2
[1.6.1]: https://github.com/ivaleo/animageo/compare/v1.6.0...v1.6.1
[1.6.0]: https://github.com/ivaleo/animageo/releases/tag/v1.6.0
[1.5.0]: https://pypi.org/project/animageo/1.5.0/
[1.4.6]: https://pypi.org/project/animageo/1.4.6/
[1.4.5]: https://pypi.org/project/animageo/1.4.5/
[1.4.4]: https://pypi.org/project/animageo/1.4.4/
[1.4.3]: https://pypi.org/project/animageo/1.4.3/
[1.4.2]: https://pypi.org/project/animageo/1.4.2/
[1.4.1]: https://pypi.org/project/animageo/1.4.1/
[1.4.0]: https://pypi.org/project/animageo/1.4.0/
[1.3.4]: https://pypi.org/project/animageo/1.3.4/
[1.3.3]: https://pypi.org/project/animageo/1.3.3/
[1.3.2]: https://pypi.org/project/animageo/1.3.2/
[1.3.1]: https://pypi.org/project/animageo/1.3.1/
[1.3.0]: https://pypi.org/project/animageo/1.3.0/
[1.2.6]: https://pypi.org/project/animageo/1.2.6/
[1.2.5]: https://pypi.org/project/animageo/1.2.5/
[1.2.4]: https://pypi.org/project/animageo/1.2.4/
[1.2.3]: https://pypi.org/project/animageo/1.2.3/
[1.2.2]: https://pypi.org/project/animageo/1.2.2/
[1.2.1]: https://pypi.org/project/animageo/1.2.1/
[1.2.0]: https://pypi.org/project/animageo/1.2.0/
[1.1.1]: https://pypi.org/project/animageo/1.1.1/
[1.1.0]: https://pypi.org/project/animageo/1.1.0/
[1.0.2]: https://pypi.org/project/animageo/1.0.2/
[1.0.1]: https://pypi.org/project/animageo/1.0.1/
[1.0.0]: https://pypi.org/project/animageo/1.0.0/
