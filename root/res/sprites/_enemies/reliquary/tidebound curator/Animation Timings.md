# Tidebound Curator Animation Timings

Read left to right, top to bottom. Cells are 1024 × 896 px. The shared pivot is (512, 752) from the cell’s top-left corner. Apply world translation at this pivot.

| Asset | Grid | Frame durations (ms) | Playback |
| --- | --- | --- | --- |
| [Combat Idle](base/Combat%20Idle.png) | 3 × 2 | 190, 180, 120, 220, 170, 180 | Loop |
| [Archive Cleave](base/Archive%20Cleave.png) | 3 × 2 | 90, 120, 130, 60, 140, 150 | Frame 4 visual release at +340 ms |
| [Undertow Index](base/Undertow%20Index.png) | 3 × 2 | 120, 170, 250, 70, 170, 190 | Frame 4 visual release at +540 ms |
| [Final Catalogue](base/Final%20Catalogue.png) | 3 × 2 | 150, 230, 310, 100, 220, 220 | Frame 4 visual release at +690 ms |
| [Damage Reaction](base/Damage%20Reaction.png) | 2 × 2 | 60, 110, 130, 140 | Once, then idle |
| [Defeat](base/Defeat.png) | 3 × 2 | 90, 130, 170, 210, 240, hold | Hold final frame indefinitely |
| [Combat Approach](base/Combat%20Approach.png) | 4 × 2 | 100, 110, 120, 120, 120, 120, 110, 140 | Repeat frames 3–6 during external travel. Change facing on return |
| [Combat Return](base/Combat%20Return.png) | 4 × 2 | 110, 130, 130, 130, 130, 130, 130, 150 | Repeat frames 3–6 during external travel. Change facing on return |
| [Archive Cleave VFX](vfx/Archive%20Cleave.png) | 2 × 2 | 40, 60, 60, 40 | Starts +300 ms. Peak on frame 2, clear on frame 4 |
| [Undertow Index VFX](vfx/Undertow%20Index.png) | 2 × 2 | 40, 60, 60, 40 | Starts +500 ms. Peak on frame 2, clear on frame 4 |
| [Final Catalogue VFX](vfx/Final%20Catalogue.png) | 2 × 2 | 40, 60, 60, 40 | Starts +650 ms. Peak on frame 2, clear on frame 4 |

Approach walks left. Return turns away, walks forward right during its stride cycle, and resets to the original left-facing stance. Travel distances in previews are illustrative. Visual release cues and effects describe presentation. Combat logic remains engine-controlled.
