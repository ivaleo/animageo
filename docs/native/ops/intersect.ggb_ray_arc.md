# `intersect.ggb_ray_arc` — numbered intersections on a ray and an arc

Registry 1.17 · group `intersect` · beta · branch policy `valid_ray_order`

| | |
|---|---|
| inputs | `line: ray`, `circle: arc` |
| outputs | `first: point`, `second: point` |
| undefined | `branch_absent`, `no_intersection`, `outside_part`, `upstream` |
| checks | `on_both` |

This import operation counts distinct solutions that lie on both paths.
It uses the carrier equation, decision tolerances, ray and angular filters
of [`intersect.line_circle`](intersect.line_circle.md).

When both roots are admissible, the point closer to the ray origin is
first. If only the second carrier root lies on both paths, it becomes
`first`. The rejected root and its `outside_part` detail move to `second`.
An admissible tangency fills `first` with `multiplicity: 2` and leaves
`second` undefined with `branch_absent`. When neither root is admissible,
the two reasons remain in carrier order.

The importer matches the saved coordinates to these slots. An indexed
point can therefore own the second slot even if its source index was 1.
The slot remains part of the document through dragging and seeking.
GeoGebra can also use the order established by earlier moves. The XML
does not record that history.
