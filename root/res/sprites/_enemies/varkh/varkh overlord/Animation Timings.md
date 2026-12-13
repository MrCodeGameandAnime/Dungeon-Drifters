# Varkh Overlord Animation Timings

Read left to right, top to bottom. Cells are 1024 × 896 px. The shared pivot is (512, 752) from the cell’s top-left corner. Apply world translation at this pivot.

| Asset | Grid | Frame durations (ms) | Playback |
| --- | --- | --- | --- |
| [Combat Idle](base/Combat%20Idle.png) | 3 × 2 | 190, 180, 120, 220, 170, 180 | Loop |
| [Sovereign’s Blade](base/Sovereign%E2%80%99s%20Blade.png) | 3 × 2 | 90, 120, 130, 60, 140, 150 | Frame 4 visual release at +340 ms |
| [Subjugation](base/Subjugation.png) | 3 × 2 | 100, 140, 160, 70, 160, 180 | Frame 4 visual release at +400 ms |
| [Blackstone Invocation](base/Blackstone%20Invocation.png) | 3 × 2 | 140, 210, 280, 90, 190, 210 | Frame 4 visual release at +630 ms |
| [Dominion’s End](base/Dominion%E2%80%99s%20End.png) | 3 × 2 | 150, 240, 310, 100, 220, 220 | Frame 4 visual release at +700 ms |
| [Damage Reaction](base/Damage%20Reaction.png) | 2 × 2 | 60, 110, 130, 140 | Once, then idle |
| [Defeat](base/Defeat.png) | 3 × 2 | 90, 130, 170, 210, 240, hold | Hold final frame indefinitely |
| [Combat Approach](base/Combat%20Approach.png) | 4 × 2 | 100, 110, 120, 120, 120, 120, 110, 140 | Repeat frames 3–6 during external travel. Change facing on return |
| [Combat Return](base/Combat%20Return.png) | 4 × 2 | 110, 130, 130, 130, 130, 130, 130, 150 | Repeat frames 3–6 during external travel. Change facing on return |
| [Sovereign’s Blade VFX](vfx/Sovereign%E2%80%99s%20Blade.png) | 2 × 2 | 40, 60, 60, 40 | Starts +300 ms. Peak on frame 2, clear on frame 4 |
| [Subjugation VFX](vfx/Subjugation.png) | 2 × 2 | 40, 60, 60, 40 | Starts +360 ms. Peak on frame 2, clear on frame 4 |
| [Blackstone Invocation VFX](vfx/Blackstone%20Invocation.png) | 2 × 2 | 40, 60, 60, 40 | Starts +590 ms. Peak on frame 2, clear on frame 4 |
| [Dominion’s End VFX](vfx/Dominion%E2%80%99s%20End.png) | 2 × 2 | 40, 60, 60, 40 | Starts +660 ms. Peak on frame 2, clear on frame 4 |

Approach walks left. Return turns away, walks forward right during its stride cycle, and resets to the original left-facing stance. Travel distances in previews are illustrative. Visual release cues and effects describe presentation. Combat logic remains engine-controlled.
