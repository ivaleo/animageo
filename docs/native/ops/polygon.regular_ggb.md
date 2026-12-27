# `polygon.regular_ggb` — regular polygon with a collapsing side

Registry 1.17 · group `polygon` · beta · see [kernel.md](../kernel.md).

| | |
|---|---|
| inputs | `a: point`, `b: point` |
| params | `n` (integer from 3 to 100) |
| outputs | `polygon: polygon`, `side.1…side.N: segment`, `vertex.1…vertex.N: point` |
| policy | `vertex_index` |
| orientation | `ccw` |
| undefined | `invalid_parameter`, `upstream` |
| checks | `regular` |

Imported GeoGebra `Polygon(A, B, n)` constructions use this operation.
Slot order, the vertex count check and the regularity check follow
[polygon.regular](polygon.regular.md).

## Value

For a valid count, measure the length of **AB**. If it is greater than
`tol.decide_length`, use the same counterclockwise construction as
`polygon.regular`. Otherwise return `n` copies of **A**, with zero area
and all `n` sides of length zero. Dependent vertices and side measurements
therefore remain available during a collapse. The next evaluation uses the
current endpoints again.

The original `polygon.regular` keeps its `coincident_points` result.
