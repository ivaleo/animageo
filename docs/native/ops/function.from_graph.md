# `function.from_graph` — a formula using another graph at the same argument

Registry 1.17 · group `function` · beta · see [kernel.md](../kernel.md) and [expr.md](../expr.md).

| | |
|---|---|
| inputs | `base: function`, `expr: expr` with variables `x` and `y`, `refs: number[]` |
| parameters | optional `min` and `max` for the result domain |
| output | `function: function` |
| undefined | `empty_range`, `invalid_parameter`, `upstream` |

The expression computes `F(x, G(x))` where `G` is the graph in `base`.
The GeoGebra importer uses this operation for a call such as
`f(t) = g(t) + a*t`. Here the outer expression is `y + ref(0)*x` and
its only numeric reference is `a`. Editing the definition of `g` updates
`f`. Deleting `g` also deletes its dependent graph.

The output uses the [function.expr](function.expr.md) value format. The
reference list starts with the base's references, followed by the outer
ones in their own order. Each outer reference index increases by the
length of the base list. A number used by both formulas has a position in
each list. Every occurrence of `y` uses the same expression of the base.

A finite endpoint of the base domain adds a guard to each call. With two
endpoints the call is equivalent to `If(x >= lo && x <= hi, G(x))`.
A missing endpoint omits its comparison. This preserves lazy branches.
For example, with `G` defined on `[0, 1]`, the expression
`If(x < 0, 0, G(x))` still returns zero at `x = −1`. The outer `min`
and `max` apply to the whole result and use the range check of
`function.expr`.

The evaluator shares the guarded subtree while checking the expanded
formula. It counts each use against the 256-node budget, with at most 32
levels, 256 combined references and the usual literal-power limit. A
violation gives `invalid_parameter` before evaluation or serialization
of the expanded expression.
