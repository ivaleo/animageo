# text.block

A width-constrained text block anchored at a point. The content version
determines the minimum operation registry.

| Content | Minimum registry | Required feature |
| --- | --- | --- |
| `text-block/v1` | 1.14 | `native.has('text.block')` |
| `text-block/v2` | 1.16 | `native.has('text.block.v2')` |

Before loading a document on a worker or saving an edit, inspect each
`text.block` argument at `/operations/{id}/args/content/value/version`.
For v2, require registry 1.16 or newer on the document and worker and check
the feature on each reader, editor and renderer. On rollback, reject
unsupported versions with `needs_newer_registry` before an older reader
can interpret the argument. Reading a v1 document preserves its version.
`native.min_registry_version` accounts for both content versions. Editing
a block can raise the document's minimum version. Undo can restore the
entire previous snapshot. Keep live ID references in `text.free`.

| Argument | Tagged kind | Meaning |
| --- | --- | --- |
| `anchor` | `ref` | Required point reference; top-left of the logical rectangle |
| `content` | `text-block` | Required `{kind: "text-block", value: content}` |
| `widthEm` | `number` | Width in selected-font em, 4–120; default 30 |
| `size` | `number` | Text-style size multiplier, 0.5–4; default 1 |
| `align` | `string` | `left`, `center`, `right`; default `left` |

The output slot is `text`, of element type `text`. Invalid dimensions/alignment
produce `invalid_parameter`; invalid content fails structural loading. A missing
or undefined anchor follows the usual reference/upstream rules. No truncation.

## Literal content (v1)

```python
from animageo import native

content = native.normalize_text_block("Условие задачи\nДано: $5 и {0}\n\nРешение")
# {"version": "text-block/v1", "paragraphs": [
#   {"runs": [{"kind": "text", "text": "Условие задачи"}, {"kind": "break"},
#             {"kind": "text", "text": "Дано: $5 и {0}"}]},
#   {"runs": [{"kind": "text", "text": "Решение"}]}]}
assert native.text_block_plain_text(content) == "Условие задачи\nДано: $5 и {0}\n\nРешение"
layout = native.layout_text_block(content, widthEm=12, size=1, align="left",
                                  text_style={"font_size_px": 16})
```

CRLF/CR normalize to LF; tabs become four spaces. A single LF is a `break`;
a pair of LF separates paragraphs. Empty/leading/trailing lines remain. Every
text run is literal: `$`, `\`, `{0}`, `%v` and HTML never execute or interpolate.
There is no formula support in this version. Structured input must have exactly
the canonical shape emitted by normalization; extra fields, noncanonical runs,
embedded LF/CR/tabs, NUL and lone surrogates are rejected.

A block can contain 1–200 paragraphs and 20,000 Unicode code points of
reconstructed text, including LF (two between paragraphs). Run counts are
bounded before joining. All validation errors identify their field and limit.

The renderer counts all blocks in the scene, including hidden blocks, before
allocating geometry. It accepts at most 200 blocks, 32,000 code points and
60,000 glyphs in total. One code point can produce several glyphs. The scene
also has a budget of 8,500,000 Bézier control points, estimated conservatively
at 312 per base glyph and 56 per accent for v1. A scene can reach that budget before
reaching either text limit. Raster previews and video frames allow up to
16,777,216 pixels and 8,192 pixels per side. Exceeding any render budget raises
`ValueError`.

## Literal layout (v1)

`native.layout_text_block(content, widthEm=30, size=1, align='left', *, text_style=None)`
uses the bundled RusTex T2A `larm1000` font metrics. No manim, TeX process or browser
font measurement is needed. `text_style` accepts only `font_size_px` (default 16,
0.01–10,000); unsupported style keys fail explicitly. This literal-glyph profile
positions font glyphs explicitly and disables automatic TeX ligature substitution.
Latin/extended Cyrillic, typographic quotes, literal ASCII and supported combining accents are measured from
the same font used for drawing. Unsupported glyphs produce an explicit error;
there is no font substitution or estimated layout. Normalization can retain
Unicode outside the drawing font's coverage.

School symbols take glyphs of the other fonts of the same RusTex template
(their metrics are in the same bundled file) and are placed by the TeX
rules of the command each stands for, so a block sets them as a label sets
that TeX:

| Characters | Font, glyph | Set as |
| --- | --- | --- |
| `− · × ∘ ≤ ≥ ≈ ∞ ∈ △ ⊥ ∥` | `cmsy10` | `$-$`, `$\cdot$`, `$\times$`, `$\circ$`, `$\le$`, `$\ge$`, `$\approx$`, `$\infty$`, `$\in$`, `$\bigtriangleup$`, `$\perp$`, `$\parallel$` |
| `≠` | `cmsy10` slash over `cmr10` `=` | `$\neq$` |
| `π` | `cmmi10` | `$\pi$` with its italic correction |
| `∠` | `msam10` angle | the amssymb glyph of `$\angle$` |
| `° ′ ″` | `cmsy7` | `$^\circ$`, `$'$`, `$''$`: raised by `\fontdimen14` of `cmsy10`, plus `\scriptspace` |
| `² ³` | `larm0700` digits | `\textsuperscript{2}`, `\textsuperscript{3}` |
| `…` | three `larm1000` periods | `\textellipsis`: each period followed by `\fontdimen3` |
| `√` | `cmsy10` radical | the radical `\sqrt` puts over a digit, without its bar |

