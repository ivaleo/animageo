# Label placement tasks

`animageo-label-task/v1` is the input to the classic automatic label solver,
separated from document evaluation, style resolution and text measurement.
It can be passed as JSON to another process or to a browser implementation.
It contains no candidate positions, preferred directions or solved centres.

```python
import json

from animageo.native.labels import build_document_label_task, solve_label_task

task = build_document_label_task(document, export_layout=layout, backend="metrics")
placements = solve_label_task(json.loads(json.dumps(task)))
trace = solve_label_task(task, checkpoints=True)
```

- `build_label_task(scene, cfg=None)` accepts an `AnimaGeoScene` or
  `animageo.label_placement.LayoutInput`. An explicit `cfg` replaces the
  scene's placement overlay before defaults are applied.
- `build_document_label_task(doc, ev=None, *, inputs=None, style_config=None,
  export_layout=None, backend='metrics')` has the same inputs as
  `native.layout_labels(..., place=True)`. The default measurement backend
  uses the packaged TeX metrics without Manim or LaTeX. The `tex` backend uses
  the renderer's measurement. A rendered-bounds export may solve an earlier
  task to measure the drawing. If it retains those placements, this function
  returns that earlier task.
- `solve_label_task(task, *, checkpoints=False)` needs neither a construction
  nor a text measurer. It does not modify the task.

## Task fields

| Field | Contents |
| --- | --- |
| `format` | `animageo-label-task/v1` |
| `config` | All keys of `label_placement.DEFAULT_CONFIG`, overlaid with the resolved placement settings. `canonicalize_anchor` defaults to false. |
| `style` | `ptUnit` is style pixels per scene unit. `ptUnit_ggb` is the scale of stored label offsets. `outputPtUnit` is output pixels per scene unit. `ggbFontSizePx` is the optional applet font size. `angleArcShiftPx` and `angleRadius` are the resolved marker settings. |
| `bounds` | The picture rectangle `[left, bottom, right, top]` in scene units, or null if no frame is known. When available, this is the export canvas intersected with the camera frame. |
| `labels` | Ordered array of visible, unlocked label records. Classic tasks use scene order. Document tasks use the order below. |
| `obstacles` | The flat geometry seen by the configured solver, described below. |
| `figureGeometry` | Visible `polygons` and original `segments` for point hints. The solver discovers any additional closed faces. |

Scene coordinates use an upward y-axis. Coordinate pairs are two-element
arrays unless otherwise noted. Numbers are written without rounding and
must be finite. All three task entry points report invalid numeric data as
`ValueError` with the field path. Diagnostics identify a label by ID and an
obstacle by its array index, with the source element ID when building a task.

The optional arm limits `config.angle_label_max_arm_fraction` and
`style.angleRadius.max_arm_fraction` use `null` for no cap. When constructing
a task, positive infinity in either of those settings is accepted as an
alias for `null`. Do not send NaN or infinity in a task. A null
`config.direction_tolerance` retains the classic default threshold, not an
unbounded score threshold.

### Label records

Each record contains an `id` (scene name or native document element ID),
`kind` (the concrete classic geometry type), `isPoint`, resolved `text`,
`anchor` and measured `size: [width, height]` in scene units, `fontSizePx`,
and `hintPx` (a desired offset from the anchor, or null). Native records
also give a `sortKey` for the classic solver's name-based tie break. When
omitted, the tie-break key is the ID (the classic element name for a
classic task).

A point adds `pointSizePx`, the drawn marker diameter. An angle adds
`angle`, with raw `side1` and `side2` vectors and `size` in radians. Its
anchor is the vertex. The angle also records the resolved `range`,
`radialOffsetPx` and either a `fittedMarker` (right-square flag `right`,
rendered label radius `labelRadiusPx` before the inward shift, and
`inwardShiftPx`) or the marker inputs `arcSizePx`, `arcCount`, `autoRadius`,
`rightMarker`, `forcesArcs`, `rightRadiusUsesArc`, and, if set, `rightSizePx`.
The solver computes the actual angle-label seat and renderer-relative offset.

For a relevant existing manual position, `manual` contains `offsetPx` and
the `autoPlaced` flag. For movable labels it also includes the existing
`anchor` and, when available, applet `ggbPointSize` and a recoverable
`ggbOffsetPx`. The latter preserves the applet's downward y-axis. Non-angle
labels include `luminance` when fill contrast is enabled.

For a document `ggbPlacement`, `manual.offsetPx` is the resolved y-up
offset, using the original offset if no style layer supplied one.
`manual.sourceUnitPxPerWorld` is its source scale and
`manual.sourceFontSizePx` is the source font for the ordinary descender
correction. As in classic placement, a point also supplies `ggbPointSize`.
Other shapes use the raw or style-resolved offset and the ordinary anchor,
not the glyph centre of the unplaced label. The solver still chooses a
sector, caps its start distance and can keep the starting position if it
is free. Small nonzero offsets suggest only a direction and zero has no
preference. These facts are collected only with `respect_current_position`
and do not set `hintPx` or pin the label.

