# Varkh Lancer Animation Timings

Read left to right, top to bottom. Cells are 1024 × 896 px. The shared pivot is (512, 752) from the cell’s top-left corner. Apply world translation at this pivot.

| Asset | Grid | Frame durations (ms) | Playback |
| --- | --- | --- | --- |
| [Combat Idle](base/Combat%20Idle.png) | 3 × 2 | 190, 180, 120, 220, 170, 180 | Loop |
| [Piercing Thrust](base/Piercing%20Thrust.png) | 3 × 2 | 90, 130, 130, 60, 110, 140 | Frame 4 visual release at +350 ms |
| [Stonepiercer](base/Stonepiercer.png) | 3 × 2 | 100, 180, 200, 80, 180, 160 | Frame 4 visual release at +480 ms |
| [Damage Reaction](base/Damage%20Reaction.png) | 2 × 2 | 60, 110, 130, 140 | Once, then idle |
| [Defeat](base/Defeat.png) | 3 × 2 | 90, 130, 170, 210, 240, hold | Hold final frame indefinitely |
| [Combat Approach](base/Combat%20Approach.png) | 4 × 2 | 100, 110, 120, 120, 120, 120, 110, 140 | Repeat frames 3–6 during external travel. Change facing on return |
| [Combat Return](base/Combat%20Return.png) | 4 × 2 | 110, 130, 130, 130, 130, 130, 130, 150 | Repeat frames 3–6 during external travel. Change facing on return |
| [Piercing Thrust VFX](vfx/Piercing%20Thrust.png) | 2 × 2 | 40, 60, 60, 40 | Starts +310 ms. Peak on frame 2, clear on frame 4 |
| [Stonepiercer VFX](vfx/Stonepiercer.png) | 2 × 2 | 40, 60, 60, 40 | Starts +440 ms. Peak on frame 2, clear on frame 4 |

Approach walks left. Return turns away, walks forward right during its stride cycle, and resets to the original left-facing stance. Travel distances in previews are illustrative. Visual release cues and effects describe presentation. Combat logic remains engine-controlled.
