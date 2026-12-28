# `function.dilate_ggb` — dilation of a graph

Registry 1.17 · group `function` · beta · see [kernel.md](../kernel.md).

| | |
|---|---|
| inputs | `base: function`, `factor: number`, `center: point` |
| output | `function: function` |
| undefined | `invalid_parameter`, `empty_range`, `non_finite`, `upstream` |

For the graph of `f`, factor `k` and centre `(a, b)`, the image is

`g(x) = b + k × (f(a + (x − a) / k) − b)`.

Each finite domain endpoint `t` becomes `a + k × (t − a)`.
An unbounded end stays unbounded. A negative factor exchanges the ends.
All three operands are live. Zero (including negative zero) makes the
result undefined with `invalid_parameter`. A non-finite transformed
endpoint gives `non_finite`. A finite interval whose length is at most
the length decision tolerance gives `empty_range`.

The resulting [function value](function.expr.md) keeps the ordered
numeric references of `f`. Every occurrence of `x` in its tree, including
in conditions, receives the inverse argument above. The kernel checks
the expanded tree against the [expression limits](../expr.md) before
copying it. The reference count is also bounded by 256. An excess gives
`invalid_parameter`. The operation is reserved for GeoGebra imports.