Older solvers read `animageo-label-task/v1` but ignore the new source scale
and font in `manual`. For matching placement, use the solver from AnimaGeo
1.26.0 or use the resolved positions from `layout_labels`. Those positions
already account for cases where the solver's anchor and the render spot
differ, such as arcs and sectors.

### Native ordering

The greedy pass sorts by difficulty, then by `sortKey` (or `id` if
omitted), then keeps the task array order on exact ties. Later passes
consume that order. Compare strings lexicographically by Unicode code
point, with a proper prefix first. In JavaScript, compare the code points
from `Array.from(s)`, not UTF-16 code units or locale collation. For example,
U+E000 precedes U+10000. Do not normalize Unicode.

A document task writes this string (juxtaposition means concatenation):

```text
"v1:" S(displayName) R(paintOrder) S(text) S(kind) E(anchor) E(renderSpot) E(labelPaint) E(rest)
```

- The literal `v1:` is the sort-key encoding version, not a document or
  task format version. The solver treats the complete string as opaque.
- `S(s)` replaces each U+0000 with U+0000 U+0001, then appends U+0000
  U+0000. Missing or empty `displayName` means the empty string. This
  preserves string order even for prefixes and embedded U+0000. The source
  name is first so ordinary GeoGebra name ties resolve like classic ones,
  without sorting by the bridge's escaped identifiers.
- `R(r)` is the paint rank in 14 zero-padded lowercase hexadecimal
  digits, or the single character `~` if absent. An explicit rank comes
  before an absent one.
- `renderSpot` is the ordinary render attachment `[x,y]` for native arcs,
  native sectors and imported conics with a legacy solver origin. It is
  null for the other kinds, whose render attachment is determined by the
  row.
- `labelPaint` is an object containing only the non-null resolved values
  of `label_color`, `label_halo_color`, `label_halo_opacity`,
  `label_halo_px`, `label_mode`, `z_index` and `z_index_label`. Resolve
  style and palette references first. For either colour key, lowercase
  hexadecimal literals and double each digit in `#rgb` or `#rgba`.
  Encode an integer from 0 to 16777215 as a six-digit packed RGB value.
  For an RGB or RGBA array of finite numbers in [0, 255], use a scale of
  255 if all channels are in [0, 1], otherwise 1. Encode each channel
  as two hex digits using `floor(channel * scale + 0.5)`. For example,
  `[1, 0, 0]`, `[1.0, 0.0, 0.0]` and `#F00` all become `#ff0000`.
  Prefix the hexadecimal result with `#`. Drop a terminal alpha byte
  if it is `ff`, or for any halo colour (its opacity is a separate
  property). Keep non-hex colour strings verbatim for renderer
  compatibility. Only strings are used in the key for colour keys.
- `rest` is an array of slots for exactly the fields below, in order.
  A slot is `[]` for a missing field or `[value]` for a present one.
  For a present, non-null subrecord, replace its value by its own array
  of slots following the appropriate list. Unknown fields at any of
  these levels do not participate in the key.

  | Record | Fields in order |
  | --- | --- |
  | Label | `size`, `fontSizePx`, `hintPx`, `isPoint`, `pointSizePx`, `angle`, `luminance`, `manual` |
  | `angle` | `side1`, `side2`, `size`, `range`, `radialOffsetPx`, `fittedMarker`, `arcSizePx`, `arcCount`, `autoRadius`, `rightMarker`, `forcesArcs`, `rightRadiusUsesArc`, `rightSizePx` |
  | `angle.fittedMarker` | `right`, `labelRadiusPx`, `inwardShiftPx` |
  | `manual` | `autoPlaced`, `offsetPx`, `anchor`, `ggbPointSize`, `ggbOffsetPx`, `sourceUnitPxPerWorld`, `sourceFontSizePx` |

- `E(v)` encodes a JSON value. Null is `z`, true is `t` and false is
  `f`. A string is `s` followed by `S(v)`. An array is `[`, the
  concatenated encodings of its items, then `]`. An object is `{`, each
  `E(key) E(value)` in code-point key order, then `}`. Each object
  key starts with the string tag `s`, so even an empty key or one that
  contains braces cannot be mistaken for a container delimiter.
  A number is `n`
  followed by 16 zero-padded lowercase hexadecimal digits. Convert the
  finite number to IEEE 754 binary64, normalizing negative zero to positive
  zero. In its unsigned 64-bit bit pattern, complement all bits if the sign
  bit is set and otherwise flip just the sign bit. In JavaScript this uses a
  big-endian `DataView` and `BigInt`. There is no decimal rounding or
  coordinate quantization, so nearby but distinct anchors remain distinct.