The template's own `\angle` and `\triangle` are scaled composites of fonts
the metrics do not carry; a block uses the single glyphs above. A glyph of
another font has a layout `code` from 256 (`GLYPH_FONTS` in
`animageo/native/text_block.py` names its font and slot); codes below 256 are
`larm1000` slots. Drawing uses the code as the key of the glyph atlas.

A character without a glyph raises `native.UnsupportedGlyphError`, a
`ValueError` with `code = "unsupported_glyph"`, the character `char` and
`index`, the code-point offset of its grapheme in `text_block_plain_text`;
`to_dict()` gives `{code, char, codepoint, index}`.

The greedy algorithm wraps at spaces. Boundary spaces remain on the preceding
line (blank advance may hang past its logical width); long words split at extended grapheme boundaries without inserting hyphens.
A single grapheme exceeding the width fails explicitly. Input/glyph counts bound
time and storage; no unbounded subprocess is part of layout.

The JSON artifact has `format: "animageo-text-block-layout/v1"`, `width`, `height`,
`lines` in reading order, `metricsVersion`, `fontSizePx`, `size`, and `hash`.
Each line has literal `text`, `x`, `baseline`, `width`, and `glyphs` (`code`, `x`,
`y`, optional ink bounds). All geometry is **em of the selected size**; the origin
is top-left, y points down. Glyph positions/ink are relative to the line baseline;
line x/baseline are relative to the block. Baseline spacing is 1.32 em. Alignment
moves each line inside the fixed-width rectangle, preserving the anchor.
Size and font size scale physical dimensions together without changing lines.

`metricsVersion` fingerprints the font metrics, TeX profile and layout profile;
`hash` covers the canonical artifact excluding itself. It is a content identity,
not an authorization token or a cache scope. The caller owns cache isolation.

## Structured content (v2)

Use `text-block/v2` for styled prose, editable inline math and display math.
The operation and its arguments stay the same. Store the following object
in `args.content.value`. Keep the authored run boundaries, explicit defaults,
source spelling and empty paragraphs on save and undo.

```python
from animageo import native

content = {
    "version": "text-block/v2",
    "paragraphs": [
        {"runs": [
            {"kind": "text", "text": "Дано ", "bold": True},
            {"kind": "inline_math", "latex": r"\angle ABC=90^{\circ}"},
            {"kind": "break"},
            {"kind": "text", "text": "Find the value", "italic": True, "size": 1.1},
        ]},
        {"runs": []},
        {"runs": [
            {"kind": "display_math", "latex": r"\frac12+\sqrt9", "size": 1.25},
        ]},
    ],
}
assert native.validate_text_block(content) == content
layout = native.layout_text_block(content, widthEm=16, align="left",
                                  text_style={"font_size_px": 20})
assert layout["format"] == "animageo-text-block-layout/v2"
```

| Run kind | Required payload | Optional fields |
| --- | --- | --- |
| `text` | Nonempty literal `text` | Boolean `bold`, `italic` and numeric `size` |
| `break` | None | None |
| `inline_math` | Nonempty `latex` | Numeric `size` |
| `display_math` | Nonempty `latex` | Numeric `size` |

Each run has a `kind`. The shapes are closed. Run size defaults to 1 and
ranges from 0.5 through 4 relative to the block. Bold and italic combine.
A formula has its own mathematical fonts and size. Place line breaks in
prose with `break` and represent an empty paragraph with `{"runs": []}`.
Literal text excludes CR, LF, tabs, NUL and lone surrogates. No text run
interprets markup, dollar delimiters or references.

A paragraph starts on a new line. A display formula occupies a line of its
own. An adjacent explicit break ends that line or the preceding one, without
inserting another implicit blank line. Word wrapping continues across style
changes. A formula stays intact. An overwide formula can extend beyond the
block and adds a `formula_too_wide` warning with `paragraphIndex`, `runIndex`,
`width` and `widthEm`. The export frame still clips the drawing.

The limits are 1–200 paragraphs, 20,000 runs, 100 formulas and 20,000 Unicode
code points per block. For this count and for the evaluated `text` field,
`native.text_block_plain_text` concatenates literal text, bare formula sources
and a single LF per break, with two LF between paragraphs. This is a reading
representation. Use `content` to reopen the editor. The same aggregate scene
budgets apply to both versions. V2 counts positioned glyphs and rules using
per-font outline limits.

