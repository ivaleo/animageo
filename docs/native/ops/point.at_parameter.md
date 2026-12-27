# `point.at_parameter` — a normalized point on a segment, arc or circle

Registry 1.17 · group `point` · beta

| | |
|---|---|
| inputs | `path: path`, `parameter: number` (a reference or a literal) |
| outputs | `point: point` |
| undefined | `unsupported_signature`, `upstream` |
| checks | `on_path` |

GeoGebra `Point(path, t)` follows the number and the path. It has no free
input. Clamp the current value of `t` to the unit interval and call the
result `u`.

- On a segment from A to B the point is A + u(B − A).
- On an arc use the directed sweep from its stored start to its stored end,
  at angle `a0 + u * (a1 - a0)`.
- On a circle use angle `2πu − π`. The endpoints coincide on the left.
  Increasing the parameter moves through the bottom, right and top in order.

The path must be a segment, an arc or a circle. Other paths give
`unsupported_signature`. Loci have their own
[`point.on_locus`](point.on_locus.md) operation. The one-argument
`Point(path)` remains draggable and follows the coordinates in
[`point.on_path`](point.on_path.md).
