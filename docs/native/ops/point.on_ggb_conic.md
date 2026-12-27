# `point.on_ggb_conic` — point on an imported ellipse or hyperbola

Registry 1.17 · group `point` · beta · see [kernel.md](../kernel.md).

| | |
|---|---|
| input | `path: conic` |
| parameters | `axisX: number`, `axisY: number` |
| free input | `pathParameter` with `pathKind` and, for a hyperbola, `branch` |
| output | `point: point` |
| path frame | `ggb-conic/v1` |
| undefined | `invalid_parameter`, `path_kind_changed`, `upstream` |
| check | `on_path` |

The importer saves the initial axis of the conic as the vector
`a = (axisX, axisY)`. An ellipse or hyperbola has two equivalent axis
directions. When the current unit axis `u` has a negative dot product
with `a`, this point uses `−u`. At zero dot product it uses `u`. The
normal turns with the chosen axis. A zero reference vector gives
`invalid_parameter`.

Evaluation, dragging and projection use the [ordinary conic
formulas](point.on_path.md) in this frame. For example, swapping the two
foci reverses the curve's axis. A point at parameter zero stays at the
same vertex. A hyperbola keeps the branch recorded in its input. To
project to the nearer branch, call `native.project_input` with the point
ID. Passing the curve ID uses its own axis, as do ordinary points on it.

Each evaluation uses the saved axis independently of earlier frames.
A five-point conic can change kind. During that interval the point is
undefined with `path_kind_changed`. The saved input applies again when
the original kind returns. A stateful applet can choose a different
direction after a long turn or a change of kind. Review the
`conic_branch_ambiguous` warning when importing such a curve.
