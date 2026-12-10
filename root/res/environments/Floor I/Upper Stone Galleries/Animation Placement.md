# Upper Stone Galleries animation placement

Keep the accepted [master](Environment%20MASTER.png) stationary. The [Entrance Dust Motes](../../_shared/Animations/Dust/Entrance%20Dust%20Motes.png) layer lives in the rear-left light between the entrance and the nearest masonry. Its 345 × 202 frame uses the upper-left anchor (0, 0) at (172, 374) on the 1920 × 1080 canvas. Loop 16 frames at 500 ms each for an 8.00 s cycle. The reviewed visible envelope is x 182–505 and y 384–560.

Use one instance at 1.00 scale and the authored alpha. For a layered scene, put the dust after the permanent background and before the actors and corner stone. The full master used in the preview already contains the corner stone at a disjoint position. Start at frame 1 for this review and offset reused placements on other floors. The associated rest-light kit stays off in the foundation preview.

[Detail loop](Animations/Detail%20Preview.gif) · [Full environment loop](Animations/Environment%20Preview.gif) · [Populated squad and Third Gate sample](Animations/Populated%20Preview.gif)

The populated clip holds the approved source sprites plus an existing Third Gate sample so the environment’s independent movement can be judged.


## Animated recovery fire

The clean Background and the stationary [Fire Support](Animations/Fire%20Support.png) replace the combined static Rest Light Kit in this playback variant. Draw the fire support at top left (1134, 716), size 333 × 149, then draw smoke, flame and embers in that order below actors. The support preserves the fixed stone and local light. The original static Rest Light Kit remains in its accepted package.

| Effect | Top left on 1920 × 1080 | Drawn size | Opacity multiplier | Start frame | Frame time | Treatment |
| --- | --- | --- | ---: | ---: | ---: | --- |
| Campfire Smoke | (1280, 621) | 75 × 148 | 0.84 | 6 | 320 ms | — |
| Campfire Flame | (1253, 687) | 94 × 102 | 0.88 | 1 | 80 ms | — |
| Campfire Embers | (1280, 693) | 43 × 72 | 0.82 | 4 | 160 ms | — |

The fire trio uses the original local pivots and a common scale of 0.69. The separate oscillators keep their own cadence. Their screen anchors are smoke (1301, 760) · flame (1300, 779) · embers (1301, 759).

[Environment loop](Animations/Environment%20Preview.gif) · [Populated review](Animations/Populated%20Preview.gif) · [Recovery loop](Animations/Recovery%20Preview.gif) · [Detail loop](Animations/Detail%20Preview.gif)