### Formula input

`native.validate_text_formula(latex)` validates a bare MathLive expression
and returns its unchanged source. The [command list](https://github.com/ivaleo/animageo/blob/v1.36.0/animageo/native/labels/block_commands.json)
is also installed as `animageo/native/labels/block_commands.json`. It defines
symbols, spacing, delimiters, paired commands, radicals and commands taking
one or two arguments. The parser accepts ordinary arithmetic, Latin and
Russian letters, grouped arguments, indices, powers, optional root indices
and single-atom shorthand such as `\frac12+\sqrt9`. Brace Cyrillic indices,
as in `x_{я}`. Use ASCII minus in a formula. A literal text run can contain
the Unicode minus sign.

Each formula allows at most 1,000 code points and 24 nested parts. Unescaped
ASCII spaces, tabs and line endings are ignored. The shared input profile
rejects unknown commands, file access, environments, markup, URLs, dollar
delimiters, placeholders, empty groups, incomplete powers and unbalanced
delimiters. It also rejects whitespace before double groups and asymmetric
spacing of paired `\left` and `\right` commands that would trigger preprocessing
by a free-text renderer. Formula source never enters a TeX process.
Layout uses bundled Computer Modern, AMS and T2A metrics. TeX output contains
only library-selected font slots, numeric positions, transforms and rules.

`native.TextBlockError` extends `ValueError`. Its `to_dict()` includes `code`,
`message` and a JSON pointer relative to the content, with `paragraphIndex`,
`runIndex` and source `index` when available. For example, the empty
denominator in `\frac{a}{}` in the second run of the first paragraph gives
`invalid_formula` at `/paragraphs/0/runs/1/latex`, offset 9. All offsets
are zero-based Unicode code points. Validate the content and compute layout
with the intended width, alignment and style before committing an edit.
The layout check also catches unsupported glyphs.

### Editor geometry

The v2 result adds `align`, `contentHash` and `warnings` to the block
dimensions, size, font size, metrics version, lines and layout hash.
Coordinates use block em from the top left, with y increasing downward.

- Each line carries `paragraphIndex`, `text`, `x`, `baseline`, `width`,
  `ascent`, `descent`, `fragments` and `glyphs`. Tall formulas and styled
  text enlarge the line. Use the reported baseline for every line.
- A fragment identifies its `paragraphIndex`, `runIndex`, `kind` and
  half-open `[start, end)` range within the run. A break occupies one code
  point. The fragment baseline, selection `bounds` and visible `ink` are
  block-relative. Boxes are `[left, top, right, bottom]`. Whitespace has
  null ink. One source run may span several lines.
- Glyph positions and ink are relative to `(line.x, line.baseline)`. For
  each drawable glyph, translate by the line origin plus `(x, y)`, then
  apply `scaleX` and `scaleY` to the local path. A rule uses code 511 and a
  unit square. Legacy projections retain their three values per glyph.
- `native.text_block_glyph_codes()` returns the allowed integer codes
  without rendering. `native.text_block_glyph_paths(codes)` returns a map
  from decimal strings to absolute cubic path data (`M`, `C`). The fixed
  atlas requires LaTeX, the font files and dvisvgm only when drawing.
  Use the same library version for layout and paths.
- Key a layout cache by source, settings, resolved font size and metrics
  version. Its `hash` covers the resulting artifact. A projected drawing
  also depends on the scene, appearance, source frame and worker version.

## Drawing

SVG, PNG, PDF, EPS, TikZ, TeX and video frames consume the same positioned glyphs.
No exporter repeats paragraph wrapping. TikZ/TeX emit positioned nodes directly
from the layout. A structured block with a visible label halo also needs
the fixed outline atlas. Its TikZ output strokes the projected contours
behind the block with the resolved color, width and opacity. Fully clipped lines
remain in the layout and comments. Vector and video renderers build a fixed
RusTex glyph atlas (the block font and the symbol glyphs) once per process. During anchor motion, each scene reuses the
line contours and changes their world transform. PNG previews draw those paths
onto the image surface directly. Native static/frame reports expose
`elements[id].textBlock = {layout, emToWorld, origin}`; multiply em coordinates by
`emToWorld` and translate by `origin`, the effective world anchor including appearance offsets
(reverse y for world coordinates).
The projection follows the renderer's text-style/source-frame scaling. A failed
block render raises an error rather than exporting an omitted block.

The bridge retains content and parameters during incremental rebuilds. A block
appears or disappears as a unit at its scheduled `at` offset in a timeline.
The transition uses a zero-duration `none` effect in both generated steps and
explicit timelines. `text.free`, captions and labels keep their existing
effects, template, LF and dollar-delimiter semantics.
