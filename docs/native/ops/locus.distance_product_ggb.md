# `locus.distance_product_ggb` — a distance-product curve

Registry 1.17 · group `locus` · beta · see [kernel.md](../kernel.md).

| | |
|---|---|
| inputs | `a, b, c, d: point`, in cyclic order |
| output | `locus: locus` |
| undefined | `degenerate_locus`, `upstream` |

This import operation keeps a curve linked to four points on a circle.
For a point P on the curve, the two products of distances are equal.

    |P−A| · |P−C| = |P−B| · |P−D|

The curve has an oval and an unbounded branch for the configurations
accepted here. It can become singular during editing.

## Conditions on the anchors

Let S be the greatest of the six pairwise distances. Reject a pair at
distance at most `max(tol.decide_length, 1e−10 S)`. Translate A to the
origin and divide all coordinates by S. Write b, c, d for the resulting
complex coordinates. Require all four successive turns of the polygon to
have the same sign and each cross product to exceed `1e−10` in magnitude.

    r = b (d−c) / ((b−c) d)

Require Re(r) < 0 and |Im(r)| ≤ 10⁻⁸ max(1, |Re(r)|). The diagonal
lengths |c| and |b−d| must differ by more than 10⁻⁸. Failure gives
`degenerate_locus`. When the anchors return to an admissible configuration,
the curve and any dependent points are evaluated again.

## Display path

The value stores the original four coordinate pairs in `product` and
sets `range` to `[0, 4π]` and `closed` to `false`. The `points` array
samples each [branch](point.on_ggb_product.md) at 1025 evenly spaced phases
from 0 to 2π, starting with the unbounded branch. Only points inside
`viewDefaults.bounds` (or the default bounds) are retained. A change
between inside and outside adds the last inside sample after 32 bisections.
Nulls break the path outside the window and between branches. Consecutive
duplicates are removed. Only a null splits a branch. The ordinary locus
gap threshold would cut valid long chords near the pole.

Clipping keeps the unbounded branch from expanding the drawing window.
A fully clipped curve has `points: [null]` and keeps its four anchors.
An ordinary [point on a path](point.on_path.md) uses this stored
polyline. The imported point uses its own phase on the exact curve.

Automatic fitting measures the stored polyline. Once the canvas is
known, the renderer samples both branches again within the final
frame. The same rule applies to each video frame when the camera
moves. A wider canvas can therefore reveal a section beyond the
saved window without changing either point or the document.
