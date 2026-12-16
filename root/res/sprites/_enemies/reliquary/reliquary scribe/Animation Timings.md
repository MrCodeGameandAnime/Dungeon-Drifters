# Reliquary Scribe Animation Timings

Read left to right, top to bottom. Cells are 1024 × 896 px. The shared pivot is (512, 752) from the cell’s top-left corner. Apply world translation at this pivot.

| Asset | Grid | Frame durations (ms) | Playback |
| --- | --- | --- | --- |
| [Combat Idle](base/Combat%20Idle.png) | 3 × 2 | 190, 180, 120, 220, 170, 180 | Loop |
| [Inscribed Staff](base/Inscribed%20Staff.png) | 3 × 2 | 90, 120, 130, 60, 140, 150 | Frame 4 visual release at +340 ms |
| [Sealed Verse](base/Sealed%20Verse.png) | 3 × 2 | 140, 210, 280, 90, 190, 210 | Frame 4 visual release at +630 ms |
| [Forbidden Testament](base/Forbidden%20Testament.png) | 3 × 2 | 150, 240, 310, 100, 220, 220 | Frame 4 visual release at +700 ms |
| [Damage Reaction](base/Damage%20Reaction.png) | 2 × 2 | 60, 110, 130, 140 | Once, then idle |
| [Defeat](base/Defeat.png) | 3 × 2 | 90, 130, 170, 210, 240, hold | Hold final frame indefinitely |
| [Combat Approach](base/Combat%20Approach.png) | 4 × 2 | 100, 110, 120, 120, 120, 120, 110, 140 | Repeat frames 3–6 during external travel. Change facing on return |
| [Combat Return](base/Combat%20Return.png) | 4 × 2 | 110, 130, 130, 130, 130, 130, 130, 150 | Repeat frames 3–6 during external travel. Change facing on return |
| [Inscribed Staff VFX](vfx/Inscribed%20Staff.png) | 2 × 2 | 40, 60, 60, 40 | Starts +300 ms. Peak on frame 2, clear on frame 4 |
| [Sealed Verse VFX](vfx/Sealed%20Verse.png) | 2 × 2 | 40, 60, 60, 40 | Starts +590 ms. Peak on frame 2, clear on frame 4 |
| [Forbidden Testament VFX](vfx/Forbidden%20Testament.png) | 2 × 2 | 40, 60, 60, 40 | Starts +660 ms. Peak on frame 2, clear on frame 4 |

Approach walks left. Return turns away, walks forward right during its stride cycle, and resets to the original left-facing stance. Travel distances in previews are illustrative. Visual release cues and effects describe presentation. Combat logic remains engine-controlled.
