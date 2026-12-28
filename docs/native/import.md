# Import: `.ggb` and the classic graph as documents (`native.from_ggb`, `native.from_construction`)

The package `animageo.native.convert` translates a GeoGebra file or
a classic `Construction` into an `animageo-construction/v1` document.
For a file, the importer combines the classic construction with definitions
read from the XML. Commands, formulas and their helper objects share one
dependency order. The report records which objects were recovered and
where movement or appearance may differ.

```python
from animageo import native
doc, report = native.from_ggb("file.ggb", id_namespace=ns)          # partial by default
doc, report = native.from_construction(constr, id_namespace=ns)     # strict by default
native.has("from_ggb"), native.has("from_construction"), native.has("import_report.v1")
```

`doc` is `None` when nothing translates; with `empty_document=True`
(1.10.0a2, `native.has("from_ggb.empty_document")`) it is then a valid
document without operations — a file of pictures only gives the web a
document to place them on. `id_namespace` (a `uuid.UUID` or
its string) is given by the caller — the web passes the uuid of the import
(decision 6). `mode="strict"` raises `native.ConvertError` (`.items` — the
objects that are not editable) unless everything is editable;
`mode="partial"` returns the document of what translates.

### Carrying the graphics view

Pass `view_defaults=True` to `from_ggb`, or use
`python -m animageo.native from-ggb file.ggb --view-defaults -o doc.json --report report.json`.
This opt-in retains the existing bounds and adds the representable
`viewDefaults.axes` and `viewDefaults.grid` of the first 2D view. It follows
the classic coordinate background, not the GeoGebra applet:

- The axes cross at the origin and use a shared tick step. Classic uses 1
  as the grid step when none is saved, and the grid steps as defaults for
  axis ticks. An independent axis is not drawn as a pair. When steps differ,
  the x step is used, and when per-axis number flags differ, both sets of
  numbers are hidden. The import samples classic number visibility in the
  source frame. Classic hides numbers above 40 tick divisions or when the
  corresponding grid step is below 24 style pixels. Native has one number
  flag, so the import warns about thresholds that may change with scale or
  crop or that differ between axes. Source axis titles are not drawn by
  classic. Native uses its own number formatting and clipping.
