# Hollow Skeleton Animation Timings

Read left to right, top to bottom. Cells are 896 × 768 px. The shared pivot is (448, 656) from the cell’s top-left corner. Apply world translation at this pivot. For Crypt Wraith it represents the projected ground point beneath the trailing cloth.

| Asset | Grid | Frame durations (ms) | Playback |
| --- | --- | --- | --- |
| [Combat Idle](base/Combat%20Idle.png) | 3 × 2 | 190, 180, 120, 220, 170, 180 | Loop |
| [Rusted Slash](base/Rusted%20Slash.png) | 3 × 2 | 90, 120, 130, 60, 140, 150 | Frame 4 visual release at +340 ms |
| [Rattling Strike](base/Rattling%20Strike.png) | 3 × 2 | 100, 140, 190, 70, 160, 160 | Frame 4 visual release at +430 ms |
| [Damage Reaction](base/Damage%20Reaction.png) | 2 × 2 | 60, 110, 130, 140 | Once, then idle |
| [Defeat](base/Defeat.png) | 3 × 2 | 90, 130, 170, 210, 240, hold | Hold final frame indefinitely |
| [Combat Approach](base/Combat%20Approach.png) | 4 × 2 | 100, 110, 120, 120, 120, 120, 110, 140 | Repeat frames 3–6 during external travel. Change facing on return |
| [Combat Return](base/Combat%20Return.png) | 4 × 2 | 110, 130, 130, 130, 130, 130, 130, 150 | Repeat frames 3–6 during external travel. Change facing on return |
| [Rusted Slash VFX](vfx/Rusted%20Slash.png) | 2 × 2 | 40, 60, 60, 40 | Starts +300 ms. Peak on frame 2, clear on frame 4 |
| [Rattling Strike VFX](vfx/Rattling%20Strike.png) | 2 × 2 | 40, 60, 60, 40 | Starts +390 ms. Peak on frame 2, clear on frame 4 |

Approach walks left. Return turns away, walks forward right during its stride cycle, and resets to the original left-facing stance. Travel distances in previews are illustrative. Visual release cues and effects describe presentation. Combat logic remains engine-controlled.
