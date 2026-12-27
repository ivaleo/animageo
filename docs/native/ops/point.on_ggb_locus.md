# `point.on_ggb_locus` — point on an imported circular trace

Registry 1.17 · group `point` · beta · see [kernel.md](../kernel.md).

| | |
|---|---|
| input | `path: locus` |
| parameters | `turns` (1 or 2), `scaleX`, `scaleY` (positive pixels per unit) |
| free input | `pathParameter` |
| output | `point: point` |
| path frame | `ggb-locus/v1` |
| undefined | `invalid_parameter`, `degenerate_locus`, `upstream` |
| check | `on_path`, distance to the chords of the sampled run |

The importer reserves this frame for a trace proved to go around a
circle once or twice. Each evaluation checks the current trace. It
requires a closed [locus.of_point](locus.of_point.md) over `[0, 2π]`
with all 256 samples present. For `m = turns`, let `C` be the midpoint
of samples 0 and `128/m` and `V = sample[0] − C`.

    P(t) = C + rotate(V, m t)

Every sample must agree with this formula within `tol.decide` in length.
A collapsed trace gives `degenerate_locus`. A different profile, missing
samples or a sampling budget violation gives `invalid_parameter`.

## Sampling in the saved view

Start at `t = −π + 10⁻⁸`, record `P(t)`, and set `h = 10⁻⁸`. If the
next step would exceed π, halve it until it fits. Stop at the end when
the remaining step is smaller than `10⁻⁸`. Halve the step also when
either coordinate of the chord is longer than five pixels in the saved
view. A chord that needs a step below the minimum is outside the budget.
After recording a point, double the accepted step up to `2π/128`.
At most 4096 vertices may be stored. Zooming the current view has no
effect on this construction.

Only the continuous run participates. Isolated copies of the original
trace point at either end do not make chords. The input is a fractional
zero-based **vertex index** on this run. For example, `31.5` lies halfway
between vertices 31 and 32. Projection and drag use the closest chord,
preferring the earlier index within the decision tolerance. Rebuilding
the curve keeps the index. Evaluation clamps it to the current range
and retains the input for a later return to a longer path.