- A visible grid imports as `major`, including when the applet requests
  minor lines, a polar, isometric or dotted grid. Asymmetric grid spacing
  uses the x step. Both grid lines and axis ticks can be thinned. The
  [native layout](view.md#layout-view_layout) limits each direction to
  400 lines, compared with 1000 in classic.
- Colors, widths, tick lengths and opacity of the grid and axes come from
  the target style's `rendering` section. Source line styles and arrows,
  secondary and 3D views, and unsupported axis settings are not carried.
- A valid `bgColor` becomes `viewDefaults.sourceBackground`, a lowercase
  `#rrggbb`. The explicit style background wins (`rendering.background`,
  then `presets.color.background`), followed by the saved source color and
  then white. With `sourceBackground` present, the same color supplies
  paper, hollow-point interiors, and style references to
  `presets.color.background`. Older documents retain their previous
  style reference resolution. Transparent exports still omit the sheet.

View approximations appear as `view_*` warnings without a `ggb_name`.
They do not change the graph or its report categories. To diagnose a
missing object, use its `elements[].ggb_name`, `category`, `reason` and
`native_ids`. An `unsupported` or `closure` row has no native geometry,
`picture` offers a static alternative, and `differs` has native geometry
but is not confirmed equivalent. A retained hidden object is not a loss.
Existing named warnings identify omissions such as unsupported labels.
With this opt-in, named warnings also identify decorations and angle
marker sizes not applied in the candidate or command outputs without a
source element. A missing grid line or axis tick is not a missing element.
Without the option, the document and report keep their legacy shape and
content.

The synthetic parity cases in `animageo/native/parity/v1/view_import/views.json`
record the source XML, imported settings, per-case frame, line positions,
tick endpoints and effective background. Native ticks default to 4 style
pixels, with 8 used for endpoint parity with classic. Check the cases with
`python -m animageo.native.view_import_fixtures --check`.

## 1. The table `convert/dsl_map.json`

A row per classic dispatch key (`strFullCommand`: `midpoint_pp`,
`intersect_lci`, `polygon`; the same key for a `.ggb` and a DSL scene):

- an op row `{factory, ggb, op, args, outputs, index?, input?}` — `args`
  names the op slot of each classic input (`null` — not an argument, e.g.
  the output number; `{"ends": [a, b]}` — a segment whose two points fill
  `a` and `b`) or `{"variadic": slot}`; `outputs` — slots by classic output
  number, `{"byValue": [slots]}` (§3) or `{"pattern": "polygon_sides" |
  "regular"}`; `index` — the input holding the output number;
  `input: "pathParameter"` — a point on a path whose parameter is projected
  from the value;
- a free row `{free: "point" | "angle", value}` — `Point(x, y)` and
  `AngleSize(0.7)` of the DSL with literal arguments;
- a formula row `{factory, ggb, op: "number.expression", formula, outputs:
  ["number"]}` (1.10.0a2, `mapVersion` 2) — `formula` is an AST v1 tree
  (`docs/native/expr.md`) where `{"input": i}` stands for classic input `i`:
  a number of the document becomes `{"ref": k}` of `refs`, a constant
  `{"num": v}`; `from_ggb` puts the formula of a nested arithmetic expression
  into the formula that uses it (`d = (c - 7)^2 / 4` is one
  `number.expression` with the reference `c`);
- an unmapped row `{unmapped: reason, note?}` — the reason of the report
  (`no_registry_op`, `formula_unsupported`, `unsupported_signature`); the
  note is English for the table, the report shows a Russian `detail`
  (`construction.NOTE_DETAILS`).

`opsWithoutClassic` lists the registry ops no classic key builds, with the
reason. `map_problems(seed=…)` checks both directions: every classic key has
a row, every op and slot exists, every registry op is used or listed, every
command of the web seed (`docs/native/seed/translate-2026-10.json`) is in a
row. `python -m animageo.native convert map [--check]`.

1.10.0a1: 477 classic keys; 140 op rows → 47 ops, 2 free rows; the rest
unmapped: conics, functions and coordinates — `no_registry_op` until stage
L4; arithmetic of values — `formula_unsupported`; predicates (`AreParallel`,
…) — `no_registry_op`; intersections with conics, points by numbers —
`unsupported_signature`.

The current importer also maps `Ellipse(F1, F2, P)`, `Hyperbola(F1, F2, P)`,
`Parabola(F, directrix)`, five-point `Conic`, conic centres, foci, vertices,
axes and line/ray/segment intersections with conics to the existing registry.
Conic equations such as `y = a*x^2` retain numeric references. Their homogeneous
matrices are compared with the saved GeoGebra matrices up to a nonzero factor.
Intersection outputs are matched jointly against the saved coordinates.
By default their carrier slots stay fixed as the inputs move. When both
curves have a [provable shared point](#shared-intersection-points), the
importer can keep the corresponding name as the root order changes.
Branch selection and point projection follow graph order.
Since registry 1.8 (`mapVersion` 5) `Intersect` of two conics, of a conic
and a circle or of a conic and an arc (with or without the output number)
is `intersect.conic_conic`: its four slots are bound by the saved values as
those of `intersect.circle_circle`. The importer projects the saved position of a
`Point(<conic>)` with `native.project_input` and checks the result against
the saved coordinates. The input keeps `pathKind` and, on a hyperbola,
the `branch` of the saved point. Parabolas use `point.on_path`. Starting
with registry 1.17, ellipses and hyperbolas use
[`point.on_ggb_conic`](ops/point.on_ggb_conic.md) to keep the initial
axis orientation local to the imported point as its parent moves.
Five-point conics can change kind. The report warns about this with
`conic_branch_ambiguous`. The point is undefined until the original
kind returns.

`ClosestPoint(<conic>, P)` and `ClosestPoint(<function>,
P)` are `point.closest` (the nearest branch of a hyperbola; a graph searched
over the window of the saved view), checked by the saved point; the classic
gained `closest_point_Kp` and `closest_point_Fp` for them. A function the
import reads itself is an argument of a command by its element (its XML type
`function` gives the signature letter `F`). `Point(<conic>, t)` stays
`unsupported_signature` for noncircular conics. A circle accepts
`Point(<circle>, t)` through [`point.at_parameter`](ops/point.at_parameter.md).
General intersections with functions (`Intersect(f, …)`) and `Intersect(a, b,
<Point>)` keep their fallback reasons. A bare `pi`
(`π`) argument, as in `Rotate(B, pi, O)`, is read as its number.

Since 1.14.0 the angle of `Rotate(obj, <expression>, center)` that the classic
makes into angle arithmetic it does not translate (`-theta`,
`4 * (α_{2} - 90°)`, `180° - γ`) is read from the text of the argument by the
number reader (`°` is `·(π/180)`, angles in radians) and becomes a hidden
`number.expression` helper of the rotation (`transform.rotate`, registry 1.4).
A number or an angle slider is a reference of the formula; an angle of a
figure (`Angle(B, C, D)`) is first measured by a hidden `measure.angle`
helper. The rotation is value-checked by its image against the saved
`<coords>`. An argument read but outside the formulas (`floor(α)`, a point,
`x(A)`, a command in it) is `formula_unsupported` with the expression in
`detail`; one the reader cannot read keeps the classic path. An angle
argument the classic translates itself (a numeric slider: `-a`, `a/2`)
keeps its translation; `Rotate(P, α, O)` with a bare angle of a figure stays
`unsupported_signature`. The parity fixture
`animageo/native/parity/v1/ggb/ggb_rotate_angle_formula.json` (scene in
`tests/native/import/scenes/`) holds both kinds of rotation and a function
saved with its label in front, with their helpers, for the other
implementations of the kernel.

Since registry 1.15 (`mapVersion` 11), GeoGebra `Translate(K, v)`,
`Rotate(K, angle[, P])`, `Mirror(K, P|line|segment)` (also `Reflect`),
and `Dilate(K, factor[, P])` on a conic `K` lower to the existing
`transform.*` operations. A segment mirror uses its carrier line. The
two-argument rotation and dilation have a hidden, fixed origin as their
center. Number references and supported expressions stay live. Rotations
accept angle sliders and geometric angles in radians. For the additional
graph dilation in registry 1.17, see [function.dilate_ggb](ops/function.dilate_ggb.md).

The conic image is compared with the matrix saved in the XML, up to scale
and sign. The comparison uses the image's center or vertex, axes, and
local lengths rather than the scene scale. If missing coefficients or
rounding prevent a reliable comparison, the value is marked unchecked.
Native circles still compare their center and radius in world units.
A point on the image is initialized by projecting its own saved
coordinates onto the image, not by borrowing a parameter from the
original path. Command inputs and their dependencies follow their XML
indices (`a0`, `a1`, …), regardless of attribute order. Non-contiguous
indices do not define a supported command signature.

Since registry 1.10 (`mapVersion` 7; 1.14.0 already used version 6), the
import reads `<expression type="point|vector">` from the XML into typed
`point.expression` / `vector.expression` formulas. Points and vectors are
pairs inside the formula; the XML element type determines the output.
Supported forms include `A + v`, `A + B`, `2A − B`, `(a, b)`,
`(cos(α), sin(α))`, `(x(A), y(v))`, and `(1, f(1))`. Numeric components,
function arguments and the root are checked by the typed kernel language
(`expr.md` §6); `x(A)` alone is numeric and cannot define a point.
References retain their first-occurrence order and identity, so changing
an input recomputes the formula. A formula vector starts at the origin.
Inside a vector formula, `Vector[P,Q]` (or `Vector(P,Q)`) lowers to
`Q - P`, and `Vector[P]` uses the coordinates of `P`. These constructors
take named points, so an initially zero vector still follows its operands.
An unsupported formula is `formula_unsupported`, with its source expression
in `detail`: lists, polar or 3D coordinates, commands inside coordinates,
vector division, mixed point/number addition and unsupported functions
cannot become free copies of their saved positions.

The new reader also handles `Vector[(a, 0)]` in command arguments, for
example `Rotate(Vector[(a, 0)], α, O)`. Its private `vector.expression`
helper has no name, `appearance.role: aux`, hidden and locked appearance,
and `origin: {kind: auto, source: <host operation ID>}`; deleting the host
removes its helpers. Existing lowerings (`Vector[(0, 2.5)]`, `Vector[(-v)]`,
`Vector[(a * v)]`, `Translate`) keep their operations and minimum registry.
A constant point formula without references, such as `(sqrt(2), 0)`,
remains `point.free` with the saved coordinates. This source reader is
specific to `from_ggb`; classic `from_construction` keeps its language.

### Function analysis (registry 1.11, mapVersion 8)

`from_ggb` reads these commands directly from XML, including commands with
no classic implementation. The seven analysis operations remain in
`opsWithoutClassic`; this does not add factories to `from_construction`.
Their report `signature` retains the original source arguments, including
on refusal, rather than inventing a classic dispatch key.

| GeoGebra source | Native operation |
|---|---|
| `Root(p)` | `function.roots_polynomial` |
| `Root(f, start)` | `function.root_near` |
| `Root(f, a, b)` | `function.root_interval` |
| `Roots(f, a, b)` | `function.roots_interval` |
| `Extremum(p)` | `function.extrema_polynomial` |
| `Extremum(f, a, b)` | `function.extrema_interval` |
| `Intersect(p, xAxis[, k])`, either input order | `function.roots_polynomial`, static `root.k` when indexed |
| `Intersect(f, yAxis[, 1])`, either input order | `point.expression`, `(0, f(0))` |
| Numeric `v = f(a)` | `function.value` |
| `P = (a, f(a))` | Existing typed `point.expression` |

Here `p` must have a native polynomial body; `f` must have a native function
AST. A conic or implicit curve cannot stand in for a function. Inline bodies
such as `Root(x^2-a)` use hidden `function.expr` helpers. Numeric arguments
such as `pi`, `2*pi`, `a+1` use the safe numeric reader and, when necessary,
hidden `number.expression` helpers. Named numbers retain their identity as
references even when their saved values are equal. Helpers have no display
name, are hidden and locked with `role: aux`, and belong to the host
operation through `origin: {kind: auto, source: <host operation ID>}`.
Deleting the host removes its helpers under the ordinary deletion rules.
These seven operations require registry 1.11; ordinate intersections and
typed coordinate points alone still require only registry 1.10. Consumers
must implement the operations, not merely accept the registry number.

An unindexed multi-output command stays one operation. Finite saved points
are matched one-to-one to native solutions using the import tolerance;
ambiguous or conflicting bindings are refused. Saved undefined outputs keep
their source ordinal as their native rank. An explicit x-axis index always
selects `root.k`, irrespective of saved coordinates. Empty output names and
names without a source `<element>` reserve their ordinal but create no
element. Capacity is the maximum of one, the highest required native slot
and the highest source ordinal plus one, up to 100. A larger source capacity
refuses the file with `import_too_many_objects`. Only source elements are
bound; evaluation never adds or deletes points. Missing ranks produce
`branch_absent` for a nonempty result set, otherwise `no_root` or
`no_extremum`. Defined repeated outputs report the full `detail.found`
before capacity is applied. Ranks can change when roots merge or disappear;
they do not track a physical branch through a bifurcation.

Saved `<coords x y z>` are normalized to `(x/z, y/z)` for nonzero `z`,
and numeric `<value val>` checks scalar values. Both sides undefined pass;
a defined value on only one side fails. Missing saved evidence yields
`differs/value_unchecked`; a mismatch yields `differs/value_mismatch`.
The imported operation and its dependencies remain live in both cases.
Neither disagreement nor an unsupported signature becomes a free point.

Compatibility follows the native deterministic profile, with these limits:

- Near-root Newton and bracket fallback can choose a different root from
  GeoGebra, including after changing the start. A saved match checks one
  frame and does not establish equal attraction basins.
- Interval root searches retain tangencies that GeoGebra may omit. A native
  defined slot against a saved undefined point is a mismatch; slots are
  never skipped to manufacture a match.
- The zero function gives `coincident` in every native root mode, including
  single-root modes where GeoGebra may save `(0, 0)`.
- Interval searches work on detected finite continuous pieces around holes,
  poles and jumps. Their results do not promise equal numerical completeness
  on every source expression.
- Native elements remain fixed when GeoGebra would grow or remove outputs.
  Additional roots require explicit document editing. Saved-coordinate tests
  cover particular inputs; they do not certify all static x-axis indices,
  starts, intervals or zero plateaus of `If`.

CAS lists, nonpolynomial global modes, unbounded nonpolynomial x-axis
intersections, dynamic or invalid indices, point-valued search inputs and
unknown extra arguments are explicit `unsupported_signature` refusals.
Unsupported formula language is `formula_unsupported`; malformed numeric
text is `parse_error`. A source function's explicit domain also applies to
ordinate and scalar evaluation, without clamping the requested abscissa.

For two named graphs, `Intersect(f, g)` uses
[`intersect.function_function`](ops/intersect.function_function.md). A
named graph and a named line, ray or segment in either order use
[`intersect.function_line`](ops/intersect.function_line.md). The search
uses the x extent of the document bounds expanded by a factor of four
about the centre, intersected with the graph domains. A vertical line
evaluates the graph directly at its abscissa.

A third argument must be a literal integer rank in 1..100. Ranks run
in ascending x, including both slots at a double root. A ray or segment
filters each carrier slot after ordering. An explicit rank survives
changes to the inputs, even if a different rank would match the saved
point. Without an index, the importer checks the saved points against
the available ranks. A saved point that matches two slots cannot prove
a unique binding, so the importer reports `unsupported_signature`.
The same numerical search limits apply between grid nodes and near
tangencies. An extra search interval in the command is unsupported.

Reproduce the function source archives, scenes and shared parity data with
`python -m tests.native.ggb_function_analysis_fixtures [--check]`.
`tests/native/import/functions/` includes reproducible synthetic archives
and saved GeoGebra 5.4.936.0 scenes. Their `ggb_function_*` fixtures in
`parity/v1/ggb/` include import report expectations and changed inputs;
analytical assertions check roots and extrema independently of generation.

### Missing source geometry

Two warnings distinguish missing source definitions from temporary
degeneracy. `undefined_source_point` describes an unsupported point with
neither a source definition nor usable coordinates. Both named axes must
be present. A zero homogeneous scale or a nonfinite Cartesian result
also leaves a free point unavailable. Unrelated objects remain editable.
`equation_zero_normal`
describes a rejected equation whose saved normal is zero and whose
constant term is nonzero. Neither record creates a native shape. A
supported construction that is undefined at the saved inputs keeps
its dependencies and can reappear when those inputs change.

### Shared intersection points

For two circles, or a linear object and a circle or conic, the construction
can identify one point common to both inputs. For example, two circles
may be defined through the same point, or a line may pass through a glider
on an ellipse. A point previously constructed by intersecting a segment
with a line can also define a circle meeting that segment.

The importer requires a unique shared point proved by the input operations,
two distinguishable roots and a unique match to each saved output. It uses
[`intersect.nearest`](ops/intersect.nearest.md) with the shared point for
the matching root and [`intersect.other_than`](ops/intersect.other_than.md)
for the other one. Each name retains its element ID. Both operations still
solve the input equations and apply the part filters. Reversing a direction
or moving the centres through collinearity can exchange the carrier slots
without exchanging the names. Coincident coordinates of independent inputs,
a missing witness or a stale saved point cannot establish the assignment.

### Indexed circle intersections and zero-length segments

For GeoGebra `Intersect(a, b, 2)` with a circle and a line, segment or ray,
or with two circles, the imported second point is undefined when the
roots merge and is available again when they separate. Saved finite
coordinates still select the native branch. If a file explicitly saves a
finite second point and it verifies against the double root, the importer
keeps that point at contact. This uses owned helpers and does not change
the native intersection operations, index 1 or unindexed output pairs.
The helpers test the same local distance gaps and length tolerance as the
intersection solver. Part filters apply only to the selected root.
Explicitly undefined saved values must still match an undefined evaluation.

A verified saved position can leave future names ambiguous. With a
second index at contact, a pair of names at a double root or named roots
outside a segment or ray, the report adds `intersection_branch_ambiguous`
for the affected names. The warning identifies the retained slot and
the alternative or explains how the second point is treated at contact.
The import keeps the XML assignment, including a defined second output
after an undefined first one. Reopening in GeoGebra can put that point
in the first output. Review the affected names and dependent construction
before treating a moving scene as equivalent. The warning is separate
from `value_check`, which compares the saved position alone.

If a plain segment with an all-zero carrier evaluates to a segment, the
comparison uses the saved endpoints and their length, when available. If
an undefined dependency prevents rebuilding it, the saved carrier still
supplies its undefined state. Coincident inputs to `Circle(A, B, C)`
give an undefined native circle. For `Polygon(A, B, n)`, the imported
[`polygon.regular_ggb`](ops/polygon.regular_ggb.md) retains the collapsed
vertices at the shared endpoint.

### Tangents, normals and slopes (registry 1.12, mapVersion 9)

`has("tangency")` announces five operations: graph tangent at an abscissa,
strict tangent at a conic point, distinct conic tangents through a point,
conic tangents parallel to an oriented line, and scalar line slope.

| Source | Native lowering |
|---|---|
| `Tangent(x,f)` | `line.tangent_function_at(function=f,x=x)` |
| `Tangent(A,f)` | the same op with an owned live x(A) helper; y(A) is ignored |
| `Tangent(P,K)`, noncircular K | `line.tangents_from_point_conic` |
| `Tangent(l,K)`, including a circle | `line.tangents_parallel_conic` with `conic_section` |
| `Tangent(c,d)`, two circles | four `line.common_tangents` branches, external and internal, indices 0 and 1 |
| `Slope(l)` | `line.slope` |
| `OrthogonalLine(Q,t)` | existing `line.perpendicular`; Q remains its dependency |

The importer captures original XML commands before classic parsing, preserving
signatures even when classic fails on undefined or infinite values. Native
curve definitions and numeric inputs supply the calculation. Saved line
coefficients are normalized as `[a,b,c]` for ax+by+c=0 and compared using
`tol.import`; slopes and intercepts are not matching keys. Missing coordinates
give `differs/value_unchecked`; unmatched coordinates give
`differs/value_mismatch`. Neither case becomes a free line.

Conic outputs are matched as a group. Finite evidence takes priority;
undefined saved outputs reserve distinct undefined slots, preferring their
source ordinal. Without saved evidence, an unused ordinal is retained.
Two named coincident saved lines refuse the entire new conic producer with
`unsupported_signature` and a multiplicity explanation; dependents form the
normal unsupported closure. Common tangents of two circles also use grouped
matching. Each named line keeps its own branch. Among assignments with
equally many verified matches, the importer minimizes the residual of the
normalized equations up to sign, using the source ordinals only to break
ties. At contact, the absent branch is `differs/value_mismatch` if GeoGebra
saved a duplicate line. The report gives the second name a
`tangent_duplicate_at_contact` warning only when both saved equations
verify against the same tangent of multiplicity two and the second
branch is absent. Both names keep their own live operations and saved
equations. Moving the circles apart can restore the second line. Labels,
IDs and visibility are retained. An empty `aN=""` creates no element and
never shifts a later output.

Slot bindings stay fixed after import. For the conic search operations, the ordering follows the
canonical polar direction for tangents through a point and the oriented base
normal for parallel tangents; see the operation pages. At a merged contact,
native has one distinct tangent (`found=1`) and an absent second branch;
GeoGebra can retain two coincident named lines. Native elements do not appear
or disappear during evaluation, and `found` counts the full solution set
before output capacity. A saved match is evidence for that frame, not a
promise of equal branch history under every edit.

Graph tangents expose `line` and `touch`. Build a normal through the contact
with `line.perpendicular(point=touch,base=line)`; for a strict conic tangent
use the original point. Imported source Q→tangent→normal dependencies remain
live. Inline curves and coordinate helpers are hidden, locked, `role: aux`,
with `origin: {kind: auto,source: <owner operation ID>}`. The scalar x(A)
dependency is composed from point expressions and distances so the earlier
number-only expression contract is unchanged. Deletion cleans private
helpers and retains those shared by another owner; reload and undo keep IDs.

The existing Python DSL `Tangent(A,K)`, `Tangent(x,f)`, `Tangent(A,f)`,
`Tangent(l,K)` and `Slope(l)` lower through `from_construction`, including
reversed classic conic aliases. Formula-defined curves used by these tangents
are read independently. The native strict `line.tangent_conic_at` remains
in `opsWithoutClassic`: a general `Tangent(P,K)` must never become strict
from a single saved on-curve frame. The separate Commands grammar is unchanged;
its printer reports `unprintable_operation` for the five new operations.

Earlier `Tangent(Point,Circle)` and its by-value assignment are unchanged,
as is unsupported `Tangent(Circle,Circle)`. Arbitrary implicit/parametric
curves and other unsupported signatures refuse explicitly. Point/function
means tangent at x(P), with no external-point search. Infinite graph
derivatives are `not_differentiable`; vertical conic tangents remain valid.
Slope of a vertical line is `vertical_line`. A jump in `If` refuses a native
tangent where GeoGebra may use one branch; smooth joins, holes and poles
follow the documented native profile. No slope triangle is imported.

`tests/native/import/tangency/` contains synthetic source XML and unchanged
GeoGebra 5.4.936.0 archives. Their `ggb_tangency_*` scenes and shared fixtures
include changed inputs, undefined/recovery and explicit refusals. Direct XML
coefficient assertions and analytical curves independently check geometry.
Reproduce them with `python -m tests.native.ggb_tangency_fixtures [--check]`.

Reproduce the source archives, scenes and parity fixtures with
`python -m tests.native.ggb_expression_fixtures [--check]`. The four
`parity/v1/ggb/ggb_{point_expression,vector_expression,vector_rotate,expression_refused}.json`
files contain live input changes and, in their optional `import` section,
the source construction XML and expected report entries, including
`formula_unsupported` refusals. Source archives live in
`tests/native/import/expressions/`.

1.10.0a2 (`native.has("convert.formula")`): the arithmetic of numbers and
measures — 24 keys (`+ - * / ^`, the opposite, `Abs`, `Sqrt`, `Sin`, `Cos`,
`Tan`, `Ctan`, a copy) — is `number.expression`. The other 46 keys of
arithmetic (45 since 1.11.0rc1: `cpx_to_a` was no command, `mapVersion` 3)
stay `formula_unsupported`: they compute with points, vectors,
angles or segments (`number.expression` takes numbers only and gives a
number, not an angle). An argument that is an expression with no object of
its own — `Circle(A, r/2)`, `Circle(A, Distance(A, B))`, a command inside
a formula — is `formula_unsupported` with the expression in `detail` (a
document element of no report entry would be needed). After 1.11.0 the
arguments of `Translate`, `Segment`, `Line`, `OrthogonalLine`, `Vector`,
`Point`, `Intersect`, `Ray`, `Circle`, `Rotate`, `Polygon`, `Parabola`,
`ClosestPoint`, `Midpoint` and `PerpendicularBisector` (and conic equations)
keep such expressions as hidden, locked helpers outside `native_ids`; their
results are still value-checked. Since 1.14.0 every helper of the import
follows the rule of the helpers of marks of the web (1.0.55): no name,
`appearance` `{visible: false, locked: true, role: "aux", label: {mode: "none"}}`
and `elements.<id>.origin = {kind: "auto", source: <operation>}` — the
operation of the first imported object (in the order of the report) that
needs it; `native.edit.delete` removes a helper with that operation or hands
it to another operation that still reads it (kernel.md, `delete`). GeoGebra writes
`sqrt(a)`, `sin(a)` and `2a`, which the classic parser does not take
(`parse_error` in 1.10.0a2); `Sqrt(a)`, `Sin(a)` and `2*a` translate.

1.10.0a3 (`native.has("convert.ggb_expressions")`): the import reads the
expression of a number of a `.ggb` itself (`convert/ggb_expr.py`) where the
classic does not translate it — the classic parser is the behaviour of
`loadGGB` and is not changed (decision 3 of the tech lead). The reader
tokenizes the text and reads it by recursive descent into AST v1, nothing is
evaluated: `+ −` below `· /` and the implicit product (`2a`, `a b`,
`2(a + b)`, `1/2a` is `(1/2)·a`, left to right as in GeoGebra), then the
unary minus, then `^` (right-associative, `−a²` is `−(a²)`), then the
superscript powers (`a²`, `a⁻¹`) and `°`; the lowercase functions `sqrt`,
`abs`, `sin`, `cos`, `tan`, `asin`/`arcsin`, `acos`/`arccos`,
`atan`/`arctan`, `exp`, `ln`, `log` (natural; `log(b, x)` — to the base
`b`), `lg`, `cot`, `sec`, `csc`, the commands `Min`, `Max` of two numbers,
`π`, `ℯ`. A reference must be a `numeric` or an `angle` of the file that is a
number of the document; the formula is `number.expression` with these
references, its value is checked against the saved one (`value_mismatch` —
`differs`). An expression without references (`2π`) is a free number of its
saved value, as the classic makes of `sqrt(2)`. What stays outside says why
(`formula_unsupported`): a function the formulas do not have (`floor(a)`,
`round(a)`, `random()`), a command (`Distance(A, B)`), coordinates (`x(A)`),
an object that is not a number (a segment, a function, a list), a tree past
the limits of AST v1 (`expr.md` §2: depth, 256 nodes, an integer power above
64, a text longer than 1000 characters); a text the reader does not know
stays `parse_error`. A computation with points, vectors, angles or segments
the classic parsed keeps its reason of 1.10.0a2, and so does a formula of
the reader over an angle of a figure (`sin(γ)` of `γ = Angle(B, A, C)`). An
`angle` by an expression the classic did not parse: a constant (`2π/3`) is
the free angle of its saved value; one computed from objects (`2α`) is
`formula_unsupported` — `number.expression` gives a number, not an angle.

A point given by coordinates that are objects of the file (`P = (A1, B1)`)
was a free point at its saved place — it lost the dependency on the numbers,
a false `editable`. It is `picture`, `unsupported_signature` until L4 brings
the ops of points by coordinates; `Point(0.3, 0.2)` of literals (and of the
DSL, which passes the values of its variables) stays a free point.

`AngleBisector` — the name of the GeoGebra interface some files carry — is
`AngularBisector` for the import (`ggb.COMMAND_SYNONYMS`,
`native.has("convert.command_synonyms")`); the classic `loadGGB` reads the
file as it is.

Some GGB signatures lower directly from XML without adding registry operations:

- `TriangleCenter(A, B, C, n)` uses `triangle.incenter`, `triangle.centroid`,
  `triangle.circumcenter` or `triangle.orthocenter` for literal indices
  1 through 4, respectively. `Trilinear(A, B, C, k, k, k)` uses
  `triangle.incenter` when all three coefficients are equal nonzero literals.
  The three points remain live and in argument order. Other indices and
  coefficients keep their existing fallback.
- `AngularBisector(line, segment)` and the reverse use the segment's carrier
  line. The two outputs of `line.angle_bisectors_of_lines` are matched to
  the saved lines by geometry, as for two lines or two segments.
- `Angle(segment, line)` uses `angle.between_lines` and checks the raw
  saved value. `Angle(segment, segment)` uses the same operation only
  with explicit `angleStyle=1` and when the directions and sector verify.
  GeoGebra saves the raw counterclockwise sweep but uses the minor angle
  for display and calculations. The report's `ggb_value` and
  `native_value` can therefore differ, for example 270° versus 90°.
  The native angle, text inserts and rotations use the live minor
  angle. A missing style or styles 0, 2 and 3 are not imported for two
  segments. Parallel carriers retain the native undefined state.
- `Point(path, t)` on a segment, arc or circle accepts a named number
  or a finite constant expression. A named number remains a dependency.
  [`point.at_parameter`](ops/point.at_parameter.md) clamps the normalized
  parameter to `[0, 1]`. A constant on a segment retains the earlier
  interpolation of the live ordered endpoints. None of these forms adds
  a draggable path parameter.
- `Segment(A, B * Polygon(P, Q, R))` uses the second argument as a point,
  not as a length. It scales `B` about the origin by the triangle's
  unsigned area. The saved start and unnormalized carrier coefficients
  check both ordered endpoints. The triangle and calculations stay hidden.

For `Intersect(arc, ray, n)` in either argument order, literal indices
1 and 2 select the distinct admissible points of
[`intersect.ggb_ray_arc`](ops/intersect.ggb_ray_arc.md). A sole solution
occupies the first slot, even when the first carrier root failed a part
filter. At tangency only the first slot is available. Saved coordinates
take precedence over the provisional index when they identify a different
slot. With two valid choices or a changed assignment, the report warns
`intersection_branch_ambiguous`. A saved file cannot reproduce a permutation
retained by GeoGebra from an earlier drag. Named or computed indices and
an enabled `outlyingIntersections` flag on either path are refused.

A line formula with a saved zero normal and nonzero constant does not
define a drawable line. An unsupported formula of this kind is not
reinterpreted as a segment, even when it contains a segment expression.

Every op and free row has three cases in `tests/native/test_native_l5_convert.py`
(1.10.0a2): the general one, another configuration (the next variant of
each input — for a `byValue` row the classic outputs meet the slots in
another order, for an indexed row it is the other output) and a degenerate
one (well-formed inputs in a degenerate configuration: coincident or
collinear points, parallel lines, a tangency, a zero factor or vector).
Fourteen rows have no degenerate configuration the classic can reach, with
the reason (`NO_DEGENERACY`: a circle of radius 0 and a line through one
point are undefined in the classic; a free point; a DSL locus stays
unchecked; a sum, a difference, the opposite, a copy, the sine and the cosine
are defined for every number). The 24 formula rows have the same three
cases (a division by zero, the root of a negative number, …). In some
degenerate configurations of the classic graph the two kernels
disagree — at a tangency the classic gives one point and the native operation a
double one; a zero factor, a zero vector of a ray, a regular polygon on
coincident points, a semicircle on coincident points, a point on a ray of
zero length are point-like in the classic and undefined in the kernel; the
bisectors of parallel lines are undefined in the classic, the kernel gives
the midline; a flat polygon has a centroid in the classic only; the classic
keeps the dimension of a measure (a length plus an area, a length plus a
number, a cube of a length are undefined there), the kernel has none. They are
`differs`, never `editable` (`DEGENERATE_DIFFERS`).

### GeoGebra function definitions

The GGB importer reads source function definitions independently of classic
parsing. A companion `<element type="function">` accepts a bare body in `x`,
`f(x) = body`, `f(t) = body`, or `y = body`; an explicit function header must
match its source label and have one formal variable. Each form may follow the
source label as GeoGebra saves a graph — `i: y = (-abs(x)) + 4` (since
1.14.0; before it was `parse_error`); the label of another object there is
`formula_unsupported`. Only variable nodes are
renamed to `x`: labels such as `t_1` remain distinct source objects.

The supported arithmetic and math functions are those of the number-expression
reader above. Functions additionally accept nested `If(condition, then[, else])`
and `If[condition, then[, else]]`, comparisons `< <= > >= ≤ ≥`, chained
comparisons, `&&`, `||`, `!`, and parentheses. Conditions are allowed only in an
If condition. Evaluation is lazy: unchosen branches and short-circuited
conditions are not evaluated. If without an else has no value where its
condition is false. Equality, inequality, CAS commands, lists and unknown
math functions remain unsupported.
The text is never executed, and existing expression work limits apply.

A direct definition becomes `function.expr`, retaining numeric source objects as
ordered references, including live `number.expression` results. Equal current
values never merge two source objects or replace a named number with a literal.
An angle may be a reference only if its native element is a number with angle
units; an angle of a figure is not coerced to a number.

Named graph definitions also accept `x(A)` and `y(A)` for a named point.
These are live scalar references backed by private geometry, not saved
coordinates or the formal variable `x`. A named graph can call an earlier
unbounded coordinate-dependent graph at its own formal variable, as in
`f(t) = g(t) + t`. Registry 1.17 uses
[`function.from_graph`](ops/function.from_graph.md) to preserve this edge.
The calling graph follows changes to the callee's definition, inputs and
domain. Deleting the callee also removes the caller. Multiple calls to
the same base share its references. The importer compares the expanded
expression, ordered bindings, call identity, saved scalar values and
domain against a separate reading of the source formula. Coincident
values at sample arguments alone cannot verify a graph.

A formula calling several different graphs still uses a snapshot of
their definitions. Inputs stay live, and the report records
`differs/value_unchecked` with a diagnostic about the missing edges.
Other function calls and coordinates in anonymous graph arguments are
unsupported.

GeoGebra `Dilate(f, k, C)` on a named graph becomes
[`function.dilate_ggb`](ops/function.dilate_ggb.md). An omitted centre
defaults to the origin. The scale may be a number or a bounded numeric
expression. The importer checks the operator, the identities of the named
operands and the definitions of the private helpers. At a zero scale the
graph is undefined and can reappear when the scale changes. Graph points,
numeric calls, polynomial root analysis and further dilations can depend
on this graph.

Ordinary functions omit `min` and `max`, giving domain `[null, null]`.
Saved view bounds, zoom, sampling and renderer bounds do not restrict the
mathematical domain. Formula operations can still be undefined at particular
values of `x`. The XML command `Function(inline_body, a, b)` retains explicit
finite literal bounds, evaluated safely from constant ASTs. A named numeric
bound, including a currently constant object or an expression referring to it,
is refused. Restricting an existing function object is also outside this subset.

Function report values have the form
`{"kind":"function","value":{"expr":AST,"refs":[numbers],"domain":[min,max]}}`.
`ggb_value` comes from the independently parsed source definition and saved
source numbers or point coordinates. Verification requires exact AST and variable normalization,
exact ordered source-to-native reference IDs, exact literal domain, and numeric
reference values within the existing import tolerance. Merely evaluating the
operation does not prove the definition was preserved. Missing source evidence
keeps `value_check: "not_checked"` and category `differs` with `value_unchecked`;
a mismatch gives `failed` and `value_mismatch`. This establishes preservation
within the supported source language, not equivalence to arbitrary GeoGebra
expressions. This reader is specific to GeoGebra sources. See
[function analysis](#function-analysis-registry-111-mapversion-8) for
root, extremum and intersection commands.

Classic import accepts the GeoGebra `label:=` prefix on implicit equations and
rebuilds the contour when referenced points move. The classic JSXGraph
export of that contour remains static. Native import recognizes the
[distance-product family](#distance-product-curves) below. Other implicit
equations remain unsupported, together with points that depend on them.

An XML `Point(f)` on an accepted function becomes `point.on_function`
(since `mapVersion` 6 also on a literal domain and on an `If` — a change of
the import: the operation is that of registry 1.6, its kernel unchanged, so
a registry 1.8 consumer evaluates it). Its finite saved abscissa (homogeneous `x/z`) is the free
`pathParameter` input; its ordinate is always recomputed from the function.
Changing a numeric reference changes the ordinate at the same abscissa, and
changing the path input changes both coordinates. Saved coordinates are checked:
a mismatching ordinate is `differs/value_mismatch`, never a free-point snapshot.
A pole gives native `out_of_domain`; undefined numeric ancestors propagate
`upstream`. Recovery recomputes values without retaining the last good position.
An undefined saved ordinate is acceptable when source `x` remains finite, but
an absent/non-finite abscissa is refused rather than invented as zero.

`Point(f,t)`, including literal `t`, and tuple points such as `(a,f(a))` or
`(1,f(1))` remain unsupported: they do not have a free native abscissa with the
same dependency and editing semantics. On an explicit restricted domain the
abscissa is clamped to its ends, as GeoGebra clamps the path parameter of a
function with an interval; on an `If` the point has no value in a gap
(`out_of_domain`) and the saved point checks the branch it lies on (a saved
point off the native branch is `differs/value_mismatch`). Dragging such a
point into a gap leaves it where it was (`native.drag`: `no_convergence`),
while GeoGebra may move it to the end of the piece; a point on an `If`
interval (`If(a ≤ x ≤ b, …)`) is not clamped to the interval by drag.

### Conic elements (registry 1.13, mapVersion 10)

`has("conic_elements")` announces five new operations: the owned circle
adapter, directrices, asymptotes, point polars and conjugate diameters.
The earlier center, focus, vertex and axis operations retain their signatures,
slot policies and minimum versions. Only the five additions belong to the
`conic_elements` module group.

| GeoGebra source | Native lowering |
|---|---|
| `Center(K)` | `conic.center`; actual native circle inputs use `point.center` |
| `Focus(K)`, `Vertex(K)`, `Axes(K)` | existing `conic.foci`, `conic.vertices`, `conic.axes` |
| `FirstAxis` / `MajorAxis` | `conic.axes`, bind only `focal` |
| `SecondAxis` / `MinorAxis` | `conic.axes`, bind only `conjugate` |
| `Directrix(K)` | `conic.directrices` |
| `Asymptote(K)` | `conic.asymptotes`; only hyperbolas have finite lines |
| `Polar(P,K)` | `line.polar_conic`, including circle inputs |
| `Diameter(d,K)` / `ConjugateDiameter(d,K)` | `line.conjugate_diameter`, line/vector inputs |

The importer captures source commands before classic parsing and retains raw
names, labels and numeric aN ordinals. Aliases do not require a classic
implementation. Safe inline point/vector formulas and quadratic equations
use the existing native AST language with live references; arbitrary nested
classic commands are not executed to recover an operand.

Subtype routing uses the actual native element type. Circle foci, vertices
and axes, including selectors, use a hidden, locked `conic.from_circle`
adapter whose output is always `conic`. Its element has `role: aux` and
`origin: {kind: auto, source: <owner operation ID>}`. Deletion cleans the
owned graph, shared dependencies survive with a new owner, and undo/reload
retain IDs. Center needs no adapter. Correct routing does not make an
undefined input circle defined; a saved finite center against an undefined
native circle remains an honest `differs/value_mismatch`.

Point and line groups bind injectively by saved value, prioritizing finite
matches, then explicit undefined evidence, then original ordinal. Points
use homogeneous coordinates; lines use normalized `[a,b,c]` with safe
scaling of overflowing norms and `tol.import`. Coincident circle foci occupy
the separate `first` and `second` slots. Coincident named saved lines in
distinct-line groups refuse the whole group with `unsupported_signature`.
The separate tangency multiplicity rule is unchanged. Missing coordinates
are `value_unchecked`, not evidence of undefined. Finite XML coefficients
remain line evidence even when an external app API would report undefined
under its own epsilon rules. Native/saved disagreement stays `differs`.

Empty `aN=""` labels create no element and do not shift following ordinals.
Named undefined outputs keep their slots and may recover. Repeated line
capacity is at least two and covers every raw ordinal, within 1…100; unused
slots follow `branch_absent` or the empty-set reason. Old conic parts do not
gain `found`; only the new repeated sets report it. A GeoGebra parabola's
second axis has no defined native conjugate slot and stays a mismatch rather
than becoming a fabricated perpendicular line.

Existing Python DSL Center/Focus/Vertex/Axes/MajorAxis/MinorAxis/Directrix/Polar
factories use the same lowering, including the classic reversed polar alias.
Asymptote, conjugate diameter and the representation adapter have no classic
dispatch key and remain in `opsWithoutClassic`; no factories are invented.
Scalars, line poles, function asymptotes and source segment/ray diameters
are explicit `unsupported_signature` refusals. The Commands grammar is
separate: new operations report `unprintable_operation` where it has no syntax.

Native frame signs and fixed ranks may differ from GeoGebra eigenvectors;
the saved-value matcher settles the import frame without promising identical
motion history. A fully undefined saved set is bound by its original output
ordinals; after movement, GeoGebra's order may differ because of the sign of
its own eigenvector. Native retains finite near-center polars and distant diameters
where GeoGebra may apply an absolute epsilon. Degenerate conics remain
undefined, even when GeoGebra continues algebraic parts.

`tests/native/import/conic_elements/` and `parity/v1/ggb/ggb_conic_elements_*`
contain synthetic sources and unchanged GeoGebra 5.4.936.0 archives, including
changed inputs, sparse outputs, recovery and direct saved-coordinate checks.
Reproduce them with `python -m tests.native.ggb_conic_elements_fixtures [--check]`.
Historical fixture registry labels stay frozen by `_fixture_registry.py`;
new documents declare their minimum required registry instead of relabeling
the whole corpus at every release.

## 2. Keys and IDs

`id = uuid5(id_namespace, key)`. Keys: a `.ggb` object — `ggb:<label>`; a DSL
variable — `dsl:<name>` (`key_of(name)` gives another key); a phantom `_N` —
`anon:<classic key>(<input keys>)#<output number>`, a repeat `~2`, `~3`: the
key follows the inputs, so a line inserted above changes no ID. An element —
`el:` + key (the second element of one object — `el:<key>/<slot>`); an
operation — `op:` + the key of its first output; `documentId` —
`uuid5(namespace, "document")` (the web replaces it). The names stay in
`bindings.legacyNames` and `displayName`.

## 3. Translation

The importer schedules classic commands, XML expressions and slider
dependencies together. XML order breaks ties and provides the drawing
order. A formula can refer to an input defined later. Cycles and missing
names produce separate `dependency_cycle` and `missing_reference`
diagnostics. A command whose input did not translate makes the closure. Multi-output commands (intersections, tangents, bisectors of lines,
sector-line intersections) choose the slot of each classic output by value:
one evaluation of a probe document that binds every slot (decision 9; the
order of the classic is not static — C3). A point on a path gets its
`pathParameter` by `native.project` of its value. The document is validated
after every stage; an operation `validate` refuses is dropped with its
dependents.

## 4. `value_check` (tolerance `tol.import = 1e-6·S`)

| Type | `ggb_value` (from the XML) | Measure |
|---|---|---|
| point | `<coords x y z>` → `[x/z, y/z]` | distance |
| vector | `<coords x y z=0>` → displacement `[x, y]` | distance from the native displacement `b − a` |
| number, angle | `<value val>` (radians) | difference (an angle — on the circle; with `<angleStyle val="1|2">` the size shown within 0–180° / 180–360° is accepted too, `range` in `ggb_value`) |
| line, ray | normalised `<coords>` coefficients | coefficients |
| segment | carrier coefficients or saved endpoints. For an area-scaled endpoint, the saved start and unnormalized carrier give both ordered endpoints | coefficients for ordinary carriers; both endpoints and length for area-scaled and verified zero-carrier segments |
| circle, arc, sector | `<matrix>` → centre and radius | centre and radius |
| polygon | the vertices by label | vertices |
| locus | no saved samples | source definition and verified inputs (see below) |
| other | — | `not_checked` |

`from_construction` compares with the classic values (`kernel/bridge.from_classic`).
Undefined in both (an intersection that does not exist) is `passed`.
The XML vector report value is `{kind: vector, value: [[0, 0], [x, y]],
components: true}`: only its displacement is saved, regardless of its
displayed start point. Without `components`, classic vector comparisons
still check both endpoints. Point and vector expressions with a value
different from the saved coordinates are `differs` / `value_mismatch`.

### Distance-product curves

Registry 1.17 recognizes an `implicitpoly` expression of the form

```text
L := ((x-x(A))² + (y-y(A))²) * ((x-x(C))² + (y-y(C))²)
   = ((x-x(B))² + (y-y(B))²) * ((x-x(D))² + (y-y(D))²)
```

The prefix is optional. The loader checks that each factor is a sum
of two squared coordinate differences from the same named point.
The four distinct anchors must lie on a circle in cyclic order and
their diagonals must have different lengths. This admits a
[distance-product curve](ops/locus.distance_product_ggb.md) with two
components. The importer verifies the references, the four saved
positions and the equation on the drawn samples. Editing an anchor so
the conditions fail makes the curve undefined until they hold again.
Automatic fitting uses the saved view. Drawings and video sample the
curve again up to the edges of the final frame.

A one-argument `Point(L)` needs a finite saved position on the curve.
The importer checks that either the oval or the unbounded branch
reproduces it. The [point](ops/point.on_ggb_product.md) stays on that
component at a fixed phase. GeoGebra can move the point along a sampled
path whose vertices depend on the view. For every imported point,
`implicit_curve_parameter_changed` calls for a manual check of motion.
An unsupported point definition leaves the parent curve available.

### Loci without saved samples (decision 12)

A GeoGebra `Locus(T, P)` driven by `P = Point(path)` can pass by
definition after the input checks are final. The source and native bindings
must agree. The verified profile is a two-point segment or a center-point
circle defined by saved free points, followed by one or more two-point
midpoints of the mover and saved free anchors. Each midpoint applies a
positive uniform scale and a translation, so the trace preserves the
mover's traversal and cannot switch branches. The mover and midpoints
must match their saved coordinates. The path must pass its source value
check, including the endpoints of a segment. The native trace must cover
the corresponding parameter interval with a nondegenerate, unbroken
polyline.

The segment traverses its ordered endpoints over `[0, 1]`. The circle
traverses a full turn, up to the phase of its parameter origin. This checks
the defining curve, not GeoGebra's adaptive samples, the index order of its
chords, or its rendering. The source traversal is specified by
[AlgoLocusND](https://github.com/geogebra/geogebra/blob/main/source/shared/common/src/main/java/org/geogebra/common/kernel/algos/AlgoLocusND.java#L400-L539)
and the path parameters of
[GeoSegment](https://github.com/geogebra/geogebra/blob/main/source/shared/common/src/main/java/org/geogebra/common/kernel/geos/GeoSegment.java)
and [GeoConicND](https://github.com/geogebra/geogebra/blob/main/source/shared/common/src/main/java/org/geogebra/common/kernel/kernelND/GeoConicND.java).
Unproved cases, including arc movers and branch-selecting intersections,
remain `differs/value_unchecked` when translated. A locus from
`from_construction` remains unchecked as well.

Three additional definitions admit analytic proofs.

- A point moving on `Line(A,B)` can drive the centroid of an equilateral
  triangle on its side with a unique line–line intersection. The importer
  checks the profile in which the intersection is of `Line(B,C)` and
  `Line(A,C)` rotated by a fixed angle about the mover, with saved free
  points `A,B,C`. The rotated direction is fixed. The intersection and
  centroid are affine in the mover, and the triangle side must stay
  nonzero throughout the traversal in the saved pose.
  The sampled values must agree with this model. If the locus has no
  geometric consumers, two private constructions evaluate the centroid
  at the mover line's defining points and a live line spans the image of the
  full mover. The viewport clips the line, not the locus sampler's
  finite mover window. A locus with path consumers is not retyped.
  If a later edit collapses the image to a single point, the live line
  becomes undefined instead of drawing the GeoGebra point trace.
- Three parallel translations of the sides of an equilateral triangle
  on the mover circle can define the three vertices of a second
  equilateral triangle. The trace of its circumcenter is a circle
  traversed twice per full mover turn. The importer requires the two
  literal 120° rotations about the mover circle's center, the three
  distinct sides translated through saved free anchors, and all three
  pairwise intersections. The center follows a second harmonic of the
  mover angle. Both the original and the lowered samples must agree
  with this analytic trace, and the lowered trace must close without
  gaps. If the original intersections coincide at a sample and the
  native circumcenter is undefined there, the proof is not applied and
  the locus remains unchecked. The lowered locus traces a private
  arithmetic mean of the three intersections, equal to the circumcenter
  of an equilateral triangle, including the coincident limit. The source
  circle and center operations stay unchanged. GeoGebra treats three coincident points
  as a single-point circle. [GeoGebra AlgoCircleThreePoints](https://github.com/geogebra/geogebra/blob/main/source/shared/common/src/main/java/org/geogebra/common/kernel/algos/AlgoCircleThreePoints.java#L196-L223)

  Later edits can collapse the traced circle to repeated samples, for
  example by bringing the three fixed anchors together. In that case
  `Point(locus)` is undefined with `degenerate_locus`. If the driving
  circle itself becomes undefined, the locus is undefined upstream.

- A chain of circles with diameters `AB`, `BC` and `CD` admits a
  single-turn trace. Let `X` move on the first circle. Line `XB`
  meets the second circle again at `Y`, and line `YC` meets the third
  again at `Z`. Let `W` be the intersection of `ZD` and `XA`.
  The importer verifies both indexed commands and the known root
  excluded in each intersection. If `M,N` bisect `AC,BD` and `u` is
  a unit vector along `AX`, the midpoint of `YW` is
  `M + u (u · (N − M))`. The direction of `u` turns through half the
  mover angle. The original graph remains live. The analytic trace
  must agree at every sample and all samples must be defined.

These proofs keep the source locus ID, visibility, color and layer.

#### Saved path parameters

For the one- and two-turn profiles above, the importer reconstructs
[adaptive chords](ops/point.on_ggb_locus.md) from the saved view.
A single-argument `Point(locus)` lying on a chord receives the fractional
vertex index of its nearest projection. A saved point on the analytic
circle between chord endpoints is projected onto the sampled path, with
a `locus_parameter_reprojected` warning and both positions in the report.
The saved coordinates, the analytic trace and the sampled path are
checked separately.

The importer recognizes a [singleton circle](ops/circle.three_points_ggb.md)
only for three distinct, coincident gliders verified on chords of the same
locus, with the same saved centre and a saved radius of zero. The three
inputs stay independently editable. Other zero-radius circumcircles
retain the ordinary undefined result and diagnostics through the
dependency chain, including gliders from different loci.

For ordinary `Point(locus)` on a verified circular trace, a saved
coordinate outside the import tolerance can pass if it projects to the
interior of a chord and lies in the local circular cap between the chord
and its minor arc. Endpoint projections, unproved traces and
`Point(locus, t)` get only the ordinary tolerance. When the point is
outside this envelope, its coordinate remains in `ggb_value` with
`differs/value_mismatch`. After a trace replacement all transitive
dependants are rechecked against their saved values on the final
document and its scale, including any added text anchors.

## 5. The report `import_report.v1`

Schema: `schema/import_report.v1.schema.json` (the master copy; the web's
draft plus additions). Every `<element>` of the XML is exactly one entry:

- `editable` — an op with `value_check = passed`, or a free input taken as is;
- `differs` — translated, the value does not match (`value_mismatch`, `delta`)
  or there is not enough source evidence to check it
  (`value_unchecked`, `not_checked`, decision 12);
- `picture` — not translated, a value the web can place still (a point, a
  segment between two points, a polygon, a text);
- `unsupported` — not translated, with a reason;
- `closure` — depends (through any chain) on an object unavailable as
  native geometry (`depends_on_unsupported`); a dependent of a picture is a
  picture or `unsupported` with `depends_on_unsupported`;
- `interactive` — an independent checkbox or button whose omission does not
  leave an untransferred dependency in the saved picture. With live controls,
  an imported checkbox becomes editable. A transferred button keeps this
  report category and names its target in `control`. Computed Booleans
  remain unsupported;
- `ink` — a saved pen stroke carried separately in the report. An ink
  element has no native IDs and cannot supply live native geometry.

The last two categories have their own `summary` counters and are not lost
objects. They still prevent strict `full` and strict import.
Use the current report schema for the optional button payload.

Reasons: `no_registry_op`, `random_point`, `formula_unsupported` (an argument
is an expression: `detail` names it), `style_only`, `script`, `3d`, `cas`,
`spreadsheet`, `image`, `latex_macros`, `fixed_text`, `unsupported_signature`,
`list`, `macro`, `ui_object`, `parse_error`, `depends_on_unsupported`,
`value_mismatch`, `slot_ambiguous`, `value_unchecked`, `ink_budget_exceeded`,
`ink_style_invalid`. Object handlers do not
prevent the import of otherwise supported geometry, appearance, or live
dependents. The importer never runs or copies GGBScript or JavaScript
handlers. Unmapped actions stay in `dropped: script`. A planar figure
can have empty `ggbscript` placeholders for `val` or `onUpdate`. They
count as absent only when every handler has just these empty attributes
and no content. This exception does not apply to controls or JavaScript.
Buttons have no native geometry. An object frozen by the classic parser
becomes editable only when a direct source lowering can rebuild and verify it.

Each entry also carries `command`, `signature`, `detail` (Russian), `ggb_value`,
`native_value`, `delta`, `label {visible, mode, caption?}`, `ggb_style` (keys
of `appearance.overrides` for direct GeoGebra appearance, including exact
dash sequences, the point shape, and angle and segment decorations),
`hidden`, `layer`. The document carries `appearance.visible` and
`appearance.label`; layer order and value-label precision also use
`appearance.overrides`. The caller chooses whether and how to apply the
imported paint.
`dropped`: `script` (a non-default global `ggbOnInit` too), `animation`,
`conditional_visibility`, `dynamic_color`, `layers`, `3d`, `cas`, `image`
with `names` (≤ 50). `warnings`: `{code, ggb_name?, detail?}`.
`document_hash` is `native.content_hash` of the document.
`report_problems(report, document)` checks the rules the schema cannot.

### Transfer paint using a classic style

For an object imported from GeoGebra, use
`animageo.native.convert.resolve_ggb_appearance(record, style_config, *, native_type)`
to calculate the paint overrides that belong to that import. Pass the same
expanded JSON style snapshot as to the classic renderer. Compile it once
with `compile_ggb_appearance_style(style_config)` when processing a batch,
and pass the compiled value in place of the snapshot. An optional
`source_background` argument to the compiler supplies the original applet
color for classic reference resolution. It does not change the document's view.

The result contains `overrides`, `sources`, `diagnostics`, and
`library_version` (the value of `animageo.__version__`). To apply it, merge
`overrides` into `appearance[id].overrides`. The function does not change
the document itself.

| Source | Meaning | What the patch stores |
|---|---|---|
| `ggb` | Raw GeoGebra paint, including the GUI font fallback | The derived paint value, including explicit zero |
| `table` | Color, point-size or line-width table | A needed preset reference or numeric target |
| `policy` | Raw-derived directive or preset target | The derived value or a needed preset reference |
| `style` | Defaults, per-type rules or a literal policy constant | Nothing |
| `per_name` | Rule for the original normalized name | The resolved value, since native elements use different names |

When a table, a `remap` hit, or an import-policy constant targets a preset,
the patch keeps the `presets.*` reference instead of freezing its value.
For example, `font_size_px: "presets.font_size.main"` can preserve the
imported text size when it differs from the native style's text default.
This applies to any preset group, including custom slots. No override is
needed if the unpatched native stack already yields the classic value.
Otherwise the reference is written only if it resolves to the classic value
in the target stack. The source remains `table` or `policy` either way.

A literal color target in a table or `remap` hit is not pinned.
Opacity supplied by that same literal target is not pinned either,
even if a separate rule wins the color. Each omitted key reports
`ggb_style_literal_color_omitted`. Raw opacity and separate opacity
rules can still transfer, including an explicit zero. A color
`remap` miss transfers the saved GeoGebra color.
For a color-table target with opacity, use a preset color reference to
transfer both channels.

For the marker and decoration keys, a `remap` hit with a literal target
reports `ggb_style_literal_remap_omitted` and does not pin the target.
A matching preset reference can transfer, as can representable values
computed from the source or returned unchanged on a miss. The existing
numeric point-size and line-width tables are unchanged.

A sheet-colored fill still paints ordinary shapes at nonzero alpha.
Angle markers keep their classic exception, where a solid fill matching
the sheet is invisible.

Legacy imported dashes use a 0.65 ratio for positive GeoGebra line codes
and the classic style period (default 10 style px). A zero code adds no
dash ratio of its own. Explicit patterns or ratio settings from the style
retain their usual precedence. This patch is an alternative to the direct
GeoGebra overrides, not a second layer over their exact patterns.
Native polygon bodies and sectors have solid outlines. The facade reports
`ggb_style_key_unsupported` when an active dash from the source would be
used by a classic exporter, including TikZ polygon and sector outlines
and JSXGraph sectors. Polygon edges are separate segments and can have
their own dash patterns. An imported dash can still force a butt cap on
the open arc of a sector. Angle markers in native paint only read an exact
pattern when the style selects dashed arcs.

The facade also projects saved arc sizes and angle ranges, arc counts,
ticks, arrow ends and chevrons to the owning angle or segment. An angle's
`arc_size_px` is the starting size, before the style's automatic radius,
right-angle sizing and fit rules. Decoration strokes follow the owner,
except for the independent color of an explicitly authored native mark.
Segment ticks use their own `tick_width_px`; angle arcs, squares and
chevrons use the owner's stroke width. A right-angle square remains part
of its angle and does not create an additional mark operation. GeoGebra's
view-wide right-angle dot is not imported by the classic renderer and is
not synthesized here.

The synthetic contract at `parity/v1/style_import/marks.json` includes the
raw records, direct overrides, and classic-backed patches and paint. Its
`animageo-ggb-mark-import-parity/v1` cases include a vector head and the
rendered phase of a clipped ray. The `manualMark` case applies its document
patch after the named style case to test a mark's independent color. Run
`python -m animageo.native.style_import_fixtures --check` to validate it.

Each diagnostic has `code`, `key`, `name`, and `reason`.
`ggb_style_projection` means the classic style winner differs from the native
stack or a proposed preset reference does not resolve to the classic value
there. The key is not pinned. This can happen when a reference uses the
source background in classic and a different rendering background in native.
When both stacks
use `fill: "stroke"`, the comparison uses the projected stroke, if any.
The fill continues to follow the outline and gets no override of its own.

Native rendering does not run GeoGebra import policies on existing
documents. Literal policy constants are not added as overrides.
If a constant differs from the native default or overlay, the transfer reports
`ggb_style_projection`. Use shared defaults or a type overlay
when the style should set the same value in both renderers.

`style_type_alias` identifies different or incompatible style types.
`ggb_style_input_invalid`, `ggb_style_key_unsupported` and
`ggb_style_value_invalid` cover individual inputs or paint values that
cannot be transferred. A missing record or an unsupported version returns
an empty patch with `ggb_style_input_missing` or `ggb_style_input_version`.
The compiler rejects arithmetic directives such as `scale:` on color
keys with a style validation error naming the offending key. The compiler
and resolver do not load Manim. If the
record or library version differs between analysis and commit, analyze the
source again instead of reusing the old patch.

#### Version 1 style input

`build_ggb_style_input(info=None, *, raw=None, name=None, classic_style_type=None,
font_size_px=None)` builds the record from scan metadata, classic
`elem.ggb_raw`, or both. When a classic record is supplied, even its
omissions are authoritative for the import layer; scanner values do not
fill its gaps. The scan supplies additional metadata such as the local
text size and is a fallback for objects without a classic record. Supply
the actual lower-case classic resolver type, such as `circle` or
`circlesector`, not a guess from an XML type such as `conicpart`. The builder normalizes the scanner's label when `name` is omitted.

| Fields | Meaning |
|---|---|
| `version: 1`, `name`, `elem_type`, `classic_style_type` | Format version, normalized classic name, XML type, classic resolver type |
| `obj_color: {r, g, b, alpha}` | Raw 8-bit RGB and original alpha fraction |
| `point_size`, `point_style` | GeoGebra size and marker code |
| `line_thickness`, `line_type`, `line_opacity` | Raw thickness and dash code, opacity on the 0–255 scale (255 for an omitted opacity on a present line style) |
| `arc_size`, `angle_style`, `decoration_lines`, `decoration_flipped` | Saved angle and decoration fields, when available |
| `show_object`, `show_label`, `label_mode`, `label_caption`, `label_dynamic_caption`, `label_offset_px` | Saved visibility and label metadata; offset is `[dx, dyDown]` |
| `font_size_px`, `text_font_size_px` | Source GUI font and optional separate GeoGebra text-object size |

Only the identity and version fields are required. The classic resolver
type is `null` if it could not be determined. Omitted raw fields differ
from zero, false or a solid line code.

Request the record with `native.from_ggb(..., style_input=True)` or the
CLI flag `from-ggb --style-input`. It appears as the optional
`elements[].ggb_style_input` field. The report remains
`import_report.v1`, and its existing `library` field identifies the
version that produced the record. The flag defaults to false. With it
off, the raw records are omitted; the same direct `elements[].ggb_style`
values are available in either mode.
Clients validating against an older closed schema should leave the flag
off until they update it.

Records reuse the source scan and the parsed classic style. Raw visibility
and caption fields are captured before evaluating conditions and dynamic
captions. Invalid or non-finite raw fields are omitted, as are captions
over 500 characters and dynamic caption references over 200 characters.
The opt-in report is strict JSON. A legacy field that becomes non-finite
during conversion is omitted, with a `nonfinite_report_value_dropped`
warning identifying the field.
The importer keeps its existing archive and object limits. No raw records
are added to the construction document.

The appearance resolver transfers paint, including label color and font
size, but does not transfer label placement, text mode, decorations, or
the view. It does not recalculate overrides when the style changes.

#### Visibility

The optional `visible: bool` result is a separate field, not a paint
override. If present, copy it to `appearance[id].visible`.
`sources.visible` indicates which explicit rule won, in precedence order.
A named rule uses `per_name`, a type rule uses `style`, and an import-policy
decision uses `policy`. If no rule produces an explicit boolean, including
on a policy `remap` miss, keep the document's saved or evaluated visibility.

#### Fills and boundaries

For a regular polygon, [`polygon.regular_ggb`](ops/polygon.regular_ggb.md)
keeps the vertices and zero-length sides at the common point when the
defining endpoints coincide. Separating the endpoints restores its shape.

The polygon's own fill and outline are independent of its named side
segments. Those sides keep their own paint and visibility. For a polygon
with dependent vertices or gaps in the XML output list, each named side
is a separate `segment.by_points` referencing only its two endpoints.
It can remain defined when a different vertex disappears. Such segments
carry `appearance[id].polygonSide = true` (registry 1.17), so the layer
rule also applies after saving and reloading the document.

`rendering.polygon_boundary_layer: "top"` raises side outputs to layer 10
without raising the polygon's own outline or unrelated segments. Like
the classic style application, this setting takes priority over type,
name and stored side layers. Turning it off restores normal layer
resolution without modifying the stored overrides.

Use `rendering.fill_order: "construction"` in the shared style snapshot
to select the classic fill layering instead of native area order. In
this mode a native closed conic's separate fill follows the effective
body layer at render time. An explicit `z_index_fill`, including a
preserved GeoGebra layer, takes precedence. The transfer does not pin the
automatic layer. Native uses its own deterministic tie-breaks within a layer.

Transfer reads the existing `fill_pattern` and `hatch_*` style keys for
types that draw them, not hatch attributes in the GeoGebra XML. Hatch ink
has its own opacity and can be visible even when the solid fill has
alpha zero. For actual area-fill presence and order, use `fillOrder` and
`partOrder` from `resolve_paint`. An ordinary function graph has no fill
channel and is not converted into a native region by a paint override.

The synthetic contract matrix ships as
`animageo/native/parity/v1/style_import/matrix.json`. The companion
`fills.json` includes the synthetic source XML, document, patches, classic
values and native paint including the full part order. It identifies
differences caused by intentional color and style omissions and includes
world-space endpoints of hatch segments clipped to a concave polygon.
Check both with `python -m animageo.native.style_import_fixtures --check`
or check just the fills with `python -m animageo.native.fill_import_fixtures --check`.

### Imported appearance and sliders

For points, lines, segments, rays, vectors, polygons, circles, conics
and circular arcs or sectors, `<fixed val="true"/>` sets
`appearance[id].locked = true`. Editors can use this flag to prevent
manual dragging of the object. Its anchors keep their own locks and
can still move independently. Saved keyframes and dependencies remain
active. Numbers and controls keep their existing editing rules.

When an object has `<condition showObject="…">`, a supported condition
overrides the raw `show.object` flag. The importer sets
`appearance.visible` and the report's `hidden` field from saved XML values.
The supported syntax is Boolean references (including saved checkboxes),
`true` and `false`, parentheses, `!` / `¬`, `&&` / `∧`, `||` / `∨`,
and numerical comparisons (`<`, `≤`, `>`, `≥`, `=`, `≟`, `≠`),
including chained comparisons, saved measures and `x(A)` / `y(A)`.
Unknown or unavailable values and unsupported syntax leave the raw flag in
place and include the condition in the `conditional_visibility_dropped`
warning. By default the report lists the condition as dropped and the
document keeps the saved visibility.

Pass `live_controls=True` or use the CLI option `--live-controls` to keep
supported conditions and independent checkboxes live (registry 1.17).
The importer turns each independent checkbox without a script into an
editable `number.free` with minimum 0, maximum 1 and step 1. The entry
`appearance[id].control` is `{"kind": "checkbox"}`. The checked state
corresponds to the value 1. A computed Boolean stays unsupported.

For a rule with a retained target and compatible references, the
importer writes [`appearance[id].showIf`](kernel.md#conditional-visibility-registry-117).
Its base visibility starts at true because the saved flag already
accounts for the rule. Evaluation, timeline sampling, paint and exports
apply the rule to the current geometry. The report still records the
initial visibility. A rule outside this grammar or the tree budget
keeps its saved flag and the loss diagnostic.

With the same option the importer recognizes a visible button with one
`ggbscript` click handler in the `val` attribute. The entire action has to
match one `SetValue` call. The target must be an independent numeric input
without a script. The second argument can be a finite literal or that same
number plus or minus a nonnegative literal, optionally capped by a single
`Min` or `Max` with a constant. For example, `SetValue(n, Min(n + 1, 5))`
becomes the following metadata on the target number.

```json
{
  "control": {
    "kind": "buttons",
    "buttons": [
      {"name": "next", "label": "Next", "action": {"kind": "add", "value": 1, "max": 5}}
    ]
  }
}
```

A host can apply `set` or `add` to the current evaluated number, clamp to
the action's optional `min` and `max`, then apply the number's own bounds
in the same edit. The target can be hidden. Its buttons keep their source
order. Use plain text for names and labels, escaping them in any markup.
Groups are limited to 64 distinct button names per input. Each name and
label holds 1–200 characters without controls. A missing caption uses
the name. The report carries `control: {kind: "button", target: id}` on
each transferred button, with empty `native_ids`. Hidden or conditional
buttons, dynamic captions, additional handlers and other script forms
remain untransferred. Changing a target to an incompatible operation
removes the control and records its ID in `effects.removed.control`.

Every conditioned entry has `visibility_condition`. Its `expression` is the
original GGB text, `refs` lists known references in source order as
`{ggb_name, ggb_type}`, and `value` is the saved Boolean result or `null`.
These references do not become geometry edges in `depends_on`. The top-level
`boolean_dependents` index maps each referenced Boolean's GGB name to its
conditioned entries as `{ggb_name, native_ids}`, including unresolved
conditions and entries with no native IDs. Saved Booleans carry
`ggb_value: {kind: "boolean", value}`.

The top-level `interactivity` list names the behaviours that did not transfer:
`checkbox`, `button`, `condition` (resolved conditions only), `script` and
`animation`. It may be empty. Transferred rules and controls are omitted
from the reported losses.

`lineStyle` types 0, 10, 15, 20 and 30 use the pixel sequences of
[GeoGebra's `EuclidianStatic.getStroke`](https://github.com/geogebra/geogebra/blob/main/source/shared/common/src/main/java/org/geogebra/common/euclidian/EuclidianStatic.java).
For width `w = thickness / 2`, the sequences are solid (`[]`),
`[4+w, 4]`, `[8+w, 8]`, `[w, 3]` and `[8+w, 4, w, 4]`.
`ggb_style.stroke_dash_pattern_px` is authoritative. Its 2 or 4 positive
lengths are style pixels; an empty array explicitly selects a solid stroke.
Unlike `stroke_dash_ratio` / `stroke_dash_period_px`, an explicit sequence
is never fitted to path ends or a closed circumference. SVG, PDF, EPS, TikZ
and the video camera use the same lengths. JSXGraph uses its nearest fixed
preset, including preset 6 for dash-dot. Ratio and period remain in the
report for older consumers; they approximate dash-dot. Unknown line styles,
and dashed polygon/angle/sector outlines unsupported by the renderer, have
`line_style_unsupported` warnings.

Direct appearance also carries an angle's saved `arcSize` as `arc_size_px`
and maps `angleStyle=2` to `angle_range: "reflex"` (other saved codes use
`"minor"`, as in classic). Segment decorations 1–3 are ticks and 4–6
are chevrons. Angle decorations 0–2 are one to three arcs, 3–5 add one to
three ticks across the arc, and 6–7 select an arrow at an arc end.
An explicit `decoration=0` emits `tick_count: 0` for a segment and
`tick_count: 1` for an angle. A missing or unknown code emits no count. If
classic draws the supplementary sweep, the saved arrow end is swapped to
match it. A bare candidate document does not apply the report's appearance
overrides. Apply the classic-backed or direct overrides to put the markers
and their labels at the selected size.

If any object has a nonzero layer, imported drawn elements receive separate
`z_index`, `z_index_fill` and `z_index_label` values, with 100 native z units
between consecutive GeoGebra layers. This places every fill, outline and
label above the previous layer. Invalid layers and layers of untranslated
objects remain `dropped: layers`; translated layers do not.

GeoGebra import also records a dense `paintOrder` on native elements,
including hidden ones and objects in layer zero. It records the source's
draw order: GeoGebra layer, the XML object's GeoClass drawing priority,
its construction position and then its numeric command output slot. An
unknown class keeps its construction position in the source layer.
Hidden import helpers are ranked next to their owner when one is known.
The Notes-specific XML `<ordering>` is not replayed.

Geometry labels are imported independently of color and other style choices.
Missing `<show>` or `label="false"` leaves the imported label off. This does
not change the name-label default for points authored directly in native.

Modes 0, 1, 2 and 3 request the name, name and value, value, and caption.
Modes without a separate interpretation fall back to the name. A value
request on an object without a scalar label value, such as a point, also
falls back to the name, as in classic AnimaGeo. Segments, angles, polygons,
and circles use their live scalar values. An integer kernel `<decimals>`
from 0 through 15 sets their imported precision. Classic AnimaGeo instead
uses the style's `label_value_precision` for these labels, so a consumer that
reproduces a classic rendering can remove the imported
`overrides.label_value_precision` and let the style decide. Free text is drawn
as its own content, not as a label on that content.

Mode 9 requests caption and value. It uses a live name-and-value label
when no caption is supplied, or only the caption when there is no scalar.
An empty or whitespace-only static caption counts as absent.
When both are needed, the importer saves the combined caption and value
as text. Closed TeX fragments keep their delimiters and existing TeX
escapes are preserved. An unclosed math delimiter hides the label with
`label_caption_unsupported`. A mixed caption gets a separate math fragment
for the appended value. This saves the initial text without changing the
document format.

In a GeoGebra caption, `%n` inserts the original object name. Native import
keeps both percent signs in `%%`, exactly as GeoGebra does. For example,
`%%n` and `%%v` remain literal and do not trigger substitutions. Unknown
pairs such as `%q` remain literal too.
The importer snapshots `%v` for points, vectors, segments, angles, and
polygons. It also snapshots `%x`, `%y`, and `%z` for 2D points and vectors
(with a zero third component), and for saved line coefficients. The
displayed equations of defined lines, circles, and other conics are not
reconstructed for `%v`. A circle's scalar radius is not its equation.
An explicitly undefined saved angle or conic is represented as `?`.
Malformed or unavailable saved values and unsupported inserts (including
`%c`, `%d`, `%f`) hide the label with a named `label_caption_unsupported`
warning. An explicitly undefined or malformed saved value is never
replaced with the value of the rebuilt geometry. An empty or incomplete
saved coordinates tag is malformed, not missing.

A `dynamicCaption` source applies only in modes 3 and 9. Missing or
non-text sources fall back to the ordinary caption or name. A supported
GeoText source can supply a snapshot even when hidden or unplaced.
Constant text needs no warning, and its own text is literal, not a second
caption template. An intentionally empty GeoText stays empty.
Caption snapshots use the file's decimals from 0 through 15 (default 2),
independent of the precision limit for editable GeoText templates.
Unsupported source expressions, cyclic text references, and TeX get
`label_caption_unsupported`. Frozen text that would have updated
(GeoText dependencies, value inserts, or a joined caption and value) gets
`label_caption_simplified`. The report keeps the snapshot in `label`
and describes the simplification in `warnings`. The object's `category`
and `value_check` still describe the geometry. A verified angle can stay
editable while its caption is fixed, and a value mismatch remains visible.
Labels are not evaluated when the `label` flag is off or `<show>` is
absent. An enabled label may still be snapshotted for an object that is
currently invisible.

Visibility is retained. By default, `labelOffset` becomes `label.offsetWorld`, divided
by the source view's x/y scales with its screen Y inverted. A missing or
invalid scale has `label_offset_dropped`; the displacement is relative to
the native label anchor, not a claim of pixel-identical GeoGebra placement.

To keep the original position instead, use
`from_ggb(..., label_placement="ggb")`, or:

```sh
python -m animageo.native from-ggb construction.ggb --label-placement ggb -o construction.json
```

For geometry labels this stores `appearance[id].label.ggbPlacement` instead
of a world lock. It stores the source pixels (right and up), the source
scale, and relevant font, point size and vector thickness metadata. An
absent `labelOffset` is a zero offset from the classic type-specific base.
The source unit is the GeoGebra view's `scale` for both axes, matching the
classic renderer even when its XML also contains a different `yscale`.
The original position is replayed with the selected style and export view.
This option does not import label text, colors or marker styling differently.
See [Appearance](kernel.md#93-appearance) for the field and the precedence
of manual edits and style anchors.

For promoted free text, the same source scale converts both offset
components to a world displacement from the text's top-left anchor.
Function graphs still have no rendered label. In this mode a requested
function label is omitted and reported as `label_type_unsupported`.

Numeric slider bounds come from `<slider min max>` and their step from
`<animation step>` (the legacy `slider step` is also accepted). Numeric
literal bounds and positive steps go to `number.free` / `number.angle`.
For angle sliders, a finite decimal literal with a degree sign such as
`-90°` or `0.1°` converts to radians in either bound and in the step.
Bare values, saved inputs and timeline keys are already in radians.
For an input outside the range the document keeps the raw value.
Evaluation clamps the value after interpolation.
A bound that names a number or an angle on an independent slider uses
[number.bounded](ops/number.bounded.md) or
[number.bounded_angle](ops/number.bounded_angle.md). A geometric angle
is measured in radians. A linked range is checked on every evaluation.
A temporarily undefined limit opens that end of the range. If neither
limit is available, the slider keeps its input value. A reversed interval
is undefined. For a confirmed input change, merge the result of
`native.bounded_inputs(doc, inputs=proposed)` into the same transaction
to retain any constrained values when the range expands.

Unsupported expressions, nonfinite or inconsistent literals and invalid
steps have `slider_range_dropped`. The saved number remains editable
without these constraints. A step is an editing hint, so evaluated values
can lie between steps. The slider bar and its label
are not drawn and have `slider_display_dropped`.

A source with `playing=true` produces an `animation_dropped` warning for
that object, an `animation` entry in `dropped`, and `animation` in
`interactivity`. The `animation_settings_dropped` warning also appears on
paused objects. It lists the saved playing state, speed, type and step
where present. Only the first warning indicates autoplay. Import never
starts playback or synthesizes a timeline from these settings. A supplied
keyframe timeline remains independent of GeoGebra's built-in motion.

Consumers must accept the new explicit dash sequence and label z key, and
retain layer/precision overrides when choosing their own colours. The web
integration needs its generated style contract and its validation/semantic
key lists updated together; older consumers can only use the ratio fallback.

`ggb_value` of a text (1.10.0a2, `native.has("import_report.text_template")`)
is `{kind: "text", text, anchor, anchor_ref?, screen?, template?, refs?,
decimals?, shown?}`:

- `text` — the GeoGebra expression (a literal without its quotes);
- `anchor` — `[x, y]` of every text that has a place: its start point, the
  saved position of the point it is attached to (`anchor_ref` — that point's
  name), or a text fixed on the screen — its pixel in drawing coordinates
  (`screen: true`); `null` — no place in the file;
- `template`, `refs`, `decimals` — for a text that is a `+` of literals and
  objects: the template of `text.free` (`{k}` — item `k` of `refs`, the
  braces of a literal doubled) and its references `{ggb_name, as}`, where
  `as` is what GeoGebra prints: `point`, `number`, `angle` (degrees),
  `length` (of a segment: `measure.length`), `area` (of a polygon:
  `measure.area`); `decimals` — the rounding of the file. A part that is not
  such an object (`x(A)`, a function, a command) — no template;
- `shown` — the text as the file shows it, from the saved values (the
  classic `resolve_text_string` gives the same).

The importer builds `text.free` for supported literal/reference concatenations
and for `Text("literal", (x, y))` or `Text("literal", A)`. The command's
string follows the same text and TeX checks, and its position must be a
literal pair of finite coordinates or a point reference.
If the live anchor is rejected, a decoded literal and any saved position
remain in the static report. A command with neither is not a `picture`.
The anchor is `anchor_ref` or a hidden fixed point at `anchor`; segment lengths,
polygon areas and geometric angles use hidden measure operations. A text becomes
`editable` only when its evaluated string and anchor match the saved values.
Ordinary TeX becomes native inline math, including `\[...\]` as
`$\displaystyle ...$`. Literal braces survive template escaping.
A literal formula ending in an open numeric `\sqrt{…` group gets its
closing brace, matching GeoGebra's end-of-input group handling. No macros
are expanded. Unknown macros, other unsupported expressions and invalid
delimiters remain `picture` with a reason and detail. The shown string
must match exactly after normalization, while a live anchor is checked
with the standard geometry import tolerance. Visibility is retained.
The web may build remaining supported text templates from the report
after its own value check.

`depends_on` of every object names the objects of the file its definition
refers to outside the string literals (1.10.0a3,
`native.has("import_report.text_literals")`): the letters of the LaTeX
formula of a fixed text (`"$S = \frac{1}{2} a h_a$"`) are no references, so
such a text has no `depends_on` and a template without references (`refs`
`[]`); `"S = " + a` keeps `depends_on` `["a"]`. A name with an index in
braces (`t_{AB}`) is one name.

`seq` of the operations follows the construction protocol (the XML order);
`steps` (groups) appear only when the XML has breakpoints — a step is the
protocol up to a breakpoint inclusive, the rest is the last step.
If a damaged file interleaves dependencies so these groups form a step
cycle, the import keeps the geometry, omits the conflicting explicit groups
and reports `protocol_steps_dropped`. `native.steps` then orders individual
operations by their dependencies (1.11.0rc13).

### Embedded PNGs

Pass `embed_images=True` to `native.from_ggb` or use the CLI option
`--embed-images`. Check for support with
`native.has("from_ggb.embed_images")`. The default still reports images
as dropped.

The importer accepts one local PNG member per image, with two
`startPoint` entries numbered 0 and 1 (the lower corners). A named point
must resolve to a verified native point. A finite homogeneous coordinate
becomes a hidden, locked point owned by the image. Both anchors update
the [image](ops/image.by_corners.md) when the construction moves.
Source visibility, foreground layer and fixed state are preserved.
Screen-fixed positions, background images, cropping, centring and an
extra opacity multiplier are outside this profile. Per-pixel alpha is
preserved.

Only the referenced archive member is read. It must be unique,
unencrypted and stored or deflated. No network request or filesystem
extraction is involved. Metadata is discarded, and all consecutive
pixel chunks are combined after verification. See the
[PNG limits](ops/image.by_corners.md#embedded-asset) for dimensions,
checksums and shared budgets. Decoding and storage have separate limits
of 768 KiB and 8,388,608 pixels each. The importer reserves the size of
the cleaned PNG and all its pixels before decompressing the scanlines.
A failed scan still consumes that allowance. Each member is checked once,
while each saved copy counts toward the document limits.
The document carries the data only in `appearance[id].png`. The report
contains neither the payload nor the archive path.

A missing or corrupt file gives `image_invalid`. An unsupported
placement or pixel format gives `image_unsupported`. Size limits give
`image_budget_exceeded`. Each refusal keeps the `image` reason in the
report. Partial import continues with the remaining geometry and images.

### Saved pen strokes

A readable `PenStroke` is `ink` with a separate `ink` payload, not a document
operation. `ink.parts` has one record per contiguous subpath. Each record
has a stable `id` and `points` as `[x, y, t]` in world coordinates. `t` is
the zero-based point index in that part, not captured time. A break starts
a new part instead of joining paths or emitting non-finite coordinates.
An empty defined stroke has no parts and raises `ink_empty`. For a hidden
stroke, `ink_hidden` accompanies the `hidden` flag, including a visibility
condition that resolves to false. Both stay in the report. Neither can
supply a visible picture by itself. A missing coordinate field gives
`ink_geometry_missing` and a dropped ink entry. A report can contain
private annotations. Keep it separate from public documents and drawings.
`strokeCoords` supplies samples directly.
For `strokeBezierCoords`, cubic segments are subdivided to a flatness
bound of 0.25 saved-view pixels, rather than drawing the control polygon.
Malformed paths and unsupported styles retain their previous refusal.
Each file has a budget of 200,000 decoded points and 2,000 subpaths.
Subdivision spends it as points are produced, including work on a stroke
that is later discarded. An over-budget stroke is reported as
`ink_budget_exceeded` and `dropped: ink` instead of returning a partial path.
Missing line-style attributes default to solid and opaque. An invalid
explicit `type` or `opacity` is reported as `ink_style_invalid` and
`dropped: ink`.

Stroke styling uses `kind: "pen"`, `color: {hex: "#rrggbb"}`, `opacity` in
`[0, 1]`, `widthGgbPx` (half the serialized line thickness), and
`widthWorld = widthGgbPx / viewScale.x`. `viewScale: {x, y}` records saved
pixels per world unit. `layer` is the GGB layer and `zOrder` orders pen strokes
by layer and then construction order. `renderLayer: "over"` and
`renderMode: "annotation"` identify the presentation. The element's `hidden`
flag also applies to the stroke, including resolved show conditions. These
fields describe the saved stroke. A consumer must still compare the rendered
picture, especially for translucent ink, unequal x/y scales, or overlap with
other layers.

## 6. Untrusted input (plan §7)

A `.ggb` is data. `from_ggb` refuses before parsing (`native.ImportRefused`,
`.code`): `import_too_large` (file 20 MB, 50 entries, 50 MB unpacked by the
headers and by a bounded read — a zip bomb with lying sizes too, XML 10 MB),
`import_not_ggb` (not a zip, no `geogebra.xml`), `import_too_many_objects`
(3000), `ggb_invalid` (a `DOCTYPE` or `ENTITY`, XML deeper than 64, broken
XML). The archive stays in memory. The importer never executes scripts. The classic parser turns GGB expressions into Python for
`dsl.run`; `ggb_parser._check_ggb_code` now refuses there anything but one
assignment of an expression — no `__dunder__` name, no private attribute, no
lambda, comprehension or definition (before 1.10.0a1 a `.ggb` expression
could reach `object.__subclasses__()`). `tests/native/test_native_no_exec.py`
keeps `exec`, `eval`, `compile`, `subprocess`, … out of `animageo.native`.

1.10.0a2, after fuzzing (`tests/native/test_native_l5_fuzz.py`, marker
`fuzz`; the random series are `slow` too): the outcome of any input is a
report or `ImportRefused` — never another exception, never a hang (each case
runs under a 20 s deadline). What the fuzzing changed:

- refusals: any damage of the archive (a broken deflate stream, an unknown or
  encrypted method, a wrong CRC) is `import_not_ggb`; a `DOCTYPE` is refused
  in any encoding (UTF-16/32 too, by the parser, not by a byte search); an
  encoding Python cannot decode is `ggb_invalid`; an object name longer than
  200 characters is `ggb_invalid`;
- a regular polygon takes 3 to 100 vertices (`unsupported_signature`
  otherwise); the classic `Polygon(A, B, n)` refuses more than 10 000;
- a name defined twice: the first definition wins, the second — a command,
  an expression or an `<element>` — is the warning `duplicate_definition`;
  an output of a command without its own
  `<element>` is not an object of the report, its dependents are
  `parse_error`;
- a free input whose value fails the check (a point at infinity, a
  non-finite value) is `differs`, not `editable`; a view with non-finite or
  empty bounds is ignored;
- the categories are set dependencies first and then settled
  (`report.settle`): the closure is exactly the dependents of unsupported
  objects, and an editable object never refers to an element that is not in
  the document — whatever the order of the XML, a cycle or a dangling name;
- the long strings of the report are cut to the schema (`signature` 80,
  `app` and `ggb_version` 40).

## 7. Command line

```text
python -m animageo.native from-ggb <file.ggb> [-o doc.json] [--report rep.json] [--style-input] [--namespace UUID] [--mode partial|strict]
python -m animageo.native convert map [--check] [--coverage <dir> [--json]]
python -m animageo.native convert corpus record|verify <dir> [--expected <dir>]
```

`from-ggb`: exit 0 (`partial`, even with objects that do not translate), 1 —
`strict` with objects that are not editable, 2 — a refused or missing file.
Without `--namespace` the IDs come from the sha256 of the file.

### Import audit

```text
python -m animageo.native import-audit <paths…> [--weights FILE] [--json OUT] [--web-registry X]
```

`import-audit` (`convert/audit.py`) imports every `.ggb` file of the paths (a
directory — its `*.ggb` files recursively) as `from-ggb` does without
`--namespace` and prints one line of totals, and with `--web-registry X` a
second one (see below). With map version 7 and `--web-registry 1.9`, the
weighted corpus of 221 files gives:

```text
library files 221 full 209 objects 4885 editable 4850 lost 14 picture 20 differs 1 value_unchecked 1
web at registry 1.9 files 221 full 206 objects 4885 editable 4839 lost 18 picture 27 differs 1 value_unchecked 1
```

The examples directory, with unit weights (149 files), gives:

```text
library files 149 full 122 objects 4875 editable 4647 lost 139 picture 74 differs 15 value_unchecked 14
web at registry 1.9 files 149 full 118 objects 4875 editable 4539 lost 207 picture 115 differs 14 value_unchecked 14
```

Applying the same corpus weights to examples counts one 42-object file
twice (150 weighted files): library editable 4689, web editable 4581;
lost, picture and differing counts stay the same. Compared with 1.14.0,
the library gains 11 editable objects in the weighted corpus and 108 in
unit-weighted examples. A consumer on registry 1.9 cannot recompute the
new expression operations yet.

- `files` — the files, each counted with its weight: `--weights` is a JSON
  object `{sha256: count}`, a file not listed counts once;
- `objects`, `editable`, `picture`, `differs`, `interactive`, `ink` — the
  entries of the reports by category; `value_unchecked` — the part of
  `differs` with that reason;
  `lost` — `unsupported` + `closure`;
- `full` — unchanged strict criterion: a document, only editable objects and
  no `dropped` kinds;
- `picture_full` — a document or nonempty saved ink, no unsupported, closure,
  picture or differing objects, no unresolved conditions, and no dropped
  features except scripts, animation and resolved show conditions. An
  independent checkbox or button does not disqualify the saved picture.
  This is a coverage indicator, not a rendered image comparison.

A refused file counts in `files` only (`refused N`). A file whose import
fails with an exception is `errors N` and the exit code is 1.

`--web-registry X` adds the line `web at registry X` of a consumer that knows
the registry up to `X`: an operation whose `since`, or the `familySince` of a
type in one of its family slots, is newer than `X` is not recomputed there. An
editable or differing object it produces, or built on a hidden helper it
produces, is a `picture` (`web_capability_missing`); the editable and
differing objects that depend on it (`depends_on`, any chain) are `closure`.
`--json OUT` writes `animageo.import_audit` v1: `totals` (`library`, `web`)
and a row per file — `path`, `sha256`, `weight`, `outcome` (`report`,
`refused` or `error` with `code`), the counts (including the
`full` and `picture_full` flags), `interactivity`, `dropped`, `elements`
(`[name, type, category, reason, command, signature]`) and `web` (the counts
and `changed`: `[name, category, reason]` of the objects the filter moved).

## 8. Corpus and expectations (1.10.0a2)

`convert corpus record <dir>` writes for every `*.ggb` under `<dir>`
(recursively) the expectation `<expected>/<sha256>.json`
(`animageo.import_expectation` v1, `convert/corpus.py`): the outcome — a
report or a refusal with its code —, whether there is a document, the
summary, the dropped kinds, the warning codes and `[name, category, reason]`
of every object, one per line. No IDs and no values: a change of the
document that keeps the categories keeps the expectation. `verify` compares
(exit 1): a file without an expectation, another outcome, category or reason,
a report that breaks `report_problems`. `--expected` defaults to
`tests/native/import/expected`, where the expectations live in git (the
files of a real corpus do not: other people's work); an expectation changes
only with its reason in the commit message.

`convert map --coverage <dir>` counts the objects of the corpus by category
and by key — the `dsl_map` key of a translated command, else
`command:<GGB command>`, else `type:<GGB type>` (free objects); `--json`
prints the same as JSON with `editable_share`.

The deliberate files `tests/native/import/synthetic/*.ggb` (24: 3D, CAS,
spreadsheet cells, scripts and a button, lists, a macro, breakpoints, a DTD,
a zip without `geogebra.xml`, pictures only, texts, a function and its
closure, an expression argument, dropped effects, a random point, styles,
user-interface objects, regular polygons; 1.10.0a3: numbers by the
expressions GeoGebra writes, a fixed LaTeX text with names in its formula,
`AngleBisector`) are the output of
`tests/native/ggb_synth.py` (`python -m tests.native.ggb_synth` rewrites
them; a test compares them entry by entry), each shows what it is for
(`test_native_l5_corpus.py`), and their expectations are in
`tests/native/import/expected/`.

Speed (`test_native_l5_speed.py`, `slow`, the numbers are printed): a file
of 3000 objects (the limit; groups of a triangle with its midpoints, medians,
centroid, a circle, a perpendicular and the medial triangle, all editable)
imports in 4.0 s against the budget of 30 s; `from_construction` of a scene
of 300 operations takes 0.1 s against 1 s.

Style witness (`test_native_l5_style_witness.py`, `slow`, manim): ten files
(the six real ones and four deliberate) are drawn by the classic `loadGGB`
and by `native.render` of the document with `ggb_style` as
`appearance.overrides`; the objects that do not translate are hidden in the
classic drawing. The SVGs are compared by features, not pixels: the multiset
of strokes (colour, width in pixels, opacity, dash) and fills (colour,
opacity) of the paths is the same. The witness found that a shape without
fill (alpha 0) lost its fill keys and was drawn with the default fill of the
style; `ggb_style` now carries `fill_opacity` 0, and
`test_native_l5_ggb.py` compares `ggb_style` with the classic
`elem.ggb_style` key for key.


Registry 1.11 uses map version 8. Its function-analysis catalog lists
`function.roots_polynomial`, `function.extrema_polynomial`, `function.value`,
`function.root_near`, `function.root_interval`, `function.roots_interval` and
`function.extrema_interval` in `opsWithoutClassic`, so both directions of the mapping remain explicit.
This metadata does not add GeoGebra Root/Extremum source translation or change
any existing classic command row. All seven native operations and their analytical
fixtures can be used independently of that later import work.
