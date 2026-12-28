# `point.on_ggb_product` — a point on a distance-product curve

Registry 1.17 · group `point` · module `locus` · beta · see [kernel.md](../kernel.md).

| | |
|---|---|
| input | `path: locus` from [locus.distance_product_ggb](locus.distance_product_ggb.md) |
| parameter | `component` (0 for the unbounded branch, 1 for the oval) |
| free input | `pathParameter` in radians, wrapped to [0, 2π) |
| output | `point: point` |
| path frame | `ggb-product/v1` |
| undefined | `invalid_parameter`, `out_of_domain`, `non_finite`, `upstream` |
| check | `on_path`, scaled residual of the two distance products |

The saved position determines the branch and initial phase. GeoGebra
can move a point along an internal polyline that changes when the window
changes. The imported point keeps the same phase as its anchors move.
Review this motion before transferring an animation. A different locus
producer or any other component number gives `invalid_parameter`.

## Evaluation

Use the normalized complex coordinates and scale S of the parent curve.
With t the phase, the point z satisfies the following equation.

    z (z−c) / ((z−b)(z−d)) = w = cos t + i sin t
    U = 1−w, V = c−w (b+d), H = −w b d
    U z² − V z + H = 0

At a phase within 10⁻¹² radians of zero modulo 2π, use w = 1.
The unbounded point is at infinity (`out_of_domain`) and the oval gives H/V.
Otherwise set Q₀ = −c and Q = Q₀ when AC is longer than BD.
When BD is longer, set Q₀ = b−d and Q = w Q₀. Choose σ = +1
if Re((c−b−d)/Q₀) ≥ 0 and −1 otherwise.

    R = σ Q sqrt((V² − 4 U H) / Q²)

Take the principal square root and negate R for the oval. Use
z = (V+R)/(2U) when |V+R| ≥ |V−R| and z = 2H/(V−R) otherwise.
The final point is A + S z. The check uses the absolute difference
of the two products in normalized coordinates, divided by the largest of
1 and the four normalized distances, and multiplied by S.

## Keyframes

On the oval, [timeline](../timeline.md) directions use a period of 2π.
For example, the short arc from 6.2 to 0.1 crosses zero. On the open
branch, interpolate the phase values directly. This keeps the move
between those same endpoints on the finite part of the curve.

## Projection and dragging

The argument of the ratio above gives the inverse phase of a point
on the curve. Import compares the two solutions at this phase with the
saved point and chooses the closer one, preferring 0 on a tie.
Dragging keeps the component. If the inverse phase reproduces the target
within the length tolerance, use it. Otherwise compare this candidate
when available with 128 evenly spaced phases and refine local minima
of distance by 100 golden-section steps between adjacent phases.
Prefer the smaller wrapped phase on a tie. Neither clipping nor the
display sampling step affects the calculation.
