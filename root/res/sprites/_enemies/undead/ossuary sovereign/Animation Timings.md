# Ossuary Sovereign Animation Timings

Read left to right, top to bottom. Cells are 896 × 768 px. The shared pivot is (448, 656) from the cell’s top-left corner. Apply world translation at this pivot. For Crypt Wraith it represents the projected ground point beneath the trailing cloth.

| Asset | Grid | Frame durations (ms) | Playback |
| --- | --- | --- | --- |
| [Combat Idle](base/Combat%20Idle.png) | 3 × 2 | 190, 180, 120, 220, 170, 180 | Loop |
| [Ossuary Blade](base/Ossuary%20Blade.png) | 3 × 2 | 90, 120, 130, 60, 140, 150 | Frame 4 visual release at +340 ms |
| [Grave Command](base/Grave%20Command.png) | 3 × 2 | 100, 140, 160, 70, 160, 180 | Frame 4 visual release at +400 ms |
| [Necrotic Crown](base/Necrotic%20Crown.png) | 3 × 2 | 140, 200, 270, 80, 190, 200 | Frame 4 visual release at +610 ms |
| [Kingdom of Dust](base/Kingdom%20of%20Dust.png) | 3 × 2 | 140, 230, 310, 80, 220, 210 | Frame 4 visual release at +680 ms |
| [Damage Reaction](base/Damage%20Reaction.png) | 2 × 2 | 60, 110, 130, 140 | Once, then idle |
| [Defeat](base/Defeat.png) | 3 × 2 | 90, 130, 170, 210, 240, hold | Hold final frame indefinitely |
| [Combat Approach](base/Combat%20Approach.png) | 4 × 2 | 100, 110, 120, 120, 120, 120, 110, 140 | Repeat frames 3–6 during external travel. Change facing on return |
| [Combat Return](base/Combat%20Return.png) | 4 × 2 | 110, 130, 130, 130, 130, 130, 130, 150 | Repeat frames 3–6 during external travel. Change facing on return |
| [Ossuary Blade VFX](vfx/Ossuary%20Blade.png) | 2 × 2 | 40, 60, 60, 40 | Starts +300 ms. Peak on frame 2, clear on frame 4 |
| [Grave Command VFX](vfx/Grave%20Command.png) | 2 × 2 | 40, 60, 60, 40 | Starts +360 ms. Peak on frame 2, clear on frame 4 |
| [Necrotic Crown VFX](vfx/Necrotic%20Crown.png) | 2 × 2 | 40, 60, 60, 40 | Starts +570 ms. Peak on frame 2, clear on frame 4 |
| [Kingdom of Dust VFX](vfx/Kingdom%20of%20Dust.png) | 2 × 2 | 40, 60, 60, 40 | Starts +640 ms. Peak on frame 2, clear on frame 4 |

Kingdom of Dust frames 2 and 3 show the full raised blade. Frame 3 has 10 px of transparent padding above the tip.

Approach walks left. Return turns away, walks forward right during its stride cycle, and resets to the original left-facing stance. Travel distances in previews are illustrative. Visual release cues and effects describe presentation. Combat logic remains engine-controlled.
