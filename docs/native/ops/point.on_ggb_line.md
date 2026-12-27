# `point.on_ggb_line` — affine point on a derived GeoGebra line

Registry 1.17 · group `point` · beta · see [kernel.md](../kernel.md).

| | |
|---|---|
| input | `path: line` |
| free input | `pathParameter` |
| output | `point: point` |
| path frame | `ggb-line/v1` |
| undefined | `invalid_parameter`, `upstream` |
| check | `on_path` |

A one-argument GeoGebra `Point(line)` can preserve a *fraction* of a
changing direction. This operation stores that fraction as an unbounded
signed number `t`. Evaluation, drag and keyframe sampling share the frame
`P = o + t v`. To project coordinates onto this point, pass its element ID
to `native.project_input`. The result is `dot(P - o, v) / dot(v, v)`.
Projecting onto the **line ID** itself still uses the regular
[point.on_path](point.on_path.md) frame.

| Line origin | Anchor o | Length L |
|---|---|---|
| Perpendicular bisector | midpoint of its endpoints | distance between the endpoints |
| Parallel or perpendicular | defining point | inherited from the base |
| Common tangent | projection of the first centre onto the line | first radius |

Use `v = L dir` with the line's current oriented unit vector. Parallel and
perpendicular steps inherit the base length recursively. A segment carries
its length, including a polygon side. A line or ray through two points
uses the distance between them. A bisector or common tangent contributes
the length from the table.

For a parallel or perpendicular through the intersection of two lines
`AB` and `CD`, multiply the inherited vector by `det(B − A, D − C)`.
This is the homogeneous coordinate of the intersection before division.
It can change sign. Apply the factor at each such step, including a line
that serves as the base for a later perpendicular.

If the line disappears, its point is undefined and the stored fraction
survives. An incompatible producer in a hand-built document gives
`invalid_parameter`. The importer keeps the ordinary path with a
`line_parameter_fallback` warning when the scale of a parallel or
perpendicular cannot be established.
