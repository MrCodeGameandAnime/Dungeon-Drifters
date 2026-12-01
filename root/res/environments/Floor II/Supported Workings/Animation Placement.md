# Supported Workings animation placement

Local motes over the permanent plate. Timbers stay stationary and the existing rest kit remains off on this combat preview.

Accepted static artwork remains the reference. Draw this stack at the original 1920 × 1080 registration.

[Background.png](Background.png) → animated effects in listed order → combatants and held combat effects → [Timber Foreground.png](Timber%20Foreground.png)

| Effect | Top left on 1920 × 1080 | Drawn size | Opacity multiplier | Start frame | Frame time | Treatment |
| --- | --- | --- | ---: | ---: | ---: | --- |
| Entrance Dust Motes | (146, 318) | 307 × 180 | 0.72 | 8 | 500 ms | warm |

Use one instance of the registered effect. Preserve the source frame ordering and the specified start phase. Opacity multiplies the sheet alpha.

## Animated recovery fire

The clean Background and the stationary [Fire Support](Animations/Fire%20Support.png) replace the combined static Rest Light Kit in this playback variant. Draw the fire support at top left (1190, 713), size 307 × 149, then draw smoke, flame and embers in that order below actors. The support preserves the fixed stone and local light. The original static Rest Light Kit remains in its accepted package.

| Effect | Top left on 1920 × 1080 | Drawn size | Opacity multiplier | Start frame | Frame time | Treatment |
| --- | --- | --- | ---: | ---: | ---: | --- |
| Campfire Smoke | (1323, 618) | 75 × 148 | 0.84 | 6 | 320 ms | — |
| Campfire Flame | (1296, 684) | 94 × 102 | 0.88 | 1 | 80 ms | — |
| Campfire Embers | (1323, 690) | 43 × 72 | 0.82 | 4 | 160 ms | — |

The fire trio uses the original local pivots and a common scale of 0.69. The separate oscillators keep their own cadence. Their screen anchors are smoke (1344, 757) · flame (1343, 776) · embers (1344, 756).

[Environment loop](Animations/Environment%20Preview.gif) · [Recovery loop](Animations/Recovery%20Preview.gif)
