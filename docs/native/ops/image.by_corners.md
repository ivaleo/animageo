# `image.by_corners` — an embedded PNG on two moving anchors

Registry 1.17 · group `image` · beta · see [kernel.md](../kernel.md).

| | |
|---|---|
| inputs | `a: point`, `b: point` |
| parameters | `widthPx`, `heightPx` as positive whole numbers |
| output | `image: image` |
| undefined | `invalid_parameter`, `zero_length`, `upstream` |

The geometry is `{a: [x, y], b: [x, y], widthPx, heightPx}`. The
lower-left corner is A and the lower-right corner is B. For
`(dx, dy) = B − A`, add `(−dy, dx) × heightPx / widthPx` to both to
obtain the upper corners. Each frame uses the original aspect ratio.
A missing anchor makes the image undefined. A lower edge at or below
the length decision tolerance gives `zero_length`.

## Embedded asset

The document requires `appearance[id].png` on each image. It contains
only canonical base64 of a complete non-interlaced RGBA8 PNG with
`IHDR`, a single `IDAT` and `IEND`. The decoder checks the signature,
chunk lengths and checksums, pixel dimensions, compressed stream, row
count and filter bytes. Dimensions must match the operation parameters.

Each side is at most 4096 pixels. One image may have at most 4,194,304
pixels. All images together may have at most 8,388,608 pixels and
786,432 bytes of PNG data before base64 encoding. Each use counts
toward these totals. Invalid or missing data is a document schema error.
The reference value and the geometry checks contain no image data.

## Rendering

SVG embeds the pixels in the file. PNG, PDF, EPS and video use the same
four corners. EPS flattens transparency onto the sheet. The layer is
`z_index` (zero by default), above the grid and axes and below the
standard fills, strokes and points. The display part is `body`. Visibility
and the positions of both anchors can change on a timeline. A PNG frame
or video frame with an image is limited to 8192 pixels per side and
16,777,216 pixels in total. The same limits apply to the full-page EPS
transparency fallback. Cairo rounds each page dimension up to whole
PostScript points, then up to whole pixels at 300 dpi. A 480 × 398
canvas at the default 96 dpi needs a 1500 × 1246 fallback raster.

These documents require a format that can carry the pixels. TikZ and
standalone TeX exports raise `ValueError` before writing the file. The
renderer never reads a companion image or fetches a URL.