The builder stably sorts the native label array by this string before
solving. Equal keys keep bridge construction order (producer and output
slot order, independent of element IDs). IDs never break label ties. If
operation IDs are also renamed, exact ties can exchange identities. At one
frame this only permutes seats among rows with the same solver facts, text,
render attachment and label paint. All passes see the same inputs in the same
slots, so the multiset of drawn boxes and leaders is unchanged in that
frame. This does not guarantee identical animation between frames. The
tracker's exponential smoothing (EMA) and keyframe interpolation keep
placements by object name, so swapping the assignment of tied seats can
change the motion when those objects later diverge. Give the objects
different `paintOrder` values or display names when an operation-ID rename
must preserve each object's assignment across frames.

For document tasks, sort each obstacle array and each figure geometry
array lexicographically by the contents of its records, using numeric
order for numbers, false before true and recursive lexicographic order
for nested arrays. For fills compare kind first by code point, then the
rest of the row. Do not reorder the contents of a record (vertices,
endpoints or marker angles). This fixes the order of geometric reductions
and point hint searches without changing construction order. Classic task
collection and its name-based comparison are unchanged.

The guarantee is for identical resolved layout inputs. Style rules
addressed by bridge name, such as `overlay.per_name.e_<id>`, are references
to the element ID. Remap them to the new bridge names along with the other
references. The separate native paint contract still resolves conflicting
marks on one target by mark ID. If that changes a drawn angle extent or
another obstacle, the layout input has changed, not just its identifiers.

### Obstacles

- `segments`: `[start, end, dashed]` records. Clipped lines and rays,
  sampled arcs, polygon sides and drawn decorations use this representation.
- `circles`: `[center, radius, dashed]` records.
- `arcPoints`: loose obstacle points, including the centres of visible points.
- `fills`: `[kind, geometry, opacity, luminance]` records. Geometry is a
  vertex array for `poly` and `[center, radius]` for `disk`.
- `pointMarkers`: `[x, y, radius]` records for viewport clamping.
- `angleWedges`: `[vertex, startRadians, endRadians]` records for angle-marker
  avoidance.

Fills, frame markers, angle wedges and figure geometry can be empty when
their associated passes do not use them. Build a new task when changing the
scene, measurements or settings that affect collection.

## Output and checkpoints

Without tracing, the output maps label IDs to records with `name`,
`offset_ggb` (y up), `label_anchor` (a nine-point anchor code), `kind`
(`static` or `dynamic_angle`), `angle_params` and `leader`. The last two
are null when inapplicable. A leader stores `anchor` and `attach` in
scene units. The classic `compute_label_layout` adapter still returns
`LabelPlacement` objects and takes its separate `canonicalize` argument.

With `checkpoints=True` the solver returns `{placements, checkpoints}`.
Checkpoints are ordered in execution order:

1. `hints` (initial state after point hints, respected manual positions and angle hints)
2. `greedy`
3. `repair`
4. `consistency`
5. `cluster_consistency`
6. `declutter`
7. `recompact`
8. `clearance_guard`
9. `leader`
10. `viewport_clamp`

Each checkpoint has `pass`, `applied`, `order` (an array of IDs), and
`labels` (the states by ID). Disabled stages leave the preceding placements
unchanged and have `applied: false`. At `hints`, states contain
`currentCenter`, `fixedCenter`, `preferredDirectionIndex`,
`bisectorDirection`, and hinted `angleParams`. The remaining states contain
`center`, `directionIndex` (0–7 counterclockwise from east), and `leader`.
These centres are solver seats, not necessarily drawn box centres: the latter
also depend on the chosen anchor and, for angles, the final renderer offset.

## Parity fixtures

The package ships `animageo/native/parity/v1/labels/`. Every layout case has a
`task` and an `expect` with placements and checkpoints. The `document_*`
files also contain the source document, style configs and view variants.
Apply the variant's `view.bounds` to `document.viewDefaults.bounds`, then
pass `view.inputs`, the style selected by `view.style`, and
`view.exportLayout` to the document builder. These variants use a reference
canvas with decoration prominence `(4/3) × markScale` in output pixels.
The other files cover classic GeoGebra constructions and synthetic ties.
The synthetic `ggb_placement.json` also has `manualLayout` and
`placedLayout`, the canvas label entries with placement off and on
respectively. Both contain the resolved boxes and attachment spots.

The separate `ggb_import.json` fixture contains synthetic `sourceXml`, the
imported native `document` and expectations in `labels`, keyed by geometry
name and native element ID. The generator compares visible text and
visibility against classic resolution and records the native mode. Rows
marked `geogebra-caption` or `import-policy` use explicit expectations
for GeoGebra inserts or native import rules. In `frames`, apply each
frame's `inputs` to the same document before comparing its listed labels.

From the source checkout, regenerate and verify the checked-in fixtures:

```sh
python -m animageo.native fixtures labels
python -m animageo.native fixtures labels --check
```

To regenerate from an installed package, supply the checkout with
`--classic-root` and a writable output directory with `-o`.
