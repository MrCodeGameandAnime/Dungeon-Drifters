# Dry Archive Ledge animation placement

Mask the mist to the open water seen through the far arch. Discovery pieces remain independent and static.

Accepted static artwork remains the reference. Draw this stack at the original 1920 × 1080 registration.

[Environment MASTER.png](Environment%20MASTER.png) → animated effects in listed order → combatants and held combat effects

| Effect | Top left on 1920 × 1080 | Drawn size | Opacity multiplier | Start frame | Frame time | Treatment |
| --- | --- | --- | ---: | ---: | ---: | --- |
| Thin Drift Mist | (386, 487) | 310 × 68 | 0.57 | 5 | 600 ms | archive |

Use one instance of the registered effect. Preserve the source frame ordering and the specified start phase. Opacity multiplies the sheet alpha.

Apply the local polygon documented in the [placement register](../../Environmental%20Animation%20Placements.json), in pixels relative to the fitted effect rectangle. Keep pixels beyond it fully clear.

[Environment loop](Animations/Environment%20Preview.gif)
