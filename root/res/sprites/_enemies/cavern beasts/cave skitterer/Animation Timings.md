# Cave Skitterer Animation Timings

Frames are numbered from 1 in row-major order. All cells are 832 × 640 px. Each cell has a common ground pivot at (416, 514) measured from its top-left corner. Composite the independent claw trail using that same pivot. Use a common source scale and let the renderer control world translation.

| Asset | Grid | Frames | Frame durations (ms) | Duration |
| --- | --- | ---: | --- | --- |
| [Combat Idle](base/Combat%20Idle.png) | 3 × 2 | 6 | 170, 160, 110, 220, 160, 180 | 1,000 ms per loop |
| [Scuttling Bite](base/Scuttling%20Bite.png) | 3 × 2 | 6 | 90, 110, 70, 50, 100, 140 | 560 ms |
| [Raking Claws](base/Raking%20Claws.png) | 3 × 2 | 6 | 100, 160, 90, 60, 120, 150 | 680 ms |
| [Raking Claws trail](vfx/Raking%20Claws.png) | 2 × 2 | 4 | 40, 60, 60, 40 | 200 ms |
| [Damage Reaction](base/Damage%20Reaction.png) | 2 × 2 | 4 | 60, 90, 110, 120 | 380 ms |
| [Defeat](base/Defeat.png) | 3 × 2 | 6 | 80, 120, 140, 180, 240, hold | 760 ms to final hold |
| [Combat Approach](base/Combat%20Approach.png) | 4 × 2 | 8 | 80, 90, 90, 90, 90, 90, 90, 100 | 720 ms with one stride cycle |
| [Combat Return](base/Combat%20Return.png) | 4 × 2 | 8 | 90, 120, 100, 100, 100, 100, 120, 120 | 850 ms with one stride cycle |

- **Combat Idle** loops all six poses. Frame 1 is the shared ready pose. The walking legs hold their contact line while the antennae and abdomen shift.
- **Scuttling Bite** plays once. Frame 3 extends the head with jaws open. The jaws snap shut on frame 4 at +270 ms. The jaw silhouette carries the strike. Frame 6 matches Combat Idle frame 1.
- **Raking Claws** plays once. Frame 2 raises the graspers, frame 3 extends them, and frame 4 sweeps down and forward. The visual strike is frame 4 at +350 ms. Frame 6 matches Combat Idle frame 1.
- **Raking Claws trail** starts at +310 ms. Effect frame 2 peaks at +350 ms, aligned with the claw sweep. Frame 4 clears completely at +470 ms. Both streaks describe one visual sweep.
- **Damage Reaction** plays once. Recoil peaks on frame 2. Frame 4 matches Combat Idle frame 1.
- **Defeat** plays frames 1–5 once. Hold frame 6 indefinitely. Frames 5 and 6 use the same settled pose. The review preview encodes 2,400 ms for frame 6 before stopping on that pose.
- **Combat Approach** enters on frames 1–2 (170 ms), repeats 3–6 (360 ms per cycle), and stops on frames 7–8 (190 ms). Move the world pivot left during the walking cycle. Frame 8 joins either attack or Combat Idle.
- **Combat Return** starts facing left. Frame 2 turns away in place. Frames 3–6 walk forward to the right (400 ms per cycle), with rightward travel controlled externally. Frames 7–8 turn back in place and settle into Combat Idle frame 1.

Attack strike times are visual presentation cues. The game engine controls attacks and world travel. Preview travel distances are illustrative. All animations are grounded.
