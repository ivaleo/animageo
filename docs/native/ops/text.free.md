# `text.free` — text at a point

Registry 1.4 · group `text` · see [kernel.md](../kernel.md).

| | |
|---|---|
| inputs | `text: template`, `anchor: point`, `refs: insertable[]` (min 0) |
| params | `decimals` (default 2) |
| outputs | `text: text` |
| undefined | `invalid_parameter`, `upstream` |
| checks | none |

A text attached to a point (a free-standing text is attached to a hidden
free point), with inserts that follow the construction. The argument
`{"kind": "template", "value": string}` (at most 1000 characters, a
structure rule) is the template: `{k}` inserts item `k` (from 0) of the list
input `refs` — a `number` or a `point` (family `insertable`); `{{` and `}}`
stand for the braces themselves. An insert is a decimal index only (`{0}`,
`{12}`, no sign, no leading zero, no spaces); anything else after `{`, a
lone `}` or an insert outside `refs` is the issue `formula` of `validate`
(path `…/args/text/value`) and the state `error/formula`. Nothing in a
template is evaluated; the filled string preserves its characters —
interpreting inline math and escaping for LaTeX or HTML is the renderer's
job (see Display below).

The value is `{anchor: [x, y], text, parts}`: `anchor` — the point,
`text` — the filled template, `parts` — the pieces in order, `{text}` for a
literal (adjacent literals joined, empty ones left out) and `{ref: k, text}`
for an insert. An insert prints (the rule of GeoGebra values and of the
classic `format_number`):

- a number: the exact binary value rounded to `decimals` places **half to
  even** (`0.125 → 0.12`, `0.375 → 0.38`, `−2.5 → −2` with `decimals = 0`),
  then trailing zeros and a bare point dropped, `−0 → 0`; `abs(v) ≥ 1e15`
  prints its shortest round-trip digits instead (`1e+16`, commands.md §6);
- a number with `unit: "angle"`: `(v · 180) / π` by the same rule, then `°`;
- a point: `(x, y)`, each coordinate by the number rule.

`Number.prototype.toFixed` of JavaScript is not this rule: on an exact tie
it takes the larger magnitude (`(0.125).toFixed(2)` is `0.13`,
`(-2.5).toFixed(0)` is `-3`). A TypeScript kernel rounds the exact value
itself, for example in `BigInt`: `v = m · 2^e` with integers `m`, `e`, then
`m · 10^decimals · 2^e` rounded half to even.

## Display

Native SVG/PNG and TikZ/TeX rendering recognises paired, non-empty single
`$…$` spans in the filled string as inline LaTeX math.
Within these spans, a degree sign (`°`) renders as a superscript circle,
including when a live angle supplies the value. The evaluated string
and its reference parts retain the Unicode degree sign.

Text outside those spans is escaped as literal prose, including Cyrillic,
braces, backslashes and LaTeX-special characters (`%`, `&`, `_`, etc.).
Bare TeX commands and `\(…\)` do not enable math. An unmatched dollar,
a blank pair (`$ $`) or a run of two or more dollars (`$$`) stays literal;
a `$$` run also cancels a pending unmatched opener. Adjacent formulas
need a separator, for example `$x$ $y$`. A dollar preceded by an odd number
of backslashes is literal; outside math the backslashes themselves remain
literal too. Use `$…$` only for intentional formulas, not paired currency
symbols.

The following scopes apply **after** template/ref resolution. `plain(s)`
keeps every character of `s` visible, including backslashes and dollars;
`math(s)` typesets `s` as LaTeX and consumes its surrounding dollars.
Backslashes in the table are literal characters, not JSON escapes.

| Filled text | Ordered segments | Expected appearance |
|---|---|---|
| `\$x\$` | `plain(\$x\$)` | Both backslashes and dollars visible; prose x |
| `$x$$y$` | `plain($x$$y$)` | Four dollars visible; prose x and y |
| `$$x$$` | `plain($$x$$)` | Four dollars visible; prose x |
| `$x$ и $` | `math(x)`, `plain( и $)` | Math x, prose, final visible dollar |
| `$x$ $y$` | `math(x)`, `plain( )`, `math(y)` | Two formulas separated by a space |
| `$ $` / `$$` | One plain segment | Both dollars visible |
| `$x` / `x$` | One plain segment | Unmatched dollar visible |
| `$x$$ $y$` | `plain($x$$ )`, `math(y)` | Cancelled opener stays visible; only y is math |
| `\\$x$` | `plain(\\)`, `math(x)` | Two backslashes visible before math x |
| `\\\$x$` | One plain segment | Three backslashes and both dollars visible |
| `$\text{price \$5}$` | `math(\text{price \$5})` | Text “price $5” inside math |

The complete finite example set, including LF/CRLF and Cyrillic indices,
is [text_free_delimiters.json](https://github.com/ivaleo/animageo/blob/efee586d84564314cc11ff7911a0218ac865ec00/tests/native/fixtures/text_free_delimiters.json).
It records raw filled strings, plain/math segments, expected display LaTeX
and appearance; library tests exercise the template, JSON, kernel and
native-to-classic display boundary for every case.

**Client compatibility:** the current web canvas uses a simpler dollar
split and differs on escaped, repeated and unmatched delimiters. These
examples define the native contract; full canvas parity requires a separate
client change to both MathJax and the simple label/fallback paths. Until
then, those edge cases can display differently in the canvas and exports.

For example, the template
`Площадь 50%: $\frac{{x^{{2}}}}{{y_{{1}}}}$` displays the prose `Площадь 50%:`
followed by a fraction with a superscript and a subscript. Template braces
are still doubled; a dynamic numerator can be written as
`$\frac{{{0}^{{2}}}}{{y}}$` with the number in `refs[0]`. The JSON document,
kernel `text`/`parts` and template/ref semantics do not change.

The SVG/PNG renderer falls back to the original string escaped as plain
text if LaTeX compilation fails. TeX exports retain the formula and require
valid LaTeX. Classic Python `Text` and imported GeoGebra text keep their
existing plain, raw-LaTeX and implicit-math modes.

## Value

    if decimals is not a whole number in [0, 10]:   → "invalid_parameter"
    parts = []
    for piece of the template:
        literal s:  parts += {text: s}
        insert k:   parts += {ref: k, text: insert(refs[k], decimals)}
    text = {anchor: [anchor.x, anchor.y], text: join(part.text), parts}

## Degeneracy decisions

None.

## Checks

None.
