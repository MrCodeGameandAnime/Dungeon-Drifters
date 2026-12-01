# Well Refuge animation placement

Discovery view only. Replace Well Reflection when the Ancient Well is shown; omit both well motion and well prop in the idle clean plate.

Accepted static artwork remains the reference. Draw this stack at the original 1920 × 1080 registration.

[Environment MASTER.png](Environment%20MASTER.png) → [Ancient Well.png](Ancient%20Well.png) → animated effects in listed order → combatants and held combat effects

Leave these original layers out of the animated stack. [Well Reflection.png](Well%20Reflection.png).

| Effect | Top left on 1920 × 1080 | Drawn size | Opacity multiplier | Start frame | Frame time | Treatment |
| --- | --- | --- | ---: | ---: | ---: | --- |
| Tidal Ripples | (1301, 664) | 110 × 24 | 0.78 | 5 | 250 ms | well |

Use one instance of the registered effect. Preserve the source frame ordering and the specified start phase. Opacity multiplies the sheet alpha.

Apply the local polygon documented in the [placement register](../../Environmental%20Animation%20Placements.json), in pixels relative to the fitted effect rectangle. Keep pixels beyond it fully clear.

[Environment loop](Animations/Environment%20Preview.gif)
