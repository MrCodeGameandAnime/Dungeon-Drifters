# Woodland Road animation placement

Leaf patch stays behind the fight. Keep the fixed foreground on top.

Accepted static artwork remains the reference. Draw this stack at the original 1920 × 1080 registration.

[Background.png](Background.png) → [Midground.png](Midground.png) → [Combat Ground.png](Combat%20Ground.png) → animated effects in listed order → combatants and held combat effects → [Foreground.png](Foreground.png)

| Effect | Top left on 1920 × 1080 | Drawn size | Opacity multiplier | Start frame | Frame time | Treatment |
| --- | --- | --- | ---: | ---: | ---: | --- |
| Falling Leaves | (330, 350) | 314 × 228 | 0.82 | 1 | 400 ms | — |

Use one instance of the registered effect. Preserve the source frame ordering and the specified start phase. Opacity multiplies the sheet alpha.

[Environment loop](Animations/Environment%20Preview.gif)
