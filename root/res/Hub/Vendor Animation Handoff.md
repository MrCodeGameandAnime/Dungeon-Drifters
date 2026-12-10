# Floor I Hub vendor animation handoff

The four scenes use the approved 1920 × 1080 masters. Each scene has a clean plate, registered action layers, RGBA sprite sheets, a 392 × 392 dialogue portrait cropped from the master, and a looping 768 × 432 GIF for review.

## Asset inventory and timing

| Vendor | Primary action | Animated effects | Loop | Files |
| --- | --- | --- | --- | --- |
| Merchant | Coin toss and catch | Chest movement and one blink per loop | 24 × 120 ms, 2.88 s | [Placement and timing](merchant/Animations/Animation.json) · [Preview](merchant/Animations/Loop%20Preview.gif) · [Portrait](merchant/Animations/Dialogue%20Portrait.png) |
| Blacksmith | Hammer lift, strike, and recovery | Impact sparks, forge light, and embers | 24 × 80 ms, 1.92 s | [Placement and timing](blacksmith/Animations/Animation.json) · [Preview](blacksmith/Animations/Loop%20Preview.gif) · [Portrait](blacksmith/Animations/Dialogue%20Portrait.png) |
| Enchanter | Two writing strokes, a quill lift, and reset | Parchment light and blue motes | 24 × 110 ms, 2.64 s | [Placement and timing](enchanter/Animations/Animation.json) · [Preview](enchanter/Animations/Loop%20Preview.gif) · [Portrait](enchanter/Animations/Dialogue%20Portrait.png) |
| Alchemist | Continuous cauldron stir | Liquid bubbles, rising vapor, and fire flicker | 24 × 100 ms, 2.40 s | [Placement and timing](alchemist/Animations/Animation.json) · [Preview](alchemist/Animations/Loop%20Preview.gif) · [Portrait](alchemist/Animations/Dialogue%20Portrait.png) |

The [source layer inventory](Vendor%20Animation%20Layers.md) describes the plate and restoration files. Each animation manifest lists the sheets, draw order, origins, and frame geometry for that vendor.

## Compositing

1. Read all paths relative to the vendor’s `Animations/Animation.json`. Draw `base` at `(0, 0)` on the `1920 × 1080` canvas. Use `static_master` for a static scene.
2. Derive the scene frame as `floor(elapsed_ms / loop.frame_ms) % loop.frames`. Local sheets use that index. Shared effects look it up in `frame_indices`. Read each grid left to right, top to bottom, starting at zero.
3. Draw tracks in manifest order using source-over compositing. Crop to `cell` before scaling to `drawn_size` when supplied. Place the result at `origin`, in master-canvas pixels. Effective alpha is the source alpha multiplied by `opacity` and optional `alpha_gain` (default 1), clamped to the normal alpha range. Optional `tint` replaces the source RGB while preserving its alpha before those multipliers.
4. Apply display scaling and cropping to the composed scene so the plates and effects stay registered. Use the GIFs as review references.

The Blacksmith’s hammer makes contact on frame 14, at 1,120 ms into the loop. The two fire beds are already present in the base art. Forge light, fire flicker, and embers animate over the existing heat. Shared sheets supply embers, flame, and vapor directly.

## Artwork qualification

- [x] Each clean plate and restoration layer reconstructs the corresponding approved master pixel for pixel.
- [x] The four portraits match their approved master crops. Key poses preserve the approved faces, clothing, and scenery.
- [x] Sprite sheet dimensions, frame count, alpha, padding, and canvas bounds were checked. Registered art stays inside its assigned cells.
- [x] All GIFs verified at the documented loop duration. The wrap transition stays within the internal frame-difference range for each loop.
- [x] Pixels outside the animated bounds stayed identical across the decoded previews. The coin visibility interval and spark onset match their action frames.
- [ ] In-client display and responsive cropping await graphical integration.

