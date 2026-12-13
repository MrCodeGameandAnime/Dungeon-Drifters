# Hub campfire animation placement

The close-up uses a 1920 × 1080 canvas with the origin at top left. Draw the [camp plate](../../hub_campfire.png) at (0, 0). For a still or reduced-motion view, draw the [registered still flame](../../hub_campfire_flames.png) at (0, 0) using source-over compositing. The [static reconstruction](Still%20Reconstruction.png) shows that result.

For animation, draw the tracks in the order below and omit the still flame overlay. Each sheet is a 4 × 4 grid in row-major order with zero-based indices. Crop the source cell, scale it to the drawn size, then composite at the listed origin. Compute the current cell for each track as `(start_frame + floor(elapsed_ms / frame_ms)) % 16`. The manifest also includes preview lookup arrays sampled at 80 ms.

| Draw order | Track | Cell | Local anchor | Canvas anchor | Canvas origin | Drawn size | Opacity | Timing | Start index |
| --- | --- | --- | --- | --- | --- | --- | ---: | --- | ---: |
| 1 | [Hearth Light](Hearth%20Light.png) | 684 × 352 | (342, 176) | (960, 779) | (618, 603) | 684 × 352 | 1.00 | 16 × 80 ms, 1.28 s | 5 |
| 2 | [Hub Flame](Hub%20Flame.png) | 448 × 410 | (224, 350) | (960, 720) | (736, 370) | 448 × 410 | 1.00 | 16 × 80 ms, 1.28 s | 0 |
| 3 | [Campfire Embers](../../../../environments/_shared/Animations/Embers/Campfire%20Embers.png) | 62 × 105 | (30, 96) | (960, 710) | (858, 357) | 210 × 386 | 0.67 | 16 × 160 ms, 2.56 s | 3 |

Local anchors use source-cell pixels. The listed origins account for scale and rounding. Light variation has low alpha baked into each frame. It leaves the plate’s painted reflections in place. Enlarging the shared flame softened its edges and made its root look detached, so the local flame loop uses the registered still as its art source. The roots are pinned from canvas Y 704 downward. Flames and embers keep the proposed durations. Optional smoke is omitted from this review.

Draw the characters after the effects. Place rear seats at (576, 500) and (1344, 500), then front seats at (280, 700) and (1640, 700). These anchors identify seat contact, with sprite offsets and contact shadows supplied by the sprite animator. Scale the full canvas together.

## Review and qualification

- [Full empty-scene loop](Environment%20Preview.gif) and [hearth detail](Hearth%20Detail.gif) run for 5.12 seconds at 80 ms per sample with 64 encoded frames each.
- Checked alpha padding, the planted flame base, and the wrap against other frame transitions. Lossless composites match the source plate pixel for pixel outside the declared effect rectangles. The two source PNGs and the shared effects used for this pass retain their original bytes.
- The [seated sprite delivery](../Seated%20Drifters/Seated%20Placement.md) includes the 1080p four-seat still, per-slot placement data, a 720p populated loop, and the partial-party still. Check the four-seat and partial-party layouts at 1080p and 720p, including face clearance, ember occlusion, and a single visible flame.

[Animation manifest](Animation.json)
