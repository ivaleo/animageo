# `circle.three_points_ggb` — imported circle with a singleton limit

Registry 1.17 · group `circle` · beta · see [kernel.md](../kernel.md).

| | |
|---|---|
| inputs | `a: point`, `b: point`, `c: point` |
| outputs | `circle: circle`, `center: point` |
| undefined | `collinear_points`, `upstream` |
| checks | `through_all` |

A GeoGebra construction may store three distinct points at exactly the
same position on a [sampled circular locus](point.on_ggb_locus.md) and
use that position as a circle of radius zero. When all three x coordinates
and all three y coordinates are equal, return the common point as
`center` and a circle with that centre and radius zero. Equality is exact.

In every other case use [circle.three_points](circle.three_points.md),
including its collinearity tolerance and checks. In particular, separating
one point while two remain coincident makes both outputs undefined.
Separating all three into a triangle yields its circumcircle.

## Using the singleton

- The usual angle parameter still defines a point. Every angle gives the
  centre. The closest point is also the centre. Projection retains the
  angle of the requested position, or zero at the centre.
- Area, perimeter and radius are zero. A similarity maps the centre and
  preserves the zero radius. Conversion to a conic gives `degenerate_conic`.
- A line or circle meeting the point gives a double contact in the usual
  slots. For a regular conic, compare its focal residual at the centre
  with the length tolerance. For a graph, require the centre's x coordinate
  in the search interval and compare the vertical residual with that
  tolerance. A contact occupies the first two available slots.
- A tangent at the centre lacks a direction. Both `line.tangent_at` and
  `line.tangents_from_point` give `nonpositive_radius` there. From a point
  outside, both tangent lines go through the centre.
