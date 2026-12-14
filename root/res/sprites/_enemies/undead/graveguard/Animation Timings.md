# Graveguard Animation Timings

Read left to right, top to bottom. Cells are 896 × 768 px. The shared pivot is (448, 656) from the cell’s top-left corner. Apply world translation at this pivot. For Crypt Wraith it represents the projected ground point beneath the trailing cloth.

| Asset | Grid | Frame durations (ms) | Playback |
| --- | --- | --- | --- |
| [Combat Idle](base/Combat%20Idle.png) | 3 × 2 | 190, 180, 120, 220, 170, 180 | Loop |
| [Grave Mace](base/Grave%20Mace.png) | 3 × 2 | 90, 120, 130, 60, 140, 150 | Frame 4 visual release at +340 ms |
| [Burial Slam](base/Burial%20Slam.png) | 3 × 2 | 100, 160, 230, 70, 200, 160 | Frame 4 visual release at +490 ms |
| [Defend](base/Defend.png) | 3 × 2 | 90, 140, 180, hold, 140, 140 | Hold frame 4 until release. Preview holds 750 ms |
| [Damage Reaction](base/Damage%20Reaction.png) | 2 × 2 | 60, 110, 130, 140 | Once, then idle |
| [Defeat](base/Defeat.png) | 3 × 2 | 90, 130, 170, 210, 240, hold | Hold final frame indefinitely |
| [Combat Approach](base/Combat%20Approach.png) | 4 × 2 | 100, 110, 120, 120, 120, 120, 110, 140 | Repeat frames 3–6 during external travel. Change facing on return |
| [Combat Return](base/Combat%20Return.png) | 4 × 2 | 110, 130, 130, 130, 130, 130, 130, 150 | Repeat frames 3–6 during external travel. Change facing on return |
| [Grave Mace VFX](vfx/Grave%20Mace.png) | 2 × 2 | 40, 60, 60, 40 | Starts +300 ms. Peak on frame 2, clear on frame 4 |
| [Burial Slam VFX](vfx/Burial%20Slam.png) | 2 × 2 | 40, 60, 60, 40 | Starts +450 ms. Peak on frame 2, clear on frame 4 |

Approach walks left. Return turns away, walks forward right during its stride cycle, and resets to the original left-facing stance. Travel distances in previews are illustrative. Visual release cues and effects describe presentation. Combat logic remains engine-controlled.
